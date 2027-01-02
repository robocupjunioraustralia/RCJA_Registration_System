from django.db import models
from django.forms import ModelForm
from django import forms
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http.request import split_domain_port
from django.views.decorators.debug import sensitive_variables
import logging

from regions.models import splitCountryDomains
from users.emails import sendBrandedEmail
from users.models import User

logger = logging.getLogger(__name__)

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

class ProfileForm(UserForm):
    """
    The user editing their own details. The email address is changed using ChangeEmailForm.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Posted values are ignored for disabled fields
        self.fields['email'].disabled = True

class ChangeEmailForm(forms.Form):
    email = forms.EmailField(
        label='New email address',
        widget=forms.EmailInput(attrs={'placeholder': 'New email address', 'autocomplete': 'email'}),
    )
    currentPassword = forms.CharField(
        label='Current password',
        strip=False,
        widget=forms.PasswordInput(attrs={'placeholder': 'Current password', 'autocomplete': 'current-password'}),
    )

    def __init__(self, *args, request, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request

    def clean_email(self):
        email = self.cleaned_data['email']
        if email == self.request.user.email:
            raise ValidationError('This is already your email address.')
        if User.objects.filter(email__iexact=email).exclude(pk=self.request.user.pk).exists():
            raise ValidationError('User with this email address already exists.')
        return email

    @sensitive_variables('password')
    def clean_currentPassword(self):
        password = self.cleaned_data['currentPassword']
        # authenticate rather than check_password so that failed attempts are limited by axes
        if authenticate(self.request, email=self.request.user.email, password=password) is None:
            raise ValidationError('Your current password was entered incorrectly.')
        return password

class VerifyCodeForm(forms.Form):
    # Named token so that it is scrubbed from error reports
    token = forms.CharField(
        label='Verification code',
        max_length=20,
        widget=forms.TextInput(attrs={'placeholder': '6 digit code', 'autocomplete': 'one-time-code', 'inputmode': 'numeric', 'autofocus': True}),
    )
    trustDevice = forms.BooleanField(required=False, initial=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        days = settings.EMAIL_MFA_TRUSTED_DEVICE_AGE // 86400
        self.fields['trustDevice'].label = f"Trust this device for {days} days (don't use on a shared computer)"

    def clean_token(self):
        return self.cleaned_data['token'].replace(' ', '')

class BrandedPasswordResetForm(PasswordResetForm):
    """
    Sends the reset email branded for, and linking to the domain of, the user's home country.
    """
    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email, html_email_template_name=None):
        user = context['user']
        domains = splitCountryDomains(user.homeCountry.domain) if user.homeCountry.domain else []
        requestDomain, port = split_domain_port(context['domain'])
        if domains and requestDomain not in domains:
            context['domain'] = f'{domains[0]}:{port}' if port else domains[0]

        # Errors are logged rather than raised so that the response doesn't reveal whether the account exists
        try:
            sendBrandedEmail(user, to_email, 'Password Reset', 'passwordReset', context)
        except Exception:
            logger.exception('Failed to send password reset email to %s', user.pk)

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
