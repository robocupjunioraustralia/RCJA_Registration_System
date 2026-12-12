from typing import Any

from django import forms
from django.core.exceptions import ValidationError

from .models import Team
from students.models import Student
from students.views import mentorPermission

from events.forms import BaseEventAttendanceFormInitMixin

import datetime

class TeamForm(BaseEventAttendanceFormInitMixin, forms.ModelForm):
    class Meta:
        model = Team
        fields= ['division', 'event', 'name', 'hardwarePlatform', 'softwarePlatform', 'campus', 'school',]

    def __init__(self, *args, user, event, **kwargs):
        super().__init__(*args, user=user, event=event, **kwargs)
        for field in ['hardwarePlatform', 'softwarePlatform']:
            self.fields[field].required = True

class StudentRemoveForm(forms.Form):
    id = forms.IntegerField(widget=forms.HiddenInput)
    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if "id" in self.initial:
            student = Student.objects.get(pk = self.initial["id"])
            self.name = student.firstName + " " + student.lastName
        else:
            self.name = ""


    def clean(self) -> dict[str, Any]:
        cleanedData = super().clean()

        if not Student.objects.filter(pk=cleanedData["id"]).exists():
            self.add_error('id', "The student you selected is not valid.")
            return cleanedData

        student = Student.objects.get(pk=cleanedData["id"])
        if not mentorPermission(student, self.user):
            self.add_error('id', "The student you selected is not valid.")

        return cleanedData

class BaseStudentFormSet(forms.BaseFormSet):
    def clean(self):
        """Checks that no two articles have the same title."""

        numStudents = 0
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            numStudents += 1
        if numStudents <= 0:
            raise ValidationError("Please submit at least 1 student.")

        original = dict()
        for initial in self.initial:
            original[initial["id"]] = 0
        for form in self.forms:
            id = form.cleaned_data.get("id")
            if id in original:
                original[id] += 1
        for id, count in original.items():
            if count != 1:
                raise ValidationError("Please submit all original students or mark them for deletion.")
        
        