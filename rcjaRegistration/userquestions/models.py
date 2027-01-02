from django.db import models
from django.conf import settings
from common.models import eventScopeViewPermissions

# **********MODELS**********

class Question(models.Model):
    # Fields and primary key
    country = models.ForeignKey('regions.Country', verbose_name='Country', on_delete=models.PROTECT)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    shortTitle = models.CharField('Short title', max_length=20, help_text="This will appear in the admin where the full question text won't fit. Users will never see this.")
    questionText = models.TextField('Question text')
    required = models.BooleanField('Required', default=True, help_text='Users must accept required questions to register')

    # *****Meta and clean*****
    class Meta:
        verbose_name = "Question"
        ordering = ['-required', '-creationDateTime']
        constraints = [models.UniqueConstraint(fields=['country', 'shortTitle'], name='Question_country_shortTitle')]

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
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
        
        return []

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.country

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    def __str__(self):
        return str(self.questionText)

    # *****CSV export methods*****

    # *****Email methods*****

class QuestionResponse(models.Model):
    # Fields and primary key
    question = models.ForeignKey(Question, verbose_name='Question', on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name='User', on_delete=models.CASCADE)
    # Creation and update time
    creationDateTime = models.DateTimeField('Creation date',auto_now_add=True)
    updatedDateTime = models.DateTimeField('Last modified date',auto_now=True)
    # Fields
    response = models.BooleanField('Response')

    # *****Meta and clean*****
    class Meta:
        verbose_name = "Question Response"
        ordering = ['question', 'user']
        constraints = [models.UniqueConstraint(fields=['question', 'user'], name='QuestionResponse_question_user')]

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        if level in ['full', 'viewall', 'eventmanager', 'schoolmanager', 'billingmanager']:
            return [
                'view',
            ]

        return []

    # Used in state coordinator permission checking
    def getState(self):
        return self.user.homeState

    # Used in coordinator country permission checking
    def getCountry(self):
        return self.user.homeCountry

    eventCoordinatorScope = 'connected'
    connectedEventLookup = 'user__baseeventattendance__event'

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return eventScopeViewPermissions(level)

    # *****Save & Delete Methods*****

    # *****Methods*****

    # *****Get Methods*****

    def __str__(self):
        return str(self.question)

    # *****CSV export methods*****

    # List of all csv headers for instance of this model
    def csvHeaders(self):
        return [
            {'header': self.question.shortTitle, 'order': self.question.shortTitle},
        ]

    # Dictionary of values for each header
    def csvValues(self):
        return {
            self.question.shortTitle: self.response,
        }

    # *****Email methods*****
