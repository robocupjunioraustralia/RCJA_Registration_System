from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.urls import reverse

import datetime

from .forms import AssociationMemberForm
from .models import AssociationMember

@login_required
def membership(request):
    if not request.user.homeCountry.associationMembershipEnabled:
        raise PermissionDenied("Association membership is not enabled for your country.")

    try:
        associationMember = request.user.associationmember_set.get(country=request.user.homeCountry)
    except AssociationMember.DoesNotExist:
        associationMember = None

    form = AssociationMemberForm(instance=associationMember)

    # The page is forced to show by the redirect middle ware if the user is staff and the rules have not been accepted
    pageForced = request.user.is_staff and not request.user.is_superuser and not (associationMember and associationMember.rulesAcceptedDate)

    if request.method == 'POST':
        # Create Post versions of forms
        form = AssociationMemberForm(request.POST, instance=associationMember)

        if form.is_valid():
            # Save form
            associationMember = form.save(commit=False)
            associationMember.user = request.user
            associationMember.country = request.user.homeCountry
            if not associationMember.membershipStartDate:
                associationMember.membershipStartDate = datetime.date.today()
            
            if not associationMember.rulesAcceptedDate:
                associationMember.rulesAcceptedDate = datetime.date.today()

            associationMember.save()

            return redirect(reverse('association:membership'))

    return render(request, 'association/membership.html', {'form': form, 'associationMember': associationMember, 'pageForced': pageForced})
