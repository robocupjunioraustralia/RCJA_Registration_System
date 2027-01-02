from django.db import models
from django.db.models import F, Q
from common.models import SaveDeleteMixin, checkRequiredFieldsNotNone, validateForeignCountryMatches
from django.conf import settings
from django.core.exceptions import ValidationError

# **********MODELS**********

class Coordinator(SaveDeleteMixin, models.Model):
    # Foreign keys
    country = models.ForeignKey('regions.Country', verbose_name='Country', on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='User', on_delete=models.CASCADE)
    state = models.ForeignKey('regions.state', verbose_name='State', on_delete=models.CASCADE, null=True, blank=True) # Don't restrict to registration states to allow delegation of website administration
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    permissionLevelOptions = (
        ('viewall', 'View all'),
        ('eventmanager', 'Event manager'),
        ('schoolmanager', 'School manager'),
        ('billingmanager', 'Billing manager'),
        ('associationmanager', 'Association manager'),
        ('webeditor', 'Web editor'),
        ('full','Full'))
    permissionLevel = models.CharField('Permission level', max_length=20, choices=permissionLevelOptions)
    position = models.CharField('Position', max_length=50)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Coordinator'
        constraints = [
            models.UniqueConstraint(fields=['user', 'country', 'permissionLevel'], condition=Q(state=None), name='Coordinator_user_country_permissionLevel', violation_error_message='Coordinator with this user, country and permission level already exists.'),
            models.UniqueConstraint(fields=['user', 'state', 'permissionLevel'], name='Coordinator_user_state_permissionLevel'),
        ]
        ordering = ['state', 'user']

    def clean(self):
        super().clean()
        errors = validateForeignCountryMatches(self, 'country', ['state'])
        # Check required fields are not None
        checkRequiredFieldsNotNone(self, ['user', 'permissionLevel', 'position'])

        # Raise any errors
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
                'delete'
            ]
        
        return []

    # Used in state coordinator permission checking
    def getState(self):
        return self.state

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.country

    # *****Save & Delete Methods*****
    def preSave(self):
        if self.pk:
            self.previousUser = Coordinator.objects.get(pk=self.pk).user
    
    def postSave(self):
        self.user.updateUserPermissions()

        if hasattr(self, 'previousUser',) and self.user != self.previousUser:
            self.previousUser.updateUserPermissions()

    # *****Methods*****

    # *****Get Methods*****

    def userName(self):
        return self.user.fullname_or_email()
    userName.short_description = 'User'
    userName.admin_order_field = 'user'   

    def userEmail(self):
        return self.user.email
    userEmail.short_description = 'User email'
    userEmail.admin_order_field = 'user__email'

    def __str__(self):
        if self.state:
            return f'{self.userName()}: {self.state} - {self.get_permissionLevel_display()}'
        return f'{self.userName()}: {self.get_permissionLevel_display()}'

    # *****CSV export methods*****

    # *****Email methods*****

class EventCoordinator(SaveDeleteMixin, models.Model):
    # Foreign keys
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='User', on_delete=models.CASCADE)
    event = models.ForeignKey('events.Event', verbose_name='Event', on_delete=models.CASCADE)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    permissionLevelOptions = (
        ('viewall', 'View all'),
        ('full','Full'))
    permissionLevel = models.CharField('Permission level', max_length=20, choices=permissionLevelOptions)
    position = models.CharField('Position', max_length=50)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Event coordinator'
        constraints = [
            models.UniqueConstraint(fields=['user', 'event'], name='EventCoordinator_user_event', violation_error_message='This user is already a coordinator of this event.'),
        ]
        ordering = ['event', 'user']

    def clean(self):
        super().clean()
        checkRequiredFieldsNotNone(self, ['user', 'permissionLevel', 'position'])

    # *****Permissions*****
    # Who can appoint event coordinators. Deliberately no eventCoordinatorPermissions, so event coordinators can't
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        if level in ['full', 'eventmanager']:
            return [
                'add',
                'view',
                'change',
                'delete'
            ]
        elif level in ['viewall']:
            return [
                'view',
            ]

        return []

    # Used in state coordinator permission checking
    def getState(self):
        return self.event.state

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.event.state.country

    # *****Save & Delete Methods*****
    def preSave(self):
        if self.pk:
            self.previousUser = EventCoordinator.objects.get(pk=self.pk).user

    def postSave(self):
        self.user.updateUserPermissions()

        if hasattr(self, 'previousUser') and self.user != self.previousUser:
            self.previousUser.updateUserPermissions()

    # *****Get Methods*****

    def userName(self):
        return self.user.fullname_or_email()
    userName.short_description = 'User'
    userName.admin_order_field = 'user'   

    def userEmail(self):
        return self.user.email
    userEmail.short_description = 'User email'
    userEmail.admin_order_field = 'user__email'

    def __str__(self):
        return f'{self.user.fullname_or_email()}: {self.event} - {self.get_permissionLevel_display()}'
