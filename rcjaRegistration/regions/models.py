from django.db import models
from django.db.models.functions import Lower
from common.models import SaveDeleteMixin, validateForeignCountryMatches, eventScopeViewPermissions
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator, MinValueValidator, MaxValueValidator

from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.template.defaultfilters import filesizeformat
from common.fields import UUIDImageField

from rcjaRegistration.storageBackends import PublicMediaStorage

import bleach

PARTICIPANT_DEED_BLEACH_TAGS = ['p', 'b', 'i', 'u', 'em', 'strong', 'a', 'br', 'ol', 'ul', 'li']
TERMS_AND_CONDITIONS_BLEACH_TAGS = ['p', 'b', 'i', 'u', 'em', 'strong', 'a', 'br', 'ol', 'ul', 'li']

# Dot separated labels of lowercase letters, numbers and hyphens, that don't start or end with a hyphen
DOMAIN_REGEX = r'^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*\Z'

def splitCountryDomains(value):
    return [domain.strip(' ') for domain in value.split(',')]

def validateCountryDomains(value):
    validateDomain = RegexValidator(regex=DOMAIN_REGEX, message='Enter lowercase domains without the protocol, port or path.')
    domains = splitCountryDomains(value)
    for domain in domains:
        if len(domain) > 253:
            raise ValidationError('Each domain must be at most 253 characters.')
        validateDomain(domain)
    if len(domains) != len(set(domains)):
        raise ValidationError('Each domain may only be listed once.')

# **********MODELS**********

