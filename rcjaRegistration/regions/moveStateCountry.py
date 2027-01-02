"""
Superuser only page that moves a state, and everything that belongs to it, to another country.
Not linked from anywhere, navigate directly to regions/admin/moveStateCountry/<stateID>
"""
from django import forms
from django.contrib import messages
from django.contrib.admin.models import LogEntry, CHANGE
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import capfirst

import hashlib
import json
from typing import Callable, NamedTuple

from coordination.models import Coordinator
from eventfiles.models import EventAvailableFileType, MentorEventFileType, MentorEventFileUpload
from events.models import AvailableDivision, BaseEventAttendance, Division, DivisionCategory, Event, Year
from invoices.models import Invoice
from schools.models import School
from teams.models import HardwarePlatform, PlatformCategory, SoftwarePlatform, Team
from users.models import User

from .models import Country, Region, State

# **********CONFIGURATION**********

class StateObjects(NamedTuple):
    """Objects that belong to a single state, so their country always follows the state"""
    model: type
    stateLookup: str
    countryField: str = 'country'
    selectRelated: tuple = ()

class Reference(NamedTuple):
    """A foreign key to a shared object, countryLookup is the country the shared object must match"""
    model: type
    field: str
    countryLookup: str
    selectRelated: tuple = ()
    label: Callable = str

class SharedObjects(NamedTuple):
    """Objects that belong to a country but not a state, so can be used by multiple states"""
    model: type
    references: tuple

STATE_OBJECTS = [
    StateObjects(Region, 'state'),
    StateObjects(Division, 'state', selectRelated=('state',)),
    StateObjects(School, 'state'),
    StateObjects(User, 'homeState', 'homeCountry'),
    StateObjects(Coordinator, 'state', selectRelated=('state', 'user')),
    StateObjects(Invoice, 'event__state', selectRelated=('school', 'campus', 'invoiceToUser')),
]

# Categories must be after the objects that reference them, because duplicating an object creates another reference to its category
SHARED_OBJECTS = [
    SharedObjects(Region, (
        Reference(School, 'region', 'country'),
        Reference(User, 'homeRegion', 'homeCountry'),
    )),
    SharedObjects(Division, (
        Reference(AvailableDivision, 'division', 'event__state__country', ('event__state', 'division__state'), lambda obj: f'{obj.event}: {obj.division}'),
        Reference(BaseEventAttendance, 'division', 'event__state__country', ('team__event', 'workshopattendee__event')),
    )),
    SharedObjects(DivisionCategory, (
        Reference(Division, 'category', 'country', ('state',)),
    )),
    SharedObjects(HardwarePlatform, (
        Reference(Team, 'hardwarePlatform', 'event__state__country', ('event',)),
    )),
    SharedObjects(SoftwarePlatform, (
        Reference(Team, 'softwarePlatform', 'event__state__country', ('event',)),
    )),
    SharedObjects(PlatformCategory, (
        Reference(HardwarePlatform, 'category', 'country'),
        Reference(SoftwarePlatform, 'category', 'country'),
    )),
    SharedObjects(MentorEventFileType, (
        Reference(EventAvailableFileType, 'fileType', 'event__state__country', ('event__state', 'fileType')),
        Reference(MentorEventFileUpload, 'fileType', 'eventAttendance__event__state__country'),
    )),
]

# **********FORM**********

class MoveStateCountryForm(forms.Form):
    country = forms.ModelChoiceField(label='Country to move to', queryset=Country.objects.none())
    confirmation = forms.CharField(label='Confirmation', required=False)
    changesHash = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, state, **kwargs):
        super().__init__(*args, **kwargs)
        self.state = state
        self.fields['country'].queryset = Country.objects.exclude(pk=state.country_id)

    def confirmationText(self):
        return f"Confirm move of {self.state.name} to {self.cleaned_data['country'].name}"

    def checkConfirmed(self, changesHash):
        """Returns True if the changes are the ones the user was shown and they typed the confirmation text, otherwise adds errors to the form"""
        confirmed = True

        if self.cleaned_data['changesHash'] != changesHash:
            self.add_error(None, 'Nothing has been moved because the required changes are different to those last displayed. Check the changes below and confirm again.')
            confirmed = False

        if self.cleaned_data['confirmation'] != self.confirmationText():
            self.add_error('confirmation', f'Nothing has been moved. Enter "{self.confirmationText()}" exactly to confirm.')
            confirmed = False

        return confirmed

# **********MOVE**********

