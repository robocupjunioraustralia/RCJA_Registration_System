from django.shortcuts import render, get_object_or_404,redirect
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseRedirect
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, PasswordResetView, PasswordResetConfirmView, redirect_to_login
from .forms import ProfileForm, ChangeEmailForm, UserSignupForm, VerifyCodeForm, BrandedPasswordResetForm
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.forms import inlineformset_factory
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.encoding import iri_to_uri
from urllib.parse import urlparse
import logging

from . import mfa
from .emails import sendBrandedEmail
from .models import User, EmailVerificationCode
from userquestions.models import Question, QuestionResponse
from userquestions.forms import QuestionResponseForm
from schools.models import School

from regions.utils import getCountryForRequest, getRegionsLookup
from coordination.permissions import checkCoordinatorPermission

logger = logging.getLogger(__name__)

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
    form = ProfileForm(instance=request.user)
    questionFormset = QuestionReponseFormSet(instance=request.user, queryset=responses, initial=questionResponseInitials)
    questionFormGroups = groupQuestionFormsByCountry(request, questionFormset) # Group questions by country BEFORE receiving POST data to avoid needing to handle unvalidated data here

    if request.method == 'POST':
        # Create Post versions of forms
        form = ProfileForm(request.POST, instance=request.user)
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
            if settings.EMAIL_MFA_ENABLED:
                showSendResult(request, mfa.startPendingLogin(request, user, reverse('users:details')))
                return redirect('users:verifyLogin')

            login(request, user)
            return redirect(reverse('users:details'))
    else:
        form = UserSignupForm(country=country)

    return render(request, 'registration/signup.html', {'form': form, 'regionsLookup': getRegionsLookup(country)})

class DomainPasswordResetView(PasswordResetView):
    form_class = BrandedPasswordResetForm

# *****Email MFA*****

def showSendResult(request, result, resend=False):
    # The verify page already says a code has been sent, so only report success when asked to resend
    if result == mfa.SENT and resend:
        messages.success(request, 'A new code has been sent.')
    elif result == mfa.COOLDOWN and resend:
        messages.warning(request, 'A code was sent recently. Please wait a minute before requesting another.')
    elif result == mfa.LIMIT_REACHED:
        messages.error(request, 'Too many codes have been requested for this account. Please try again later.')
    elif result == mfa.FAILED:
        messages.error(request, "We couldn't send the email. Please try resending the code.")

class MFALoginView(LoginView):
    # Called once the password has been checked
    def form_valid(self, form):
        user = form.get_user()
        if not settings.EMAIL_MFA_ENABLED or (user.emailVerified and mfa.isTrustedDevice(self.request, user)):
            return super().form_valid(form)

        showSendResult(self.request, mfa.startPendingLogin(self.request, user, self.get_success_url()))
        return redirect('users:verifyLogin')

@never_cache
@sensitive_post_parameters('token')
@sensitive_variables('form')
def verifyLogin(request):
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)

    user, pending = mfa.getPendingLogin(request)
    if user is None or not settings.EMAIL_MFA_ENABLED:
        return redirect('login')

    form = VerifyCodeForm()

    if request.method == 'POST':
        if 'cancel' in request.POST:
            mfa.cancelPendingLogin(request)
            return redirect('login')

        if 'resend' in request.POST:
            showSendResult(request, mfa.sendCode(user, EmailVerificationCode.LOGIN, user.email), resend=True)
            return redirect('users:verifyLogin')

        form = VerifyCodeForm(request.POST)
        if form.is_valid():
            if mfa.checkCode(user, EmailVerificationCode.LOGIN, user.email, form.cleaned_data['token']):
                mfa.completeLogin(request, user, pending)
                # Not redirect(), which would treat a next value that isn't a path as the name of a url
                response = HttpResponseRedirect(pending['next'])
                if form.cleaned_data['trustDevice']:
                    mfa.setTrustedDevice(request, response, user)
                return response

            form.add_error('token', 'That code is incorrect or has expired. You can request a new code.')

    return render(request, 'registration/verifyCode.html', {'form': form, 'email': user.email})