class Country(models.Model):
    name = models.CharField('Name', max_length=100, unique=True)
    alphaCode = models.CharField('Country code', max_length=3, unique=True, validators=[RegexValidator(regex=r'^[A-Z]{3}$', message='Enter a three-letter uppercase country code.')])
    associationMembershipEnabled = models.BooleanField('Association membership enabled', default=False)
    domain = models.CharField(
        'Domain',
        max_length=2048,
        unique=True,
        null=True,
        blank=True,
        validators=[validateCountryDomains],
        help_text='Comma-separated domains used to access this country, without the protocol, port or path. E.g. enter.example.com, www.example.com',
    )
    # Organisation details, defaults for blank fields are in regions.utils.getSiteDetails
    organisationName = models.CharField('Organisation name', max_length=100, blank=True, help_text='Displayed on the login page, emails and other pages. If blank the default is used.')
    organisationShortTitle = models.CharField('Organisation short title', max_length=100, blank=True, help_text='Displayed where not enough space for full organisation name. If blank the default is used.')
    supportEmail = models.EmailField('Support email', blank=True, help_text='If blank the default is used.')
    supportEmailSubject = models.CharField('Support email subject', max_length=100, blank=True, help_text='Subject of emails created from the support link on the login page. If blank the default is used.')
    termsAndConditions = models.TextField(
        'Terms and conditions',
        blank=True,
        help_text='HTML, sanitized on display. Allowed tags: p, br, b, strong, i, em, u, a, ul, ol, li. If blank the default terms and conditions are used.',
    )
    # Images
    logo = UUIDImageField('Logo', storage=PublicMediaStorage(), upload_prefix="CountryLogo", original_filename_field="logoOriginalFilename", null=True, blank=True)
    logoOriginalFilename = models.CharField('Logo original filename', max_length=300, null=True, blank=True, editable=False)
    squareLogo = UUIDImageField('Square logo', storage=PublicMediaStorage(), upload_prefix="CountrySquareLogo", original_filename_field="squareLogoOriginalFilename", null=True, blank=True, help_text='Used for the browser tab and phone home screen icons. Should be a square PNG, at least 512x512 pixels, with a solid background.')
    squareLogoOriginalFilename = models.CharField('Square logo original filename', max_length=300, null=True, blank=True, editable=False)
    loginSplashImage = UUIDImageField('Login splash image', storage=PublicMediaStorage(), upload_prefix="CountryLoginSplashImage", original_filename_field="loginSplashImageOriginalFilename", null=True, blank=True)
    loginSplashImageOriginalFilename = models.CharField('Login splash image original filename', max_length=300, null=True, blank=True, editable=False)

    # Invoices
    invoiceFromName = models.CharField('Invoice from name', max_length=50, default='Enter invoice from name here.')
    invoiceFromDetails = models.TextField('Invoice from details', default='Enter invoice from details here.')
    invoiceFooterMessage = models.TextField('Invoice footer message', default='Enter invoice footer message here.')
    firstInvoiceNumber = models.PositiveIntegerField('First invoice number', default=1)
    # Tax and currency, copied to each event when it is created
    currencyCode = models.CharField('Currency code', max_length=3, default='', validators=[RegexValidator(regex=r'^[A-Z]{3}$', message='Enter a three-letter uppercase currency code.')], help_text='ISO 4217 code, e.g. AUD. Used on invoices and by PayPal. Changes only apply to new events.')
    currencySymbol = models.CharField('Currency symbol', max_length=5, default='$', help_text='Displayed before amounts. Changes only apply to new events.')
    taxPercentage = models.DecimalField('Tax percentage', max_digits=6, decimal_places=3, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)], help_text='E.g. 10 for 10%. 0 for no tax. Changes only apply to new events.')
    taxName = models.CharField('Tax name', max_length=20, default='Tax', help_text='Name of the tax on invoices, e.g. GST or VAT. Changes only apply to new events.')
    # PayPal
    paypalCountryCode = models.CharField('PayPal country code', max_length=2, blank=True, validators=[RegexValidator(regex=r'^[A-Z]{2}$', message='Enter a two-letter uppercase country code.')], help_text='Two-letter country code passed to PayPal, e.g. AU.')
    paypalFeeMultiplier = models.DecimalField('PayPal fee multiplier', max_digits=7, decimal_places=5, default=1, validators=[MinValueValidator(1)], help_text='The amount due is multiplied by this for PayPal payments, e.g. 1.0275 to add 2.75%. 1 for no percentage fee.')
    paypalFeeConstant = models.DecimalField('PayPal fixed fee', max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0)], help_text='Added to PayPal payments after the multiplier. 0 for no fixed fee.')
    # Surcharge
    surchargeAmount = models.FloatField('Surcharge amount', default=0, help_text="Amount includes tax.")
    surchargeName = models.CharField('Surcharge name', max_length=30, default='Surcharge', help_text="Name of the surcharge on the invoice.")
    surchargeInvoiceDescription = models.CharField('Surcharge invoice description', max_length=70, blank=True, help_text="Appears in small text below the surcharge name on the invoice.")
    surchargeEventDescription = models.CharField('Surcharge event page description', max_length=200, blank=True, help_text="Appears on the event page below the surcharge amount.")

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Country'
        verbose_name_plural = 'Countries'
        ordering = ['name']

    def clean(self):
        super().clean()
        if self.domain:
            domains = set(splitCountryDomains(self.domain))
            for other in Country.objects.exclude(pk=self.pk).exclude(domain__isnull=True).exclude(domain=''):
                if domains.intersection(splitCountryDomains(other.domain)):
                    raise ValidationError({'domain': 'A domain is already used by another country.'})

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return [
            'view',
        ]

    @classmethod
    def countryWideCoordinatorPermissions(cls, level):
        if level in ['full']:
            return [
                'view',
                'change',
            ]
        return cls.stateCoordinatorPermissions(level)

    stateCoordinatorViewCountryWide = True

    # Used in coordinator country permission checking
    def getCountry(self):
        return self

    eventCoordinatorScope = 'state'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

    # *****Save & Delete Methods*****


    # *****Methods*****

    # *****Get Methods*****

    def organisationNameOrCountryName(self):
        return self.organisationName or self.name

    # Image methods

    def logoFilesize(self):
        return filesizeformat(self.logo.size)
    logoFilesize.short_description = 'Size'

    def logoTag(self):
        return format_html('<img src="{}" height="200" />', self.logo.url)
    logoTag.short_description = 'Preview'

    def squareLogoFilesize(self):
        return filesizeformat(self.squareLogo.size)
    squareLogoFilesize.short_description = 'Size'

    def squareLogoTag(self):
        return format_html('<img src="{}" height="200" />', self.squareLogo.url)
    squareLogoTag.short_description = 'Preview'

    def loginSplashImageFilesize(self):
        return filesizeformat(self.loginSplashImage.size)
    loginSplashImageFilesize.short_description = 'Size'

    def loginSplashImageTag(self):
        return format_html('<img src="{}" height="200" />', self.loginSplashImage.url)
    loginSplashImageTag.short_description = 'Preview'

    def bleachedTermsAndConditions(self):
        return mark_safe(bleach.clean(
            self.termsAndConditions,
            tags=TERMS_AND_CONDITIONS_BLEACH_TAGS,
        ))

    def __str__(self):
        return self.name

    # *****CSV export methods*****

    # *****Email methods*****

