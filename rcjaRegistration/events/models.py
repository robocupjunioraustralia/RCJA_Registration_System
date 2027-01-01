from django.db import models
from django.db.models import F, Q
from common.models import SaveDeleteMixin, checkRequiredFieldsNotNone, validateForeignCountryMatches, eventScopeViewPermissions, eventScopeEditPermissions
from django.conf import settings
from django.core.exceptions import ValidationError
from django.urls import reverse

import bleach
import datetime

from django.utils.html import format_html, mark_safe
from django.template.defaultfilters import filesizeformat
from common.fields import UUIDImageField

from rcjaRegistration.storageBackends import PublicMediaStorage
from django.templatetags.static import static

from invoices.models import Invoice
from schools.models import SchoolAdministrator

# **********MODELS**********

def eventCoordinatorEditPermissions(level):
    if level in ['full', 'eventmanager']:
        return [
            'add',
            'view',
            'change',
            'delete'
        ]
    elif level in ['viewall', 'billingmanager']:
        return [
            'view',
        ]
    
    return []

def eventCoordinatorViewPermissions(level):
    if level in ['full', 'viewall', 'eventmanager']:
        return [
            'view',
        ]

    return []

class DivisionCategory(models.Model):
    # Foreign keys
    country = models.ForeignKey('regions.Country', verbose_name='Country', on_delete=models.PROTECT)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    name = models.CharField('Name', max_length=60)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Division Category'
        verbose_name_plural = 'Division Categories'
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['country', 'name'], name='DivisionCategory_country_name')]

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return eventCoordinatorViewPermissions(level)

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

    stateCoordinatorViewCountryWide = True

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.country

    eventCoordinatorScope = 'state'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

    def clean(self):
        super().clean()
        errors = validateForeignCountryMatches(
            self,
            'country',
            [],
            reverseRelations={
                'division_set': 'country',
            },
        )
        if errors:
            raise ValidationError(errors)

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    def __str__(self):
        return self.name

    # *****CSV export methods*****

    # *****Email methods*****

class Division(models.Model):
    # Foreign keys
    country = models.ForeignKey('regions.Country', verbose_name='Country', on_delete=models.PROTECT)
    state = models.ForeignKey('regions.State', verbose_name='State', on_delete=models.PROTECT, null=True, blank=True, limit_choices_to={'typeCompetition': True}, help_text='Leave blank for a country-wide division. Country-wide divisions are only editable by country-wide administrators.')
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    name = models.CharField('Name', max_length=60)
    description = models.CharField('Description', max_length=200, blank=True)
    category = models.ForeignKey(DivisionCategory, verbose_name='Category', on_delete=models.SET_NULL, null=True, blank=True)
    active = models.BooleanField('Active', default=True)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Division'
        ordering = ['category', 'name']
        constraints = [models.UniqueConstraint(fields=['country', 'name'], name='Division_country_name')]

    def clean(self):
        super().clean()
        errors = validateForeignCountryMatches(
            self,
            'country',
            ['state', 'category'],
            reverseRelations={
                'availabledivision_set': 'event__state__country',
                'baseeventattendance_set': 'event__state__country',
            },
        )

        # Check changing state won't cause conflict
        if self.pk and self.state:
            if self.baseeventattendance_set.exclude(event__state=self.state).exists():
                errors.setdefault('__all__', [])
                errors['__all__'].append('State not compatible with existing event attendances in this division')

            if self.availabledivision_set.exclude(event__state=self.state).exists():
                errors.setdefault('__all__', [])
                errors['__all__'].append('State not compatible with existing available division for this division')

        # Raise any errors
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return eventCoordinatorEditPermissions(level)

    stateCoordinatorViewCountryWide = True

    eventCoordinatorScope = 'state'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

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
        if self.state:
            return f'{self.name} ({self.state})'
        return self.name

    # *****CSV export methods*****

    # *****Email methods*****

