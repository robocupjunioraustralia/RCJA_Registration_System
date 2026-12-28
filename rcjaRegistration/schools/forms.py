from django.db import models
from django.forms import ModelForm
from .models import SchoolAdministrator, School, Campus
from django import forms

from users.models import User
from schools.models import Campus

class SchoolForm(ModelForm):
    class Meta:
        model = School
        fields = ['name', 'country', 'state', 'region', 'postcode']

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Set the country to the user's home country if this is a new school
        if self.instance.pk:
            country = self.instance.country
        else:
            country = user.homeCountry
            self.initial['country'] = country.id
        self.fields['country'].disabled = True
        self.fields['country'].widget = forms.HiddenInput()

        # Filter state and region to the school's country
        for field in ['state', 'region']:
            self.fields[field].queryset = self.fields[field].queryset.filter(country=country)

        # Make fields required
        for field in ['postcode']:
            self.fields[field].required = True

class SchoolEditForm(SchoolForm):
    addAdministratorEmail = forms.EmailField(label='Add administrator email', required=False)

class CampusForm(ModelForm):
    class Meta:
        model = Campus
        fields = ['name', 'postcode']

    # Make fields required
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in ['postcode']:
            self.fields[field].required = True

class SchoolAdministratorForm(ModelForm):
    class Meta:
        model = SchoolAdministrator
        fields = ['user', 'campus']

    # Override init to filter campus fk
    def __init__(self, *args, **kwargs):
        # Pop custom fields before init
        user = kwargs.pop('user', None)

        super().__init__(*args, **kwargs)

        # Filter campus to user's campuses
        self.fields['campus'].queryset = Campus.objects.filter(school=user.currentlySelectedSchool)

        # Make user not editable to prevent user field form being enumerated in drop down
        self.fields['user'].disabled = True
        # This is needed because even if disabled all of the options are available in the html
        # This works to prevent a data leak but it is not the best way of achieving this
        self.fields['user'].queryset = User.objects.filter(schooladministrator__school=user.currentlySelectedSchool)

class AdminSchoolsMergeForm(forms.Form):
    school1NewCampusName = forms.CharField(label="School 1 new campus name", required=False, max_length=Campus._meta.get_field('name').max_length)
    school2NewCampusName = forms.CharField(label="School 2 new campus name", required=False, max_length=Campus._meta.get_field('name').max_length)
    keepExistingCampuses = forms.BooleanField(label="Keep existing campuses", required=False)
