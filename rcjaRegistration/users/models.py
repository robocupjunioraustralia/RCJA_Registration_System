from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
import django.apps as djangoApps
from common.models import SaveDeleteMixin, validateForeignCountryMatches, eventScopeViewPermissions
from django.core.exceptions import PermissionDenied
from django.core.validators import RegexValidator

from django.contrib.auth.models import Permission

import re

class UserManager(BaseUserManager):
    """Define a model manager for User model with no username field"""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        """Create and save a User with the given email and password."""
        if not email:
            raise ValueError('The given email must be set')
        home_country = extra_fields.pop('homeCountry', None)
        home_country_id = extra_fields.get('homeCountry_id')
        if home_country is not None and home_country_id is not None:
            raise ValueError('Specify either homeCountry or homeCountry_id, not both')
        if home_country in (None, '') and home_country_id in (None, ''):
            raise ValueError('The home country must be set')
        if home_country is not None:
            country_model = self.model._meta.get_field('homeCountry').remote_field.model
            if isinstance(home_country, country_model):
                extra_fields['homeCountry'] = home_country
            else:
                extra_fields['homeCountry_id'] = home_country
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        """Create and save a regular User with the given email and password."""
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):
        """Create and save a SuperUser with the given email and password."""
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self._create_user(email, password, **extra_fields)

    def get_by_natural_key(self, username):
        # Case insensitive username lookup
        return self.get(**{f'{self.model.USERNAME_FIELD}__iexact': username})

