from django.db import models
from django.forms import ModelForm
from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.views.decorators.debug import sensitive_variables

from users.models import User

class UserForm(ModelForm):
    class Meta:
        model = User
        fields = [
            'first_name',
            'last_name',
            'email',
            'mobileNumber',
            'homeState',
            'homeRegion',
            'homeCountry',
        ]

    # Make fields required
    # Do at form level so can create incomplete users
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in ['first_name', 'last_name', 'mobileNumber', 'homeState', 'homeRegion']:
            self.fields[field].required = True

        # Country is not editable by the user, always comes from the instance
        self.fields['homeCountry'].disabled = True
        self.fields['homeCountry'].widget = forms.HiddenInput()

        # Filter state and region to the user's country
        for field in ['homeState', 'homeRegion']:
            self.fields[field].queryset = self.fields[field].queryset.filter(country=self.instance.homeCountry)

class UserSignupForm(UserForm):
    # Password fields
    password = forms.CharField(strip=False, widget=forms.PasswordInput(attrs={'placeholder':'Password', 'autocomplete': 'new-password'}))
    passwordConfirm = forms.CharField(strip=False, widget=forms.PasswordInput(attrs={'placeholder':'Confirm password', 'autocomplete': 'new-password'}))

    def __init__(self, *args, country, **kwargs):
        super().__init__(*args, instance=User(homeCountry=country), **kwargs)

    @sensitive_variables('cleaned_data', 'password', 'passwordConfirm')
    def clean(self):
        # Check password
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        passwordConfirm = cleaned_data.get("passwordConfirm")

        if password != passwordConfirm:
            raise forms.ValidationError("Passwords do not match")

        if not password:
            raise forms.ValidationError("Password must not be blank")

        validate_password(password)