class StateCountryMover:
    """
    Makes the changes in the database and records them in sections.
    Must be run in a transaction. To preview the changes roll back the transaction after calling run.
    """
    def __init__(self, state, newCountry):
        self.state = state
        self.oldCountry = state.country
        self.newCountry = newCountry
        self.sections = {}

    def run(self):
        self.checkConflicts()
        self.moveState()
        for stateObjects in STATE_OBJECTS:
            self.moveStateObjects(stateObjects)

        # These rely on the state and its objects already being in the new country to determine which country needs each shared object
        movedYears = self.moveYears()
        self.raiseErrors([error for sharedObjects in SHARED_OBJECTS for error in self.moveSharedObjects(sharedObjects)])

        self.updateAdminUsers(movedYears)
        self.checkState(self.state.clean)

    # *****Recording*****

    def record(self, model, label, action, details):
        section = self.sections.setdefault(capfirst(str(model._meta.verbose_name_plural)), [])
        section.append({'object': str(label), 'action': action, 'details': details})

    def changesHash(self):
        """Identifies these changes, so can check they are the same as those the user was shown"""
        data = json.dumps([self.state.pk, self.oldCountry.pk, self.newCountry.pk, self.sections])
        return hashlib.sha256(data.encode()).hexdigest()

    # *****Validation*****

    def raiseErrors(self, errors):
        if errors:
            raise ValidationError(errors)

    def checkState(self, check):
        try:
            check()
        except ValidationError as e:
            raise ValidationError(e.messages)

    def checkConflicts(self):
        """Check uniqueness within the new country before changing anything, so that all conflicts can be displayed"""
        errors = []

        self.state.country = self.newCountry
        try:
            self.state.validate_constraints()
        except ValidationError as e:
            errors += e.messages

        for model in [Region, Division, School]:
            for obj in model.objects.filter(state=self.state).order_by('pk'):
                obj.country = self.newCountry
                try:
                    obj.validate_constraints()
                except ValidationError:
                    errors.append(f'{model._meta.verbose_name} "{obj.name}" already exists in {self.newCountry}. Rename one of them first.')

        invoiceNumbers = Invoice.objects.filter(event__state=self.state).values('invoiceNumber')
        conflictingNumbers = Invoice.objects.filter(country=self.newCountry, invoiceNumber__in=invoiceNumbers).order_by('invoiceNumber').values_list('invoiceNumber', flat=True)
        if conflictingNumbers:
            errors.append(f"Invoice numbers already used in {self.newCountry}: {', '.join(map(str, conflictingNumbers))}")

        self.raiseErrors(errors)

    # *****Changes*****

    def update(self, queryset, **values):
        # Queryset update doesn't set auto_now fields
        if any(field.name == 'updatedDateTime' for field in queryset.model._meta.get_fields()):
            values['updatedDateTime'] = timezone.now()
        queryset.update(**values)

    def countryChange(self):
        return f'{self.oldCountry} → {self.newCountry}'

    def moveState(self):
        self.record(State, self.state, 'Move', self.countryChange())
        self.update(State.objects.filter(pk=self.state.pk), country=self.newCountry)

    def moveStateObjects(self, stateObjects):
        queryset = stateObjects.model.objects.filter(**{stateObjects.stateLookup: self.state})
        for obj in queryset.select_related(*stateObjects.selectRelated).order_by('pk'):
            self.record(stateObjects.model, obj, 'Move', self.countryChange())
        self.update(queryset, **{stateObjects.countryField: self.newCountry})

    def moveOrDuplicate(self, obj, stillNeeded):
        """Returns the object to use in the new country"""
        model = type(obj)
        if not stillNeeded:
            self.record(model, obj, 'Move', self.countryChange())
            self.update(model.objects.filter(pk=obj.pk), country=self.newCountry)
            return obj

        self.record(model, obj, 'Duplicate', f'Copy to {self.newCountry}, still used in {self.oldCountry}')
        duplicate = model.objects.get(pk=obj.pk)
        duplicate.pk = None
        duplicate._state.adding = True
        duplicate.country = self.newCountry
        duplicate.save()
        return duplicate

    def recordUseExisting(self, obj):
        self.record(type(obj), obj, 'Use existing', f'Already exists in {self.newCountry}, {self.oldCountry} copy is unchanged')

    def moveYears(self):
        """Events match years by value, not foreign key. Returns the years no longer in the old country."""
        movedYears = []
        eventYears = Event.objects.filter(state=self.state).values('year')

        for year in Year.objects.filter(country=self.oldCountry, year__in=eventYears).order_by('year'):
            if Year.objects.filter(country=self.newCountry, year=year.year).exists():
                self.recordUseExisting(year)
                continue

            stillNeeded = Event.objects.filter(state__country=self.oldCountry, year=year.year).exists()
            self.moveOrDuplicate(year, stillNeeded)
            if not stillNeeded:
                movedYears.append(year.year)

        return movedYears

    def moveSharedObjects(self, sharedObjects):
        """Returns a list of errors"""
        model = sharedObjects.model
        errors = []

        for obj in model.objects.filter(country=self.oldCountry).order_by('pk'):
            references = [(reference, reference.model.objects.filter(**{reference.field: obj})) for reference in sharedObjects.references]

            if not any(queryset.filter(**{reference.countryLookup: self.newCountry}).exists() for reference, queryset in references):
                continue

            existing = model.objects.filter(country=self.newCountry, name=obj.name).first()
            if existing is None:
                stillNeeded = any(queryset.exclude(**{reference.countryLookup: self.newCountry}).exists() for reference, queryset in references)
                newObj = self.moveOrDuplicate(obj, stillNeeded)
            elif getattr(existing, 'state_id', None) is not None:
                errors.append(f'{model._meta.verbose_name} "{obj.name}" is needed in {self.newCountry} but already exists there for {existing.state} only. Rename one of them first.')
                continue
            else:
                self.recordUseExisting(obj)
                newObj = existing

            if newObj.pk != obj.pk:
                for reference, queryset in references:
                    self.updateReferences(reference, queryset.filter(**{reference.countryLookup: self.newCountry}), newObj)

        return errors

    def updateReferences(self, reference, queryset, newObj):
        fieldName = reference.model._meta.get_field(reference.field).verbose_name
        for obj in queryset.select_related(*reference.selectRelated).order_by('pk'):
            self.record(reference.model, reference.label(obj), 'Update', f'{fieldName} → {newObj} in {self.newCountry}')
        self.update(queryset, **{reference.field: newObj})

    def updateAdminUsers(self, movedYears):
        """Permissions depend on the selected admin country, and selections that can no longer be viewed must be cleared"""
        selectionFields = ['currentlySelectedAdminCountry', 'currentlySelectedAdminState', 'currentlySelectedAdminYear']

        users = User.objects.filter(
            Q(coordinator__state=self.state) |
            Q(eventcoordinator__event__state=self.state) |
            Q(currentlySelectedAdminState=self.state) |
            Q(currentlySelectedAdminYear__in=movedYears)
        ).distinct().order_by('pk')

        for user in users:
            previousValues = {field: getattr(user, field) for field in selectionFields}
            user.updateUserPermissions()
            for field, previousValue in previousValues.items():
                if getattr(user, field) != previousValue:
                    self.record(User, user, 'Update', f'{User._meta.get_field(field).verbose_name} cleared (was {previousValue})')