class State(SaveDeleteMixin, models.Model):
    country = models.ForeignKey(Country, verbose_name='Country', on_delete=models.PROTECT)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    name = models.CharField('Name', max_length=30)
    abbreviation = models.CharField('Abbreviation', max_length=3)
    # Type fields
    typeCompetition = models.BooleanField('Competition', default=False, help_text='Allow events to be created for this state. Once enabled cannot be disabled.')
    typeUserRegistration = models.BooleanField('User registration', default=False, help_text='Allow users to register to this state. Once enabled cannot be disabled.')
    typeCountryWide = models.BooleanField('Country-wide', default=False, help_text='Associate this state with country-wide events.')
    typeWebsite = models.BooleanField('Website', default=False, help_text='Display this state on the public website.')
    # Bank details
    bankDetails = models.TextField('Bank details', blank=True, help_text='Shown on invoices. One item per line. Text after the first colon is shown in bold, e.g. BSB: 111222')
    paypalEmail = models.EmailField('PayPal email', blank=True)
    # Defaults
    defaultEventDetails = models.TextField('Default event details', blank=True)
    invoiceMessage = models.TextField('Invoice message', blank=True)
    participationDeedText = models.TextField(
        'Participation deed text',
        blank=True,
        help_text='Rich text shown to parents when signing an electronic participation deed. HTML is sanitized on display.',
    )
    # Default event image
    defaultEventImage = UUIDImageField('Default event image', storage=PublicMediaStorage(), upload_prefix="DefaultEventImage", original_filename_field="defaultEventImageOriginalFilename", null=True, blank=True)
    defaultEventImageOriginalFilename = models.CharField('Original filename', max_length=300, null=True, blank=True, editable=False)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'State'
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(Lower('name'), 'country', name='State_name_country'),
            models.UniqueConstraint(Lower('abbreviation'), 'country', name='State_abbreviation_country'),
            models.UniqueConstraint(fields=['country'], condition=models.Q(typeCountryWide=True), name='State_country_typeCountryWide', violation_error_message='A country-wide state already exists for this country.'),
        ]

    def clean(self):
        super().clean()
        errors = validateForeignCountryMatches(
            self,
            'country',
            [],
            reverseRelations={
                'region_set': 'country',
                'division_set': 'country',
                'coordinator_set': 'country',
                'school_set': 'country',
                'user_set': 'homeCountry',
                'event_set': 'state__country',
            },
        )

        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        if level == 'full':
            return [
                'view',
                'change'
            ]
        elif level in ['viewall', 'eventmanager', 'billingmanager', 'schoolmanager', 'webeditor']:
            return [
                'view',
            ]

        return []

    # Used in state coordinator permission checking
    def getState(self):
        return self

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.country

    eventCoordinatorScope = 'state'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

    # *****Save & Delete Methods*****

    def preSave(self):
        self.abbreviation = self.abbreviation.upper()

    # *****Methods*****

    # *****Get Methods*****

    # (label, value) for each line of the bank details, split on the first colon
    def bankDetailsLines(self):
        lines = []
        for line in self.bankDetails.splitlines():
            if not line.strip():
                continue
            label, colon, value = line.partition(':')
            lines.append(((label + colon).strip(), value.strip()))
        return lines

    # Image methods

    def defaultEventImageFilesize(self):
        return filesizeformat(self.defaultEventImage.size)
    defaultEventImageFilesize.short_description = 'Size'

    def defaultEventImageTag(self):
        return format_html('<img src="{}" height="200" />', self.defaultEventImage.url)
    defaultEventImageTag.short_description = 'Preview'

    def bleachedParticipationDeedText(self):
        return mark_safe(bleach.clean(
            self.participationDeedText,
            tags=PARTICIPANT_DEED_BLEACH_TAGS,
        ))

    def __str__(self):
        return self.name

    # *****CSV export methods*****

    # *****Email methods*****

class Region(models.Model):
    # Foreign keys
    country = models.ForeignKey(Country, verbose_name='Country', on_delete=models.PROTECT)
    state = models.ForeignKey('regions.State', verbose_name='State', on_delete=models.PROTECT, null=True, blank=True, limit_choices_to={'typeUserRegistration': True}, help_text='Leave blank for a country-wide region. Country-wide regions are only editable by country-wide administrators.')
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    name = models.CharField('Name', max_length=30)
    description = models.CharField('Description', max_length=200, blank=True, null=True)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Region'
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['country', 'name'], name='Region_country_name')]

    def clean(self):
        super().clean()
        errors = validateForeignCountryMatches(
            self,
            'country',
            ['state'],
            reverseRelations={
                'school_set': 'country',
                'user_set': 'homeCountry',
            },
        )

        # Check state change is compatible with existing linked objects
        if self.pk and self.state:
            if self.user_set.exclude(homeState=self.state).exists():
                errors.setdefault('__all__', []).append('State not compatible with existing users in this region')

            if self.school_set.exclude(state=self.state).exists():
                errors.setdefault('__all__', []).append('State not compatible with existing schools in this region')

        # Raise any errors
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        if level == 'full':
            return [
                'add',
                'view',
                'change',
                'delete',
            ]
        elif level in ['viewall', 'eventmanager', 'billingmanager', 'schoolmanager', 'webeditor']:
            return [
                'view',
            ]

        return []

    stateCoordinatorViewCountryWide = True

    # Used in state coordinator permission checking
    def getState(self):
        return self.state

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.country

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    def __str__(self):
        return self.name

    # *****CSV export methods*****

    # *****Email methods***** 
