from django.shortcuts import render, get_object_or_404,redirect
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.contrib.auth import login
from django.contrib.auth.views import PasswordResetView
from .forms import UserForm, UserSignupForm
from django.core.exceptions import PermissionDenied
from django.forms import inlineformset_factory
from django.urls import reverse
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.encoding import iri_to_uri
from urllib.parse import urlparse

from .models import User
from userquestions.models import Question, QuestionResponse
from userquestions.forms import QuestionResponseForm
from schools.models import School

from regions.utils import getCountryForRequest, getRegionsLookup, getSiteDetails
from coordination.permissions import checkCoordinatorPermission

def get_questionResponseFormset_and_initials(request, country, detailsPage=False):
    # Get all questions for the country and all existing responses for the user
    # If not being rendered on the details page only show questions for the given country
    # Show all on the details page so that user can see all questions they have answered in one place
    questions = Question.objects.filter(country=country)
    responses = QuestionResponse.objects.filter(user=request.user)
    if not detailsPage:
        responses = responses.filter(question__country=country)

    # Determine which questions are new and need to be added to the formset and prefilled as initials
    newQuestions = questions.exclude(pk__in=responses.values_list('question_id', flat=True))

    QuestionReponseFormSet = inlineformset_factory(
        User,
        QuestionResponse,
        form=QuestionResponseForm,
        extra=len(newQuestions),
        max_num=len(responses) + len(newQuestions),
        can_delete=False,
        validate_max=True,
    )

    questionResponseInitials = []

    for question in newQuestions:
        questionResponseInitials.append({
            'question': question.id,
            'user': request.user.id,
        })

    return QuestionReponseFormSet, questionResponseInitials, responses

def userQuestionsOnly(request, country):
    # Used to display the questions for the required country in the place of the dashboard
    QuestionReponseFormSet, questionResponseInitials, responses = get_questionResponseFormset_and_initials(request, country)

    questionFormset = QuestionReponseFormSet(instance=request.user, queryset=responses, initial=questionResponseInitials)

    if request.method == 'POST':
        # Create Post versions of forms
        questionFormset = QuestionReponseFormSet(request.POST, instance=request.user, queryset=responses, initial=questionResponseInitials, error_messages={"missing_management_form": "ManagementForm data is missing or has been tampered with"})
        if questionFormset.is_valid():
            questionFormset.save()
            return # The dashboard view renders the normal dashboard if the response here is None

    return render(request, 'registration/userQuestionsResponseForCountry.html', {'questionFormset': questionFormset, 'country': country})

def groupQuestionFormsByCountry(request, questionFormset):
    questionForms = list(questionFormset)
    questionIds = [questionForm['question'].value() for questionForm in questionForms]
    questionsById = {
        str(question.pk): question
        for question in Question.objects.filter(pk__in=questionIds).select_related('country')
    }

    formsByCountry = {}
    for questionForm in questionForms:
        question = questionsById[str(questionForm['question'].value())]
        formsByCountry.setdefault(question.country, []).append(questionForm)

    return [
        {'country': country, 'forms': forms, 'is_homeCountry': country == request.user.homeCountry}
        for country, forms in sorted(
            formsByCountry.items(),
            key=lambda item: (
                item[0] != request.user.homeCountry,
                item[0].name.casefold(),
            ),
        )
    ]

@login_required
def details(request):
    # Schools
    schools = School.objects.filter(schooladministrator__user=request.user)

    QuestionReponseFormSet, questionResponseInitials, responses = get_questionResponseFormset_and_initials(request, request.user.homeCountry, detailsPage=True)

    # Create get version of the forms here so that exist before the exception is added if missing management data
    form = UserForm(instance=request.user)
    questionFormset = QuestionReponseFormSet(instance=request.user, queryset=responses, initial=questionResponseInitials)
    questionFormGroups = groupQuestionFormsByCountry(request, questionFormset) # Group questions by country BEFORE receiving POST data to avoid needing to handle unvalidated data here

    if request.method == 'POST':
        # Create Post versions of forms
        form = UserForm(request.POST, instance=request.user)
        questionFormset = QuestionReponseFormSet(request.POST, instance=request.user, queryset=responses, initial=questionResponseInitials, error_messages={"missing_management_form": "ManagementForm data is missing or has been tampered with"})

        # Don't redirect to home if use was forced here and no schools, so user can create a school
        displayAgain = request.user.forceDetailsUpdate and not request.user.currentlySelectedSchool

        if all([x.is_valid() for x in (form, questionFormset)]):
            # Save user
            user = form.save(commit=False)
            user.forceDetailsUpdate = False
            user.save()

            # Save question response questionFormset
            questionFormset.save() 

            # Stay on page if continue_editing in response or if must display again, else redirect to home
            if displayAgain or 'continue_editing' in request.POST:
                return redirect(reverse('users:details'))

            return redirect(reverse('events:dashboard'))

    return render(request, 'registration/profile.html', {
        'form': form,
        'questionFormset': questionFormset,
        'questionFormGroups': questionFormGroups,
        'schools': schools,
        'regionsLookup': getRegionsLookup(request.user.homeCountry),
    })