class Venue(models.Model):
    # Foreign keys
    state = models.ForeignKey('regions.State', verbose_name='State', on_delete=models.PROTECT, limit_choices_to={'typeCompetition': True})
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    name = models.CharField('Name', max_length=60)
    address = models.TextField('Address', blank=True)
    # Venue image
    venueImage = UUIDImageField('Venue image', storage=PublicMediaStorage(), upload_prefix="VenueImage", original_filename_field="venueImageOriginalFilename", null=True, blank=True)
    venueImageOriginalFilename = models.CharField('Original filename', max_length=300, null=True, blank=True, editable=False)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Venue'
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['name', 'state'], name='Venue_name_state')]

    def clean(self):
        errors = []

        # Check required fields are not None
        checkRequiredFieldsNotNone(self, ['state'])

        # Check changing state won't cause conflict
        if self.pk and self.event_set.exclude(state=self.state).exists():
            errors.append(ValidationError('State not compatible with existing events with this venue'))

        # Raise any errors
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return eventCoordinatorEditPermissions(level)

    # Used in state coordinator permission checking
    def getState(self):
        return self.state

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.state.country

    eventCoordinatorScope = 'state'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    # Image methods

    def venueImageFilesize(self):
        return filesizeformat(self.venueImage.size)
    venueImageFilesize.short_description = 'Size'

    def venueImageTag(self):
        return format_html('<img src="{}" height="200" />', self.venueImage.url)
    venueImageTag.short_description = 'Preview'

    def __str__(self):
        return self.name

    # *****CSV export methods*****

    # *****Email methods*****

class Year(models.Model):
    # Fields and primary key
    year = models.PositiveIntegerField('Year')
    country = models.ForeignKey('regions.Country', verbose_name='Country', on_delete=models.PROTECT)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    displayEventsOnWebsite = models.BooleanField('Display events on website', default=False)

    # *****Meta and clean*****
    class Meta:
        verbose_name = "Year"
        ordering = ['-year']
        constraints = [
            models.UniqueConstraint(fields=['country', 'year'], name='Year_country_year'),
        ]

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return eventCoordinatorViewPermissions(level)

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

    stateCoordinatorViewCountryWide = True

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.country

    def clean(self):
        super().clean()
        if self.pk:
            original = Year.objects.filter(pk=self.pk).values('country_id', 'year').first()
            if (original and (original['country_id'], original['year']) != (self.country_id, self.year)
                    and Event.objects.filter(state__country_id=original['country_id'], year=original['year']).exists()):
                raise ValidationError('Cannot change the country or year while events exist for this year')

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    def __str__(self):
        return str(self.year)

    # *****CSV export methods*****

    # *****Email methods*****