# **********VIEW**********

@login_required
def adminMoveStateCountry(request, stateID):
    if not request.user.is_superuser:
        raise PermissionDenied("Must be superuser")

    with transaction.atomic():
        # Lock so the same state can't be moved by two requests at once
        state = get_object_or_404(State.objects.select_for_update(), pk=stateID)
        oldCountry = state.country
        context = {
            'state': state,
            'oldCountry': oldCountry,
        }

        if request.method == 'POST':
            form = MoveStateCountryForm(request.POST, state=state)
            if form.is_valid():
                newCountry = form.cleaned_data['country']
                mover = StateCountryMover(state, newCountry)
                try:
                    # Changes are always made in the database, then rolled back unless confirmed
                    with transaction.atomic():
                        mover.run()
                        changesHash = mover.changesHash()
                        confirmed = 'move' in request.POST and form.checkConfirmed(changesHash)
                        if not confirmed:
                            transaction.set_rollback(True)

                    if confirmed:
                        message = f'Moved {state} from {oldCountry} to {newCountry}'
                        LogEntry.objects.log_actions(request.user.pk, [state], CHANGE, change_message=message, single_object=True)
                        messages.success(request, message)
                        return redirect(reverse('admin:regions_state_changelist'))

                    context.update({
                        'sections': mover.sections,
                        'changesHash': changesHash,
                        'newCountry': newCountry,
                        'confirmationText': form.confirmationText(),
                    })

                except ValidationError as e:
                    form.add_error(None, e)
        else:
            form = MoveStateCountryForm(state=state)

        context['form'] = form
        return render(request, 'regions/adminMoveStateCountry.html', context)
