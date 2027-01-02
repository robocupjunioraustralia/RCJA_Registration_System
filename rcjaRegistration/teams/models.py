from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from common.models import SaveDeleteMixin, validateForeignCountryMatches, eventScopeViewPermissions, eventScopeEditPermissions

from events.models import BaseEventAttendance, eventCoordinatorEditPermissions, eventCoordinatorViewPermissions

# **********MODELS**********

class PlatformCategory(models.Model):
    # Foreign keys
    country = models.ForeignKey('regions.Country', verbose_name='Country', on_delete=models.PROTECT)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    name = models.CharField('Name', max_length=60)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Platform Category'
        verbose_name_plural = 'Platform Categories'
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['country', 'name'], name='PlatformCategory_country_name')]

    def clean(self):
        super().clean()
        errors = validateForeignCountryMatches(
            self,
            'country',
            [],
            reverseRelations={
                'hardwareplatform_set': 'country',
                'softwareplatform_set': 'country',
            },
        )
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    eventCoordinatorScope = 'state'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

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

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    def __str__(self):
        return self.name

    # *****CSV export methods*****

    # *****Email methods*****

class HardwarePlatform(models.Model):
    # Foreign keys
    country = models.ForeignKey('regions.Country', verbose_name='Country', on_delete=models.PROTECT)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    name = models.CharField('Name', max_length=50)
    category = models.ForeignKey(PlatformCategory, verbose_name='Category', on_delete=models.SET_NULL, null=True, blank=True)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Hardware Platform'
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['country', 'name'], name='HardwarePlatform_country_name')]

    def clean(self):
        super().clean()
        errors = validateForeignCountryMatches(
            self,
            'country',
            ['category'],
            reverseRelations={
                'team_set': 'event__state__country',
            },
        )
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    eventCoordinatorScope = 'state'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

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

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    def __str__(self):
        return self.name

    # *****CSV export methods*****

    # *****Email methods*****

class SoftwarePlatform(models.Model):
    # Foreign keys
    country = models.ForeignKey('regions.Country', verbose_name='Country', on_delete=models.PROTECT)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    name = models.CharField('Name', max_length=50)
    category = models.ForeignKey(PlatformCategory, verbose_name='Category', on_delete=models.SET_NULL, null=True, blank=True)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Software Platform'
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['country', 'name'], name='SoftwarePlatform_country_name')]

    def clean(self):
        super().clean()
        errors = validateForeignCountryMatches(
            self,
            'country',
            ['category'],
            reverseRelations={
                'team_set': 'event__state__country',
            },
        )
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****
    eventCoordinatorScope = 'state'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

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

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    def __str__(self):
        return self.name

    # *****CSV export methods*****

    # *****Email methods*****

class Team(BaseEventAttendance):
    # Foreign keys
    hardwarePlatform = models.ForeignKey(HardwarePlatform, verbose_name='Hardware platform', on_delete=models.PROTECT, null=True, blank=True)
    softwarePlatform = models.ForeignKey(SoftwarePlatform, verbose_name='Software platform', on_delete=models.PROTECT, null=True, blank=True)

    # Fields
    name = models.CharField('Name', max_length=50, validators=[RegexValidator(regex=r"^[0-9a-zA-Z \-\_]*$", message="Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_ and space.")])
    withdrawn = models.BooleanField('Withdrawn', default=False, help_text='Selecting this box will remove the team from the scoring system but leave it on the invoice.')

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Team'
        ordering = ['event', 'school', 'division', 'name']

    eventTypeMapping = 'competition'

    def clean(self):
        super().clean()
        errors = {}

        if self.hardwarePlatform and self.hardwarePlatform.country != self.event.getCountry():
            errors['hardwarePlatform'] = 'Hardware platform country does not match the event country.'

        if self.softwarePlatform and self.softwarePlatform.country != self.event.getCountry():
            errors['softwarePlatform'] = 'Software platform country does not match the event country.'

        # Check team name unique
        if Team.objects.filter(event=self.event, name=self.name).exclude(pk=self.pk).exists():
            errors['name'] = 'Team with this name in this event already exists'

        # Raise any errors
        if errors:
            raise ValidationError(errors)

    # *****Permissions*****

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    def strNameAndSchool(self):
        if self.school:
            return f"{self.name} ({self.school})"

        return f"{self.name} ({self.mentorUser.fullname_or_email()})"

    def __str__(self):
        return f"{self.name} ({self.event.name} {self.event.year})"

    def deedSummary(self):
        from participationdeeds.participants import team_deed_counts
        complete, total = team_deed_counts(self)
        return f'{complete}/{total}'
    deedSummary.short_description = 'Participation Deeds'

    # *****CSV export methods*****

    # *****Email methods*****