class Event(SaveDeleteMixin, models.Model):
    # Foreign keys
    year = models.PositiveIntegerField('Year')
    state = models.ForeignKey('regions.State', verbose_name = 'State', on_delete=models.PROTECT, limit_choices_to={'typeCompetition': True})
    countryWide = models.BooleanField('Country-wide event', default=False, help_text='Country-wide events appear to users as not belonging to a state. Recommended for national events. Billing still uses state based settings.')

    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)

    # Fields
    name = models.CharField('Name', max_length=50)
    eventTypeChoices = (('competition', 'Competition'), ('workshop', 'Workshop'))
    eventType = models.CharField('Event type', max_length=15, choices=eventTypeChoices, help_text='Competition is standard event with teams and students. Workshop has no teams or students, just workshop attendees.')
    statusChoices = (('draft', 'Draft'), ('published', 'Published'))
    status = models.CharField('Status', max_length=15, choices=statusChoices, default='draft', help_text="Event must be published to be visible and for people to register. Can't unpublish once people have registered.")
    cmsEventId = models.CharField('CMS Event ID', max_length=15, blank=False, null=True, editable=False, help_text='The ID of this event in the RCJ CMS')

    # Banner image
    eventBannerImage = UUIDImageField('Banner image', storage=PublicMediaStorage(), upload_prefix='EventBannerImage', original_filename_field='eventBannerImageOriginalFilename', null=True, blank=True)
    eventBannerImageOriginalFilename = models.CharField('Original filename', max_length=300, null=True, blank=True, editable=False)

    # Dates
    startDate = models.DateField('Event start date', blank=True, null=True)
    endDate = models.DateField('Event end date', blank=True, null=True)
    registrationsOpenDate = models.DateField('Registrations open date', blank=True, null=True)
    registrationsCloseDate = models.DateField('Registration close date', blank=True, null=True)

    # Team details
    maxMembersPerTeam = models.PositiveIntegerField('Max members per team', default=4)
    event_maxRegistrationsPerSchool = models.PositiveIntegerField('Max registrations per school', null=True, blank=True, help_text='Leave blank for no limit. Only enforced on the mentor signup page, can be overridden in the admin portal.')
    event_maxRegistrationsForEvent = models.PositiveIntegerField('Max registrations for event', null=True, blank=True, help_text='Leave blank for no limit. Only enforced on the mentor signup page, can be overridden in the admin portal.')

    # Billing details
    entryFeeIncludesGST = models.BooleanField('Includes tax', default=True, help_text='Whether the prices specified on this page are tax inclusive or exclusive.')
    # Copied from the event's country so later changes don't affect existing events
    taxPercentage = models.DecimalField('Tax percentage', max_digits=6, decimal_places=3, default=0, editable=False)
    taxName = models.CharField('Tax name', max_length=20, default='Tax', editable=False)
    currencyCode = models.CharField('Currency code', max_length=3, default='', editable=False)
    currencySymbol = models.CharField('Currency symbol', max_length=5, default='$', editable=False)
    paymentDueDate = models.DateField('Payment due date', null=True, blank=True)

    # Competition billing settings
    billingTypeChoices = (('team', 'By team'), ('student', 'By student'))
    competition_defaultEntryFee = models.PositiveIntegerField('Default entry fee', blank=True, null=True)
    competition_billingType = models.CharField('Billing type', max_length=15, choices=billingTypeChoices, default='team')
    competition_specialRateNumber = models.PositiveIntegerField('Special rate number', null=True, blank=True, help_text="The number of teams specified will be billed at this rate. Subsequent teams will be billed at the default rate. Leave blank for no special rate.")
    competition_specialRateFee = models.PositiveIntegerField('Special rate fee', null=True, blank=True)

    # Workshop billing settings
    workshopTeacherEntryFee = models.PositiveIntegerField('Teacher entry fee', null=True)
    workshopStudentEntryFee = models.PositiveIntegerField('Student entry fee', null=True)

    # Surcharge
    eventSurchargeAmount = models.FloatField('Surcharge amount for event', default=0, editable=False) # Store the surcharge amount at the time of event creation so later changes don't affect past events

    # Event details
    directEnquiriesTo = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Direct enquiries to', on_delete=models.PROTECT, help_text="This person's name and email will appear on the event page")
    venue = models.ForeignKey(Venue, verbose_name='Venue', on_delete=models.PROTECT, null=True, blank=True)
    eventDetails = models.TextField('Event details', blank=True)
    additionalInvoiceMessage = models.TextField('Additional invoice message', blank=True, help_text='This appears below the state based invoice message on the invoice.')
    electronicParticipationDeedsEnabled = models.BooleanField(
        'Participation deeds',
        default=False,
        help_text='Allow parents to sign participation deeds electronically for this event.',
    )

    # Available divisions
    divisions = models.ManyToManyField(Division, verbose_name='Available divisions', through='AvailableDivision')

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Event'
        constraints = [
            models.UniqueConstraint(fields=['year', 'state', 'name'], name='Event_year_state_name'),
            models.CheckConstraint(check=models.Q(eventType='workshop') | models.Q(eventType='competition'), name='eventType_check'),
        ]
        ordering = ['-startDate']

    def clean(self):
        super().clean()
        errors = []
        # Check required fields are not None
        checkRequiredFieldsNotNone(self, ['state', 'year'])

        if not Year.objects.filter(country=self.state.country, year=self.year).exists():
            errors.append(ValidationError(f'{self.year} is not an available year for {self.state.country}'))

        # Validate status
        if self.pk and self.status != 'published' and (self.baseeventattendance_set.exists() or self.invoice_set.exists()):
            errors.append(ValidationError("Can't unpublish once teams or invoices created"))

        # Check close and end date after start dates
        if self.startDate is not None and self.endDate is not None and self.startDate > self.endDate:
            errors.append(ValidationError('Start date must not be after end date'))

        if self.registrationsOpenDate is not None and self.registrationsCloseDate is not None and self.registrationsOpenDate > self.registrationsCloseDate:
            errors.append(ValidationError('Registration open date must not be after registration close date'))

        if self.registrationsCloseDate is not None and self.startDate is not None and self.registrationsCloseDate > self.startDate:
            errors.append(ValidationError('Registration close date must be before or on event start date'))

        # Check either both start and end date or neither
        if (self.startDate is None) != (self.endDate is None):
            errors.append(ValidationError('Event start and end date must either both be set or both be blank'))
        
        # Check start and end date set if registrations close date set
        if self.registrationsCloseDate is not None and (self.startDate is None or self.endDate is None):
            errors.append(ValidationError('Event start and end date must be set if registrations close date is set'))
        
        # Check all dates set if registration open date set
        if self.registrationsOpenDate is not None and (self.startDate is None or self.endDate is None or self.registrationsCloseDate is None):
            errors.append(ValidationError('Event start date, event end date, and registrations close date must be set if registrations open date is set'))
        
        # Check default payment amount set if registration open date set for competitions
        if self.eventType == 'competition' and self.registrationsOpenDate is not None and self.competition_defaultEntryFee is None:
            errors.append(ValidationError('Default entry fee must be set if registrations open date is set'))

        # Check all details set if registrations exist - because registrationsOpenDate can only be set if all other dates set per above checks
        if self.pk and self.baseeventattendance_set.exists() and self.registrationsOpenDate is None:
            errors.append(ValidationError('All dates must be set once event registrations exist'))

        # Validate billing settings
        if (self.competition_specialRateNumber is None) != (self.competition_specialRateFee is None):
            errors.append(ValidationError('Both special rate number and fee must either be blank or not blank'))

        if self.pk and (self.competition_specialRateNumber is not None or self.competition_specialRateFee is not None) and self.availabledivision_set.exclude(division_billingType='event').exists():
            errors.append(ValidationError('Special rate billing on event is incompatible with division based billing settings'))

        if (self.competition_specialRateNumber is not None or self.competition_specialRateFee is not None) and self.competition_billingType != 'team':
            errors.append(ValidationError('Special billing rate only available for team billing'))

        # Validate division states
        if self.pk:
            if self.divisions.exclude(Q(state=None) | Q(state=self.state)).exists():
                errors.append(ValidationError('All division states must match event state'))

        # Validate venue state
        if self.venue and self.venue.state != self.state:
            errors.append(ValidationError('Venue must be from same state as event'))

        # Validate file upload deadline if start date or registrations clsoe date changed
        if self.pk and self.startDate is not None and self.eventavailablefiletype_set.filter(uploadDeadline__gt=self.startDate).exists():
            errors.append(ValidationError("Event start date must on or after file upload deadlines"))

        if self.pk and self.registrationsCloseDate is not None and self.eventavailablefiletype_set.filter(uploadDeadline__lt=self.registrationsCloseDate).exists():
            errors.append(ValidationError("Registration close date must on or before file upload deadlines"))

        # Raise any errors
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return eventCoordinatorEditPermissions(level)

    # Used in state coordinator permission checking
    def getState(self):
        return self.state

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.state.country

    eventCoordinatorScope = 'event'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        # Events are added and deleted by state and country coordinators
        if level in ['full']:
            return ['view', 'change']

        return eventScopeViewPermissions(level)

    # Used in event coordinator permission checking
    def getEvent(self):
        return self if self.pk else None

    # *****Save & Delete Methods*****

    def preSave(self):
        # Set workshop prices
        if self.workshopTeacherEntryFee is None:
            self.workshopTeacherEntryFee = self.competition_defaultEntryFee

        if self.workshopStudentEntryFee is None:
            self.workshopStudentEntryFee = self.competition_defaultEntryFee

        if self.eventType == 'workshop':
            # Set maxMembersPerTeam to 0 if eventType is workshop
            self.maxMembersPerTeam = 0

            # Set billing type to team or event if eventType is workshop
            self.competition_billingType = 'team'
            if self.pk:
                self.availabledivision_set.filter(division_billingType='student').update(division_entryFee=None)
                self.availabledivision_set.filter(division_billingType='student').update(division_billingType='event')

        # Snapshot the country's surcharge when the event is created.
        if self.pk is None:
            self.eventSurchargeAmount = self.state.country.surchargeAmount

        # Snapshot tax and currency, again if the event moves to another country
        if self.pk is None or Event.objects.filter(pk=self.pk).exclude(state__country=self.state.country).exists():
            country = self.state.country
            self.taxPercentage = country.taxPercentage
            self.taxName = country.taxName
            self.currencyCode = country.currencyCode
            self.currencySymbol = country.currencySymbol

        self.billingDetailsChanged = self.checkBillingDetailsChanged()

        self.eventConvertedToPaid = self.checkEventConvertedToPaid()

    def checkBillingDetailsChanged(self):
        try:
            previousEvent = Event.objects.get(pk=self.pk)
        except Event.DoesNotExist:
            # Return false on new event because no invoices can exist yet
            return False

        return (
            self.entryFeeIncludesGST != previousEvent.entryFeeIncludesGST or
            self.taxPercentage != previousEvent.taxPercentage or
            self.competition_defaultEntryFee != previousEvent.competition_defaultEntryFee or
            self.competition_billingType != previousEvent.competition_billingType or
            self.competition_specialRateNumber != previousEvent.competition_specialRateNumber or
            self.competition_specialRateFee != previousEvent.competition_specialRateFee or
            self.workshopTeacherEntryFee != previousEvent.workshopTeacherEntryFee or
            self.workshopStudentEntryFee != previousEvent.workshopStudentEntryFee
        )

    def checkEventConvertedToPaid(self):
        try:
            previousEvent = Event.objects.get(pk=self.pk)
        except Event.DoesNotExist:
            # Return false on new event because no invoices can exist yet
            return False

        return not previousEvent.paidEvent() and self.paidEvent()

    def postSave(self):
        if self.billingDetailsChanged: # Set in presave so can see the previous value before database operation
            for invoice in self.invoice_set.all():
                invoice.calculateAndSaveAllTotals()

        if self.eventConvertedToPaid:
            for baseEvemtAttendance in self.baseeventattendance_set.all():
                baseEvemtAttendance.createUpdateInvoices()

    # *****Methods*****

    # *****Get Methods*****

    def taxInclusiveString(self):
        if not self.taxPercentage:
            return ''
        inclusion = 'including' if self.entryFeeIncludesGST else 'excluding'
        return f' ({inclusion} {self.taxName})'

    def surchargeName(self):
        # For serializer
        return self.state.country.surchargeName

    def surchargeEventDescription(self):
        # For serializer
        return self.state.country.surchargeEventDescription
        
    def hasAllDates(self):
        return (
            self.registrationsOpenDate is not None and
            self.registrationsCloseDate is not None and
            self.startDate  is not None and
            self.endDate  is not None
        )
    
    def hasAllDetails(self):
        return self.hasAllDates() and (self.eventType == 'workshop' or self.competition_defaultEntryFee is not None)

    def registrationsOpen(self):
        if self.hasAllDetails():
            return self.registrationsCloseDate >= datetime.datetime.today().date() and self.registrationsOpenDate <= datetime.datetime.today().date()
        else:
            return False # Registration is not open until all details are added

    def registrationNotOpenYet(self):
        if self.hasAllDetails():
            return self.registrationsOpenDate > datetime.datetime.today().date()
        elif self.startDate is not None:
            return self.startDate > datetime.datetime.today().date() # This check stops events that are created but not updated from displaying indefinitely
        else:
            return True

    def published(self):
        return self.status == 'published'

    def paidEvent(self):
        # Competition
        if self.eventType == 'competition':
            if self.competition_defaultEntryFee is None:
                return False
            if self.competition_defaultEntryFee > 0 or (self.competition_specialRateFee and self.competition_specialRateFee > 0):
                return True

            return self.availabledivision_set.filter(division_entryFee__gt=0).exists()
        
        # Workshop
        if self.eventType == 'workshop':
            return bool((self.workshopTeacherEntryFee and self.workshopTeacherEntryFee > 0) or (self.workshopStudentEntryFee and self.workshopStudentEntryFee > 0))

    def getBaseEventAttendanceFilterDict(self, user):
        # Create dict of attributes to filter teams/ workshop attendees by
        if user.currentlySelectedSchool is not None:
            return {
                'event': self,
                'school': user.currentlySelectedSchool
            }
        else:
            # Independent, filter by mentor
            return {
                'event': self,
                'school': None,
                'mentorUser': user
            }

    def maxEventRegistrationsForSchoolReached(self, user):
        return self.event_maxRegistrationsPerSchool is not None and self.baseeventattendance_set.filter(**self.getBaseEventAttendanceFilterDict(user)).count() >= self.event_maxRegistrationsPerSchool

    def maxEventRegistrationsTotalReached(self):
        return self.event_maxRegistrationsForEvent is not None and self.baseeventattendance_set.count() >= self.event_maxRegistrationsForEvent

    def directEnquiriesToName(self):
        return self.directEnquiriesTo.fullname_or_email()
    directEnquiriesToName.short_description = 'Direct enquiries to'
    directEnquiriesToName.admin_order_field = 'directEnquiriesTo'   

    def directEnquiriesToEmail(self):
        return self.directEnquiriesTo.email
    directEnquiriesToEmail.short_description = 'Direct enquiries to email'
    directEnquiriesToEmail.admin_order_field = 'directEnquiriesTo__email'

    def get_absolute_url(self):
        return reverse('events:details', kwargs = {"eventID": self.id})

    def get_cms_url(self):
        return reverse('events:cms', kwargs = {"eventID": self.id})

    def boolWorkshop(self):
        return self.eventType == 'workshop'

    def registrationName(self):
        return 'workshop attendee' if self.boolWorkshop() else 'team'

    def bleachedEventDetails(self):
        return mark_safe(bleach.clean(self.eventDetails))

    def registrationsAdminURL(self):
        if self.boolWorkshop():
            return f"{reverse('admin:workshops_workshopattendee_changelist')}?event__id__exact={self.id}"
        return f"{reverse('admin:teams_team_changelist')}?event__id__exact={self.id}"

    def participationDeedsSummaryURL(self):
        return reverse('participationdeeds:coordinator_summary', kwargs={'eventID': self.id})

    # Image methods

    def effectiveBannerImageURL(self):
        if self.eventBannerImage:
            return self.eventBannerImage.url
        elif self.venue and self.venue.venueImage:
            return self.venue.venueImage.url
        elif self.state and self.state.defaultEventImage:
            return self.state.defaultEventImage.url
        else:
            return static("homeimage2.jpg")

    def effectiveBannerImageTag(self):
        return format_html('<img src="{}" height="200" />', self.effectiveBannerImageURL())
    effectiveBannerImageTag.short_description = 'Preview'

    def bannerImageFilesize(self):
        return filesizeformat(self.eventBannerImage.size)
    bannerImageFilesize.short_description = 'Size'

    def __str__(self):
        if not (self.countryWide or self.state.typeCountryWide):
            return f'{self.name} {self.year} ({self.state.abbreviation})'
        else:
            return f'{self.name} {self.year}'

    # *****CSV export methods*****

    # *****Email methods*****

