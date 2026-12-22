from django import forms
from django.core.exceptions import ValidationError

from .models import WorkshopAttendee

from events.models import AvailableDivision
from events.forms import BaseEventAttendanceFormInitMixin
from students.views import getAllStudents, getAllTeachers, mentorPermission
from students.models import Person, Student
    
class WorkshopAttendeesForm(forms.Form):
    division = forms.ChoiceField(error_messages={'invalid_choice': "Select a valid choice. That choice is not one of the available choices."})
    def __init__(self, *args, user, event, **kwargs):
        super().__init__(*args, **kwargs)
        validDivisions = []
        for availableDivision in AvailableDivision.objects.filter(event=event):
            if not (availableDivision.maxDivisionRegistrationsForSchoolReached(user) or availableDivision.maxDivisionRegistrationsTotalReached()):
                validDivisions.append((availableDivision.division.id, availableDivision.division.name))

        self.fields['division'].choices = validDivisions

class AttendeeRemoveForm(forms.Form):
    id = forms.IntegerField(widget=forms.HiddenInput)
    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if "id" in self.initial:
            attendee = Person.objects.get(pk = self.initial["id"])
            self.name = attendee.firstName + " " + attendee.lastName
        else:
            self.name = ""


    def clean(self):    
        cleanedData = super().clean()

        if not Person.objects.filter(pk=cleanedData["id"]).exists():
            self.add_error('id', "The person you selected is not valid.")
            return cleanedData

        attendee = Person.objects.get(pk=cleanedData["id"])
        if not mentorPermission(attendee, self.user):
            self.add_error('id', "The person you selected is not valid.")

        return cleanedData

class WorkshopAttendeeFormSet(forms.BaseFormSet):
    def clean(self):
        numStudents = 0
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            numStudents += 1
        if numStudents <= 0:
            raise ValidationError("Please submit at least 1 attendee.")

        original = dict()
        for initial in self.initial:
            original[initial["id"]] = 0
        for form in self.forms:
            id = form.cleaned_data.get("id")
            if id in original:
                original[id] += 1
        for id, count in original.items():
            if count != 1:
                raise ValidationError("Please submit all original attendees or mark them for deletion.")

class WorkshopAttendeeForm(BaseEventAttendanceFormInitMixin, forms.ModelForm):
    class Meta:
        model = WorkshopAttendee
        fields= [
            'division',
            'event',
            'attendee',
            'school',
            'campus'
        ]

    def clean(self):    
        cleanedData = super().clean()

        if WorkshopAttendee.objects.filter(attendee__pk=cleanedData['attendee'], event = self.instance.event).exclude(pk = self.instance).exists():
            print("ERROR")
            self.add_error('attendee', "The attendee is already attending this event.")
            return cleanedData
        return cleanedData