class Student(SaveDeleteMixin, models.Model):
    # Foreign keys
    team = models.ForeignKey(Team, verbose_name='Team', on_delete=models.CASCADE)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    firstName = models.CharField('First name', max_length=50, validators=[RegexValidator(regex=r"^[0-9a-zA-Z \-\_']*$", message="Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_' and space.")])
    lastName = models.CharField('Last name', max_length=50, validators=[RegexValidator(regex=r"^[0-9a-zA-Z \-\_']*$", message="Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_' and space.")])
    yearLevel = models.PositiveIntegerField('Year level')
    genderOptions = (('male','Male'),('female','Female'),('other','Other'))
    gender = models.CharField('Gender', choices=genderOptions, max_length=10)
    participationDeed = models.ForeignKey(
        'participationdeeds.ParticipationDeed',
        verbose_name='Participation deed',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Student'
        ordering = ['team', 'lastName', 'firstName']

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return eventCoordinatorEditPermissions(level)

    # Used in state coordinator permission checking
    def getState(self):
        return self.team.event.state

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.team.event.state.country

    eventCoordinatorScope = 'event'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeEditPermissions(level)

    # Used in event coordinator permission checking
    def getEvent(self):
        return self.team.event

    # *****Save & Delete Methods*****

    def preSave(self):
        self.setPreviousTeamValue()

    def postSave(self):
        self.team.createUpdateInvoices()
        if self.teamValueChanged:
            self.previousTeam.createUpdateInvoices()

    def postDelete(self):
        self.team.createUpdateInvoices()

    # *****Methods*****

    # Check if team changed and record previous team on object
    def setPreviousTeamValue(self):
        self.teamValueChanged = False
        try:
            self.previousTeam = Student.objects.get(pk=self.pk).team

            if self.previousTeam != self.team:
                self.teamValueChanged = True

        except Student.DoesNotExist:
            pass

    # *****Get Methods*****

    def __str__(self):
        return f'{self.firstName} {self.lastName}'

    def teamPK(self):
        return self.team.pk
    teamPK.short_description = 'Team PK'

    def participationDeedComplete(self):
        return bool(self.participationDeed_id)
    participationDeedComplete.short_description = 'Participation Deed Complete'
    participationDeedComplete.boolean = True

    def participationDeedParentName(self):
        return self.participationDeed.parentName if self.participationDeed_id else ''
    participationDeedParentName.short_description = 'Parent/ Guardian Name'

    def participationDeedSignedDateTime(self):
        return self.participationDeed.signedDateTime if self.participationDeed_id else ''
    participationDeedSignedDateTime.short_description = 'Deed Signed Time'

    # *****CSV export methods*****

    # Returns index of this group membship in queryset of groupMemberships for this group
    def getStudentNumber(self):
        students = self.team.student_set.all()
        studentNumber = 1 # Start at 1 not 0 because columns should start at 1 not 0
        for student in students:
            if student == self:
                return studentNumber
            studentNumber += 1

    # List of all csv headers for instance of this model
    def csvHeaders(self):
        studentNumber = self.getStudentNumber()
        headers = [
            {'header': f'Member {studentNumber} First Name', 'order': f'{studentNumber}a'},
            {'header': f'Member {studentNumber} Last Name', 'order': f'{studentNumber}b'},
            {'header': f'Member {studentNumber} Year Level', 'order': f'{studentNumber}c'},
            {'header': f'Member {studentNumber} Gender', 'order': f'{studentNumber}d'},
            {'header': f'Member {studentNumber} Participation Deed Complete', 'order': f'{studentNumber}e'},
            {'header': f'Member {studentNumber} Parent/ Guardian Name', 'order': f'{studentNumber}f'},
            {'header': f'Member {studentNumber} Deed Signed Time', 'order': f'{studentNumber}g'},
        ]
        return headers

    # Dictionary of values for each header
    def csvValues(self):
        studentNumber = self.getStudentNumber()
        deed = self.participationDeed
        return {
            f'Member {studentNumber} First Name': self.firstName,
            f'Member {studentNumber} Last Name': self.lastName,
            f'Member {studentNumber} Year Level': self.yearLevel,
            f'Member {studentNumber} Gender': self.get_gender_display(),
            f'Member {studentNumber} Participation Deed Complete': 'Complete' if deed else 'Incomplete',
            f'Member {studentNumber} Parent/ Guardian Name': deed.parentName if deed else '',
            f'Member {studentNumber} Deed Signed Time': deed.signedDateTime if deed else '',
        }

    # *****Email methods*****