class AvailableDivision(SaveDeleteMixin, models.Model):
    # Foreign keys
    event = models.ForeignKey(Event, verbose_name='Event', on_delete=models.CASCADE)
    division = models.ForeignKey(Division, verbose_name='Division', on_delete=models.CASCADE, limit_choices_to={'active': True})

    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)

    # Team details
    division_maxRegistrationsPerSchool = models.PositiveIntegerField('Max registrations per school', null=True, blank=True, help_text='Leave blank for no limit. Will override limit on event.')
    division_maxRegistrationsForDivision = models.PositiveIntegerField('Max registrations for division', null=True, blank=True, help_text='Leave blank for no limit. Will override limit on event.')

    # Billing details
    billingTypeChoices = (('event', 'Event settings'), ('team', 'By team'), ('student', 'By student'))
    division_billingType = models.CharField('Billing type', max_length=15, choices=billingTypeChoices, default='event')
    division_entryFee = models.PositiveIntegerField('Division entry fee', null=True, blank=True)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Available Division'
        constraints = [models.UniqueConstraint(fields=['event', 'division'], name='AvailableDivision_event_division')]
        ordering = ['event', 'division']

    def clean(self):
        super().clean()
        errors = []
        # Check required fields are not None
        checkRequiredFieldsNotNone(self, ['event', 'division'])

        if self.division.country != self.event.state.country:
            errors.append(ValidationError('Division country must match event country'))

        # Validate division_entryFee and division_billingType
        if self.division_billingType == 'event' and self.division_entryFee is not None:
            errors.append(ValidationError('Division entry fee must be blank if event billing settings selected'))

        if self.division_billingType != 'event' and self.division_entryFee is None:
            errors.append(ValidationError('Division entry fee must not be blank if event billing settings not selected'))

        # Validate division_billingType
        if self.division_billingType != 'event' and (self.event.competition_specialRateNumber is not None or self.event.competition_specialRateFee is not None):
            errors.append(ValidationError('Special rate billing on event is incompatible with division based billing settings'))

        if self.division_billingType == 'student' and self.event.eventType == 'workshop':
            errors.append(ValidationError('Student billing not available on workshops, use team billing which bills per attendee'))

        # Validate division state
        if self.division.state is not None and self.division.state != self.event.state:
            errors.append(ValidationError('Division state must match event state'))

        # Raise any errors
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return eventCoordinatorEditPermissions(level)

    # Used in state coordinator permission checking
    def getState(self):
        return self.event.state

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.event.state.country

    eventCoordinatorScope = 'event'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeEditPermissions(level)

    # Used in event coordinator permission checking
    def getEvent(self):
        return self.event

    # *****Save & Delete Methods*****

    def postSave(self):
        for invoice in self.event.invoice_set.all():
            invoice.calculateAndSaveAllTotals()

    def postDelete(self):
        for invoice in self.event.invoice_set.all():
            invoice.calculateAndSaveAllTotals()

    # *****Methods*****

    # *****Get Methods*****

    def maxDivisionRegistrationsForSchoolReached(self, user):
        return self.division_maxRegistrationsPerSchool is not None and self.division.baseeventattendance_set.filter(**self.event.getBaseEventAttendanceFilterDict(user)).count() >= self.division_maxRegistrationsPerSchool

    def maxDivisionRegistrationsTotalReached(self):
        return self.division_maxRegistrationsForDivision is not None and self.division.baseeventattendance_set.filter(event=self.event).count() >= self.division_maxRegistrationsForDivision

    def __str__(self):
        return str(self.division)

    # *****CSV export methods*****

    # *****Email methods*****

