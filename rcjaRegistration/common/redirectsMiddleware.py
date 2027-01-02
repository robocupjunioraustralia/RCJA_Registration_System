from django.http import HttpResponseRedirect
from django.urls import reverse

class RedirectMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Only want to redirect on logged in pages

            # Check redirect conditions in this order
            redirectTo = None
            from schools.models import School
            from association.models import AssociationMember
            try:
                if request.user.forcePasswordChange:
                    redirectTo = reverse('password_change')
                elif request.user.forceDetailsUpdate or request.user.missingRequiredQuestionResponses(request.user.homeCountry):
                    redirectTo = reverse('users:details')
                elif request.user.currentlySelectedSchool and request.user.currentlySelectedSchool.forceSchoolDetailsUpdate:
                    redirectTo = reverse('schools:details')
                elif request.user.is_staff and request.user.adminChangelogVersionShown != request.user.ADMIN_CHANGELOG_CURRENT_VERSION:
                    redirectTo = reverse('users:adminChangelog')
                    request.user.adminChangelogVersionShown = request.user.ADMIN_CHANGELOG_CURRENT_VERSION
                    request.user.save(update_fields=['adminChangelogVersionShown'])
                elif (not request.user.is_superuser and request.user.is_staff) and request.user.homeCountry.associationMembershipEnabled:
                    try:
                        if not request.user.associationmember_set.get(country=request.user.homeCountry).rulesAcceptedDate:
                            redirectTo = reverse('association:membership')
                    except AssociationMember.DoesNotExist:
                        redirectTo = reverse('association:membership')

            except School.DoesNotExist:
                pass # If school just deleted don't attempt redirection

            neverRedirect = [
                reverse('users:termsAndConditions'),
                reverse('users:confirmEmailChange'),
            ]
            # Linked from My Details, so must be reachable while a details update is required
            if not request.user.forcePasswordChange:
                neverRedirect.append(reverse('users:changeEmail'))

            if redirectTo and request.path != redirectTo and request.path not in neverRedirect:
                return HttpResponseRedirect(redirectTo)

        return self.get_response(request)