@login_required
@sensitive_post_parameters('currentPassword')
def changeEmail(request):
    form = ChangeEmailForm(request=request)

    if request.method == 'POST':
        form = ChangeEmailForm(request.POST, request=request)
        if form.is_valid():
            email = form.cleaned_data['email']

            # Changing only the case doesn't change the mailbox so doesn't need verification
            caseOnly = email.lower() == request.user.email.lower()
            if caseOnly or not settings.EMAIL_MFA_ENABLED:
                request.user.email = email
                if not caseOnly:
                    request.user.emailVerified = False
                request.user.save(update_fields=['email', 'emailVerified'])
                return redirect('users:details')

            # The email is not changed until the new address is verified
            result = mfa.sendCode(request.user, EmailVerificationCode.EMAIL_CHANGE, email)
            if result == mfa.LIMIT_REACHED:
                form.add_error(None, 'Too many verification codes have been requested to change your email. Please try again tomorrow.')
            elif result == mfa.COOLDOWN and not mfa.hasOutstandingCode(request.user, EmailVerificationCode.EMAIL_CHANGE, email):
                # The recent code was for another address or was cancelled, so there is no code to enter
                form.add_error(None, 'A verification code was sent recently. Please wait a minute before trying again.')
            else:
                mfa.startPendingEmailChange(request, email)
                showSendResult(request, result)
                return redirect('users:confirmEmailChange')

    return render(request, 'registration/changeEmail.html', {'form': form})

@never_cache
@login_required
@sensitive_post_parameters('token')
@sensitive_variables('form')
def confirmEmailChange(request):
    if not settings.EMAIL_MFA_ENABLED:
        return redirect('users:details')

    # The change must be confirmed by the session that entered the password, within a limited time
    requested = mfa.PENDING_EMAIL_CHANGE_SESSION_KEY in request.session
    email = mfa.getPendingEmailChange(request)
    if email is None:
        if requested:
            messages.error(request, 'Your request to change your email has expired. Please start again.')
            return redirect('users:changeEmail')
        return redirect('users:details')

    form = VerifyCodeForm()
    del form.fields['trustDevice']

    if request.method == 'POST':
        if 'cancel' in request.POST:
            # Keep the record so that cancelling doesn't reset the send limit
            EmailVerificationCode.objects.filter(user=request.user, purpose=EmailVerificationCode.EMAIL_CHANGE).update(codeHash='')
            mfa.cancelPendingEmailChange(request)
            return redirect('users:details')

        if 'resend' in request.POST:
            showSendResult(request, mfa.sendCode(request.user, EmailVerificationCode.EMAIL_CHANGE, email), resend=True)
            return redirect('users:confirmEmailChange')

        form = VerifyCodeForm(request.POST)
        del form.fields['trustDevice']
        if form.is_valid():
            if mfa.checkCode(request.user, EmailVerificationCode.EMAIL_CHANGE, email, form.cleaned_data['token']):
                return switchEmail(request, email)

            form.add_error('token', 'That code is incorrect or has expired. You can request a new code.')

    return render(request, 'registration/verifyCode.html', {'form': form, 'email': email, 'isEmailChange': True})

def switchEmail(request, newEmail):
    user = request.user
    oldEmail = user.email
    trustedDevice = mfa.isTrustedDevice(request, user)
    mfa.cancelPendingEmailChange(request)

    # Another account could have taken the address since the change was requested
    taken = User.objects.filter(email__iexact=newEmail).exclude(pk=user.pk).exists()
    if not taken:
        user.email = newEmail
        user.emailVerified = True
        try:
            with transaction.atomic():
                user.save(update_fields=['email', 'emailVerified'])
        except IntegrityError:
            user.email = oldEmail
            taken = True

    if taken:
        messages.error(request, 'That email address is now used by another account, so your email has not been changed.')
        return render(request, 'registration/verifyCode.html', {'isEmailChange': True})

    try:
        sendBrandedEmail(user, oldEmail, 'email address changed', 'emailChanged', {'newEmail': newEmail})
    except Exception:
        logger.exception('Failed to send email changed notice to user %s', user.pk)

    response = redirect('users:details')
    # Changing the email revokes trust, so restore it for this device if it had it
    if trustedDevice:
        mfa.setTrustedDevice(request, response, user)
    return response

@never_cache
@sensitive_post_parameters()
def adminLogin(request):
    """
    Replaces the admin login page, which would otherwise allow logging in without a code.
    """
    if not settings.EMAIL_MFA_ENABLED:
        return admin.site.login(request)

    nextURL = request.POST.get('next') or request.GET.get('next')
    if (not nextURL
            or not url_has_allowed_host_and_scheme(nextURL, allowed_hosts={request.get_host()}, require_https=request.is_secure())
            or urlparse(nextURL).path == request.path):
        nextURL = reverse('admin:index')

    if request.user.is_authenticated:
        if admin.site.has_permission(request):
            # Not redirect(), which would treat a next value that isn't a path as the name of a url
            return HttpResponseRedirect(nextURL)
        # Redirecting to the main login would loop because it redirects logged in users
        raise PermissionDenied("You do not have permission to access the admin site")

    return redirect_to_login(nextURL, reverse('login'))

class VerifiedEmailPasswordResetConfirmView(PasswordResetConfirmView):
    def form_valid(self, form):
        # Using the link proves control of the email address. Saved by the form along with the new password
        form.user.emailVerified = True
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