class BaseEventAttendance(SaveDeleteMixin, models.Model):
    # Foreign keys
    event = models.ForeignKey('events.Event', verbose_name='Event', on_delete=models.CASCADE, limit_choices_to={'status': 'published'})
    division = models.ForeignKey('events.Division', verbose_name='Division', on_delete=models.PROTECT)

    # User and school foreign keys
    mentorUser = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='Mentor', on_delete=models.PROTECT)
    school = models.ForeignKey('schools.School', verbose_name='School', on_delete=models.PROTECT, null=True, blank=True)
    campus = models.ForeignKey('schools.Campus', verbose_name='Campus', on_delete=models.PROTECT, null=True, blank=True)

    # Advanced billing
    invoiceOverride =models.ForeignKey('invoices.Invoice', verbose_name='Invoice override', on_delete=models.PROTECT, null=True, blank=True, help_text='Select an invoice to bill this team/ attendee to instead of the default behaviour.')

    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)

    # Fields
    copiedFrom = models.ForeignKey('BaseEventAttendance', on_delete=models.SET_NULL, related_name='copiedTo', verbose_name='Copied from', blank=True, null=True, editable=False)
    notes = models.TextField('Notes', blank=True)
    csv_imported = models.BooleanField('CSV imported', default=False, editable=False)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Base attendance'

    def clean(self):
        errors = []
        checkRequiredFieldsNotNone(self, ['event', 'division'])

        # Check correct event type for child
        # eventTypeMapping must be defined on child or defaults to validation errror
        if getattr(self, 'eventTypeMapping', None) != self.event.eventType:
            errors.append(ValidationError('This event attendance is incompatible with this event type'))

        # Check event is published
        if self.event.status != 'published':
            errors.append(ValidationError('Event must be published'))

        # Check campus school matches school on this object
        if self.campus and self.campus.school != self.school:
            errors.append(ValidationError('Campus school must match school'))

        # Check division is from correct country
        if self.division.country != self.event.state.country:
            errors.append(ValidationError('Division country must match event country'))

        # Check division is from correct state
        if self.division.state is not None and self.division.state != self.event.state:
            errors.append(ValidationError('Division state must match event state'))

        # Check mentor is admin of this object's school
        # Check not None because set after clean in frontend forms
        if getattr(self, 'mentorUser', None) and getattr(self, 'school', None):
            # Check not the current values in case mentor removed as admin of school after the event
            if not self.pk or self.mentorUser != BaseEventAttendance.objects.get(pk=self.pk).mentorUser or self.school != BaseEventAttendance.objects.get(pk=self.pk).school:
                if not SchoolAdministrator.objects.filter(user=self.mentorUser, school=self.school).exists():
                    errors.append(ValidationError(f"{self.mentorUser.get_full_name()} is not an administrator of {self.school}"))

        # Raise any errors
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return eventCoordinatorEditPermissions(level)

    # Used in state coordinator permission checking
    def getState(self):
        return self.event.state

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.event.state.country

    eventCoordinatorScope = 'event'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeEditPermissions(level)

    # Used in event coordinator permission checking
    def getEvent(self):
        return self.event

    # *****Save & Delete Methods*****

    def createUpdateInvoices(self):
        if self.event.paidEvent():
            if self.campusInvoicingEnabled():
                # Get or create invoice with matching campus
                invoice, created = Invoice.objects.get_or_create(
                    school=self.school,
                    campus=self.campus,
                    event=self.event,
                    defaults={
                        'invoiceToUser': self.mentorUser,
                        'country': self.event.state.country,
                    }
                )

            elif self.school:
                # Ignore campus and only look for matching school
                invoice, created = Invoice.objects.get_or_create(
                    school=self.school,
                    event=self.event,
                    defaults={
                        'invoiceToUser': self.mentorUser,
                        'country': self.event.state.country,
                    }
                )

            else:
                # Get invoice for this user for independent entry
                invoice, created = Invoice.objects.get_or_create(
                    invoiceToUser=self.mentorUser,
                    event=self.event,
                    school=None,
                    defaults={
                        'country': self.event.state.country,
                    }
                )

            if not created:
                invoice.calculateAndSaveAllTotals()

    def preSave(self):
        self.setPreviousSchoolValues()

    def postSave(self):
        self.createUpdateInvoices()
        if self.schoolValuesChanged:
            self.previousObject.createUpdateInvoices()
            
            if self.previousObject.invoiceOverride:
                self.previousObject.invoiceOverride.calculateAndSaveAllTotals()

        if self.invoiceOverride:
            self.invoiceOverride.calculateAndSaveAllTotals()

    def postDelete(self):
        self.createUpdateInvoices()

    # *****Methods*****

    # Check if school, mentorUser or campus changed
    def checkSchoolValuesChanged(self):
        return (
            self.school != self.previousObject.school or
            self.mentorUser != self.previousObject.mentorUser or
            self.campus != self.previousObject.campus or
            self.invoiceOverride != self.previousObject.invoiceOverride
        )

    # Get previous school, mentorUser and campus if changed and set fields on object with old values
    def setPreviousSchoolValues(self):
        self.schoolValuesChanged = False
        try:
            self.previousObject = BaseEventAttendance.objects.get(pk=self.pk)

            if self.checkSchoolValuesChanged():
                self.schoolValuesChanged = True

        except BaseEventAttendance.DoesNotExist:
            pass

    # *****Get Methods*****

    def eventAttendanceType(self):
        # Returns type of eventAttendance. e.g. team, workshopattendee
        for attr in ['team', 'workshopattendee']:
            if hasattr(self, attr):
                return attr

    def childObject(self):
        # Get team or workshop attendance object for this eventAttendee
        return getattr(self, self.eventAttendanceType())

    def strNameAndSchool(self):
        return self.childObject().strNameAndSchool()

    def __str__(self):
        return str(self.childObject())

    def homeState(self):
        if self.school:
            return self.school.state
        return self.mentorUser.homeState
    homeState.short_description = 'Home state'

    def homeRegion(self):
        if self.school:
            return self.school.region
        return self.mentorUser.homeRegion
    homeRegion.short_description = 'Home region'

    def schoolPostcode(self):
        if self.school:
            return self.school.postcode
        return None
    schoolPostcode.short_description = 'School postcode'

    def mentorUserName(self):
        return self.mentorUser.fullname_or_email()
    mentorUserName.short_description = 'Mentor'
    mentorUserName.admin_order_field = 'mentorUser'

    def mentorUserEmail(self):
        return self.mentorUser.email
    mentorUserEmail.short_description = 'Mentor email'
    mentorUserEmail.admin_order_field = 'mentorUser__email'

    def mentorUserPK(self):
        return self.mentorUser.pk
    mentorUserPK.short_description = 'Mentor PK'

    # Returns true if campus based invoicing enabled for this school for this event
    def campusInvoicingEnabled(self):
        if not self.school:
            return False

        # Check if at least one invoice has campus field set
        return Invoice.objects.filter(school=self.school, event=self.event, campus__isnull=False).exists()

    # Question responses
    # Makes the question responses queryset for the mentor available here for CSV export
    def mentor_questionresponse_set(self):
        return self.mentorUser.questionresponse_set

    # File upload

    def availableFileUploadTypes(self):
        return self.event.eventavailablefiletype_set.filter(uploadDeadline__gte=datetime.datetime.today())

    # *****CSV export methods*****

    # *****Email methods*****