@sensitive_post_parameters('password', 'passwordConfirm')
@sensitive_variables('form', 'cleaned_data')
def signup(request):
    # New users get the country of the domain they sign up on
    country = getCountryForRequest(request)
    if country is None:
        raise Http404("No country found for this domain")

    if request.method == 'POST':
        form = UserSignupForm(request.POST, country=country)

        if form.is_valid():
            # Save user
            user = form.save()
            user.set_password(form.cleaned_data["password"])
            user.forceDetailsUpdate = True # Force redirect to details page so user can submit question responses and create a school
            user.save()

            # Login and redirect
            login(request, user)
            return redirect(reverse('users:details'))
    else:
        form = UserSignupForm(country=country)

    return render(request, 'registration/signup.html', {'form': form, 'regionsLookup': getRegionsLookup(country)})

class DomainPasswordResetView(PasswordResetView):
    # Emails are rendered without context processors, so the site details must be added explicitly
    def form_valid(self, form):
        self.extra_email_context = {'siteDetails': getSiteDetails(getCountryForRequest(self.request))}
        return super().form_valid(form)

def termsAndConditions(request):
    if request.user.is_authenticated:
        return render(request,'termsAndConditions/termsAndConditionsLoggedIn.html')
    else:
        return render(request,'termsAndConditions/termsAndConditionsNoAuth.html') 

def redirectCurrentPage(request):
    referrer = request.META.get('HTTP_REFERER', '')
    parsed = urlparse(referrer)
    uri = iri_to_uri(parsed.path)
    if url_has_allowed_host_and_scheme(uri, None):
        return redirect(uri)
    else:
        return redirect('/')

@login_required
def setCurrentAdminCountry(request, countryID):
    if request.method != "POST":
        raise PermissionDenied("Forbidden method")

    # Restrict to staff
    if not request.user.is_staff:
        raise PermissionDenied("Must be staff")

    if countryID == 0:
        request.user.currentlySelectedAdminCountry = None

    else:
        from regions.models import Country
        country = get_object_or_404(Country, pk=countryID)

        # Check permissions
        if not checkCoordinatorPermission(request, Country, country, 'view'):
            raise PermissionDenied("You do not have permission to view this country")

        # Set current country on user
        request.user.currentlySelectedAdminCountry = country

    # Save field
    request.user.save(update_fields=['currentlySelectedAdminCountry'])
    
    return redirectCurrentPage(request)

@login_required
def setCurrentAdminYear(request, year):
    if request.method != "POST":
        raise PermissionDenied("Forbidden method")

    # Restrict to staff
    if not request.user.is_staff:
        raise PermissionDenied("Must be staff")

    if year == 0:
        request.user.currentlySelectedAdminYear = None

    else:
        if not year in request.user.adminViewableYears():
            raise Http404("Year not found")
        request.user.currentlySelectedAdminYear = year

    # Save field
    request.user.save(update_fields=['currentlySelectedAdminYear'])
    
    return redirectCurrentPage(request)

@login_required
def setCurrentAdminState(request, stateID):
    if request.method != "POST":
        raise PermissionDenied("Forbidden method")

    # Restrict to staff
    if not request.user.is_staff:
        raise PermissionDenied("Must be staff")

    if stateID == 0:
        request.user.currentlySelectedAdminState = None

    else:
        from regions.models import State
        state = get_object_or_404(State, pk=stateID)

        # Check permissions
        if not checkCoordinatorPermission(request, State, state, 'view'):
            raise PermissionDenied("You do not have permission to view this state")

        # Set current state on user
        request.user.currentlySelectedAdminState = state

    # Save field
    request.user.save(update_fields=['currentlySelectedAdminState'])
    
    return redirectCurrentPage(request)

@login_required
def adminChangelog(request):
    # Restrict to staff
    if not request.user.is_staff:
        raise PermissionDenied("Must be staff")

    return render(request, 'users/adminChangelog.html')