class User(SaveDeleteMixin, AbstractUser):
    """User model"""
    # Replace username with email
    username = None
    email = models.EmailField(_('email address'), unique=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['homeCountry']

    # Custom manager because no username field
    objects = UserManager()

    # Additional fields
    mobileNumber = models.CharField('Mobile number', max_length=12, null=True, blank=True, validators=[RegexValidator(regex=r"^[0-9a-zA-Z \-\_\(\)\+]*$", message="Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_()+ and space.")])
    homeCountry = models.ForeignKey('regions.Country', verbose_name='Home country', on_delete=models.PROTECT)
    homeState = models.ForeignKey('regions.State', verbose_name='Home state', on_delete=models.PROTECT, null=True, blank=True, limit_choices_to={'typeUserRegistration': True})
    homeRegion = models.ForeignKey('regions.Region', verbose_name='Home region', on_delete=models.PROTECT, null=True, blank=True)

    # Preferences and settings
    emailVerified = models.BooleanField('Email verified', default=False, editable=False)
    mobileNumberVerified = models.BooleanField('Mobile number verified', default=False, editable=False)
    currentlySelectedSchool = models.ForeignKey('schools.School', verbose_name='Currently selected school', on_delete=models.SET_NULL, null=True, blank=True, editable=False)
    currentlySelectedAdminYear = models.PositiveIntegerField('Currently selected admin year', null=True, blank=True, editable=False)
    currentlySelectedAdminState = models.ForeignKey('regions.State', verbose_name='Currently selected admin state', on_delete=models.SET_NULL, related_name='+', null=True, blank=True, editable=False)
    currentlySelectedAdminCountry = models.ForeignKey('regions.Country', verbose_name='Currently selected admin country', on_delete=models.SET_NULL, related_name='+', null=True, blank=True, editable=False)
    associationPromptShown = models.BooleanField('Association prompt shown', default=False, editable=False)
    adminChangelogVersionShown = models.PositiveIntegerField('Changelog version shown', editable=False, default=0)
    ADMIN_CHANGELOG_CURRENT_VERSION = 10

    # Flags
    forcePasswordChange = models.BooleanField('Force password change', default=False)
    forceDetailsUpdate = models.BooleanField('Force details update', default=False)

    # For axes to work
    backend = 'axes.backends.AxesBackend'

    # *****Clean*****

    def clean(self):
        super().clean()
        errors = validateForeignCountryMatches(self, 'homeCountry', ['homeState', 'homeRegion'])

        # Force case insentive email
        if User.objects.filter(email__iexact=self.email).exclude(pk=self.pk).exists():
            errors['email'] = _('User with this email address already exists.')

        # Validate region state
        if self.homeRegion and self.homeRegion.state is not None and self.homeRegion.state != self.homeState:
            errors['homeRegion'] = "Region not valid for selected state"

        if not re.match(r"^[0-9a-zA-Z \-\_]*$", self.first_name):
            errors['first_name'] = "Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_ and space."

        if not re.match(r"^[0-9a-zA-Z \-\_]*$", self.last_name):
            errors['last_name'] = "Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_ and space."

        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        if level in ['full']:
            return [
                'add',
                'view',
                'change',
            ]
        elif level in ['viewall', 'eventmanager', 'schoolmanager', 'billingmanager', 'webeditor']:
            return [
                'view',
            ]
        
        return []

    @classmethod
    def countryWideCoordinatorPermissions(cls, level):
        if level in ['full']:
            return [
                'add',
                'view',
                'change',
                'delete',
            ]
        return cls.stateCoordinatorPermissions(level)

    # Used in state coordinator permission checking
    def getState(self):
        return self.homeState

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.homeCountry

    # Coordinators can view users entered in events they coordinate, even if from another state or country
    eventCoordinatorScope = 'connected'
    connectedEventLookup = 'baseeventattendance__event'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

    # *****Save & Delete Methods*****

    def postSave(self):
        # Update user permissions in case is_superuser set or unset
        self.updateUserPermissions()

    # *****Methods*****

    def updateUserPermissions(self):
        from coordination.permissions import getEventCoordinatorPermissions

        # Get coordinator objects for this user
        coordinators = self.coordinator_set.all()
        eventCoordinators = self.eventcoordinator_set.all()

        # Staff flag
        self.is_staff = self.is_superuser or coordinators.exists() or eventCoordinators.exists()
        self.save(update_fields=['is_staff'], skipPrePostSave=True)

        # Set country filtering to None if no longer able to view that country
        viewableCountries = self.adminViewableCountries()
        if self.currentlySelectedAdminCountry and (viewableCountries.count() <= 1 or not viewableCountries.filter(pk=self.currentlySelectedAdminCountry.pk).exists()):
            self.currentlySelectedAdminCountry = None
            self.save(update_fields=['currentlySelectedAdminCountry'], skipPrePostSave=True)

        # Set year filtering to None if no longer able to view that year
        if self.currentlySelectedAdminYear and not self.adminViewableYears().filter(year=self.currentlySelectedAdminYear).exists():
            self.currentlySelectedAdminYear = None
            self.save(update_fields=['currentlySelectedAdminYear'], skipPrePostSave=True)

        # Set state filtering to None if no longer able to view that state
        if self.currentlySelectedAdminState and not self.adminViewableStates().filter(pk=self.currentlySelectedAdminState.pk).exists():
            self.currentlySelectedAdminState = None
            self.save(update_fields=['currentlySelectedAdminState'], skipPrePostSave=True)

        # Filter coordinator to currently selected country
        if self.currentlySelectedAdminCountry:
            coordinators = coordinators.filter(country=self.currentlySelectedAdminCountry)
            eventCoordinators = eventCoordinators.filter(event__state__country=self.currentlySelectedAdminCountry)

        # Permissions

        # Get permissions for all models for all states that this user is a coordinator of
        permissionsToAdd = []

        def addPermissions(permissionsToAdd, model, coordinator, permissionsLookupName):
            if hasattr(model, permissionsLookupName):
                permissionsToAdd += map(lambda x: f'{x}_{model._meta.object_name.lower()}', getattr(model, permissionsLookupName)(coordinator.permissionLevel))

        # Add permissions for each coordinator object
        for coordinator in coordinators:
            for model in djangoApps.apps.get_models():

                # If country-wide coordinator add country-wide permissions if they are defined
                # Otherwise add state permissions
                if coordinator.state is None and hasattr(model, 'countryWideCoordinatorPermissions'):
                    addPermissions(permissionsToAdd, model, coordinator, 'countryWideCoordinatorPermissions')

                else:
                    addPermissions(permissionsToAdd, model, coordinator, 'stateCoordinatorPermissions')

        for eventCoordinator in eventCoordinators:
            for model in djangoApps.apps.get_models():
                permissionsToAdd += [f'{x}_{model._meta.object_name.lower()}' for x in getEventCoordinatorPermissions(model, eventCoordinator.permissionLevel)]

        # Add permissions to user
        permissionObjects = Permission.objects.filter(codename__in=permissionsToAdd)
        self.user_permissions.clear()
        self.user_permissions.add(*permissionObjects)

    # Reset forcePasswordChange
    def set_password(self, password):
        super().set_password(password)
        self.forcePasswordChange = False

    def setCurrentlySelectedSchool(self):
        # Set currentlySelectedSchool to another school for this user or None if no other schools
        if self.schooladministrator_set.exists():
            self.currentlySelectedSchool = self.schooladministrator_set.first().school
        else:
            self.currentlySelectedSchool = None
        self.save(update_fields=['currentlySelectedSchool'])

    # *****Get Methods*****

    def isCountryWideCoordinator(self, permissionLevels):
        # This is not properly country aware will return True if user is a countryWide coordinator in any country
        # This is only used to set fields as required for state coordinators, and that is properly validated by the get_form override
        # This however is still useful as it renders the form with the field required for most users, which improves the user experience
        return self.coordinator_set.filter(state=None, permissionLevel__in=permissionLevels).exists()

    def adminViewableCountries(self):
        from regions.models import Country
        from regions.admin import CountryAdmin
        from coordination.permissions import coordinatorFilterQueryset, getFilteringPermissionLevels, getEventFilteringPermissionLevels

        countryFilterLookup = getattr(CountryAdmin, 'countryFilterLookup', False)

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(Country, ['view', 'change'])
        eventPermissionLevels = getEventFilteringPermissionLevels(Country, ['view'])

        try:
            return coordinatorFilterQueryset(Country.objects.all(), self, statePermissionLevels, countryWideCoordinatorPermissionLevels, False, False, countryFilterLookup, eventPermissionLevels)
        except PermissionDenied:
            return Country.objects.none()

    def adminViewableYears(self):
        from events.models import Year

        # Because not all permission levels are included in eventCoordinatorViewPermissions which year uses
        # Lax filter of years to include all years for a country that a user has permissions to
        years = Year.objects.order_by('-year')

        if not self.is_superuser:
            years = years.filter(country__in=self.adminViewableCountries())

        if self.currentlySelectedAdminCountry:
            years = years.filter(country=self.currentlySelectedAdminCountry)

        return years.values_list('year', flat=True).distinct()

    def adminViewableStates(self):
        from regions.models import Country, State
        from regions.admin import StateAdmin
        from coordination.permissions import coordinatorFilterQueryset, getFilteringPermissionLevels, selectedCountryFilterQueryset, getEventFilteringPermissionLevels

        statePermissionsFilterLookup = getattr(StateAdmin, 'statePermissionsFilterLookup', False)
        countryWidePermissionsFilterLookup = getattr(StateAdmin, 'countryWidePermissionsFilterLookup', False)
        countryFilterLookup = getattr(StateAdmin, 'countryFilterLookup', False)
        eventPermissionsFilterLookup = getattr(StateAdmin, 'eventPermissionsFilterLookup', False)

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(State, ['view', 'change'])
        eventPermissionLevels = getEventFilteringPermissionLevels(State, ['view'])

        try:
            queryset = coordinatorFilterQueryset(State.objects.all(), self, statePermissionLevels, countryWideCoordinatorPermissionLevels, statePermissionsFilterLookup, countryWidePermissionsFilterLookup, countryFilterLookup, eventPermissionLevels, eventPermissionsFilterLookup)
            return selectedCountryFilterQueryset(StateAdmin, queryset, self)
        except PermissionDenied:
            return State.objects.none()

    def missingRequiredQuestionResponses(self, country):
        from userquestions.models import Question

        # These are the required questions for the given country
        requiredQuestions = Question.objects.filter(required=True, country=country).count()

        # Need to check for questions responses that don't exist for required questions, and questions responses that exist but response=False
        requiredResponses = self.questionresponse_set.filter(response=True, question__required=True, question__country=country).count()

        return requiredQuestions != requiredResponses

    def strSchoolNames(self):
        return ", ".join(map(lambda x: str(x.school), self.schooladministrator_set.all()))
    strSchoolNames.short_description = "Schools"

    def strSchoolPostcodes(self):
        return ", ".join(map(lambda x: str(x.school.postcode) if x.school.postcode else "", self.schooladministrator_set.all()))
    strSchoolPostcodes.short_description = "School postcodes"

    def fullname_or_email(self):
        return self.get_full_name() or self.email

    def __str__(self):
        if self.get_full_name():
            return f"{self.get_full_name()} ({self.email})"
        return self.email

    # *****CSV export methods*****

    # *****Email methods*****

class EmailVerificationCode(models.Model):
    """
    The outstanding emailed code for a user and purpose, and the counters used to limit how many codes are sent.
    Only a keyed hash of the code is stored.
    """
    LOGIN = 'login'
    EMAIL_CHANGE = 'emailChange'
    purposeChoices = (
        (LOGIN, 'Login'),
        (EMAIL_CHANGE, 'Email change'),
    )

    user = models.ForeignKey(User, verbose_name='User', on_delete=models.CASCADE)
    purpose = models.CharField('Purpose', max_length=20, choices=purposeChoices)
    email = models.EmailField('Email') # The address the code was sent to
    codeHash = models.CharField('Code hash', max_length=64, blank=True) # Blank if the request was cancelled
    expires = models.DateTimeField('Expires')
    attempts = models.PositiveSmallIntegerField('Attempts', default=0)
    sentAt = models.DateTimeField('Sent at', null=True, blank=True)
    sendCount = models.PositiveSmallIntegerField('Send count', default=0)
    windowStart = models.DateTimeField('Send count window start')

    class Meta:
        verbose_name = 'Email verification code'
        constraints = [
            models.UniqueConstraint(fields=['user', 'purpose'], name='unique_verification_code_per_user_purpose'),
        ]

    def __str__(self):
        return f'{self.user} {self.get_purpose_display()}'
