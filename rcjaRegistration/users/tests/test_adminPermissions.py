from common.baseTests import (
    Base_Test_CountryWideFullCoordinator,
    Base_Test_EventFullCoordinator,
    Base_Test_EventViewCoordinator,
    Base_Test_FullCoordinator,
    Base_Test_NotStaff,
    Base_Test_SuperUser,
    Base_Test_ViewCoordinator,
    ADDDELETE_PAGE_DENIED_VIEWONLY,
    GET_SUCCESS,
    POST_DENIED,
    POST_VALIDATION_FAILURE,
    createEvents,
    createTeams,
)
from django.test import TestCase
from django.urls import reverse

import datetime

from events.models import Event
from regions.models import Country
from teams.models import Team
from users.models import User

class User_Base:
    modelName = 'user'
    modelURLName = 'users_user'
    state1Obj = 'user_state1_school1_mentor1'
    state2Obj = 'user_state2_school3_mentor4'
    countryWideObj = 'user_country1_noState'
    country2Obj = 'user_country2_state1_school1_mentor1'
    country2CountryWideObj = 'user_country2_noState'
    visitorField = 'mentorUser'
    validPayload = {
        'email': 'new-user@user.com',
        'password1': 'chdj48958DJFHJGKDFNM',
        'password2': 'chdj48958DJFHJGKDFNM',
        'first_name': 'New',
        'last_name': 'User',
        'mobileNumber': '',
        'homeCountry': 0,
        'homeState': 0,
        'homeRegion': '',
        'is_active': 'on',
    }

    @classmethod
    def additionalSetup(cls):
        createEvents(cls)
        cls.user_country2_noState = User.objects.create_user(
            email='user_country2_noState@user.com',
            adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION,
            password=cls.password,
            homeCountry=cls.country2,
        )
        cls.user_country1_noState = User.objects.create_user(
            email='user_country1_noState@user.com',
            adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION,
            password=cls.password,
            homeCountry=Country.objects.get(alphaCode='AUS'),
        )

    @classmethod
    def updatePayload(cls):
        cls.validPayload['homeCountry'] = cls.state1.country.id
        cls.validPayload['homeState'] = cls.state1.id

    def testPostChange(self):
        if not hasattr(self, 'changePostCode'):
            return
        payload = self.validPayload.copy()
        payload.pop('password1', None)
        payload.pop('password2', None)
        payload.update({
            'schooladministrator_set-TOTAL_FORMS': 0,
            'schooladministrator_set-INITIAL_FORMS': 0,
            'schooladministrator_set-MIN_NUM_FORMS': 0,
            'schooladministrator_set-MAX_NUM_FORMS': 1000,
            'coordinator_set-TOTAL_FORMS': 0,
            'coordinator_set-INITIAL_FORMS': 0,
            'coordinator_set-MIN_NUM_FORMS': 0,
            'coordinator_set-MAX_NUM_FORMS': 1000,
            'questionresponse_set-TOTAL_FORMS': 0,
            'questionresponse_set-INITIAL_FORMS': 0,
            'questionresponse_set-MIN_NUM_FORMS': 0,
            'questionresponse_set-MAX_NUM_FORMS': 1000,
        })
        response = self.client.post(
            reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)),
            data=payload,
        )
        self.assertEqual(response.status_code, self.changePostCode)

    expectedAddInlines = []
    expectedMissingAddInlines = [
        'Coordinator of',
        'School administrator of',
        'Question Responses',
    ]

    expectedChangeInlines = [
        'School administrator of',
        'Question Responses',
    ]
    expectedMissingChangeInlines = [
        'Coordinator of',
    ]

    expectedAddEditableFields = [
        ('email', 'Email address'),
        ('password1', 'Password'),
        ('password2', 'Password confirmation'),
        ('first_name', 'First name'),
        ('last_name', 'Last name'),
        ('homeCountry', 'Home country'),
        ('homeState', 'Home state'),
    ]

    expectedChangeEditableFields = [
        ('email', 'Email address'),
        ('first_name', 'First name'),
        ('last_name', 'Last name'),
        ('homeCountry', 'Home country'),
        ('homeState', 'Home state'),
    ]

    expectedChangeReadonlyFields = [
        ('is_staff', 'Staff status'),
        ('is_superuser', 'Superuser status'),
        ('is_active', 'Active'),
        ('user_permissions', 'User permissions'),
        ('last_login', 'Last login'),
        ('date_joined', 'Date joined'),
    ]

class Test_User_NotStaff(User_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_User_SuperUser(User_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 18
    expectedStrings = [
        'super1@user.com',
        'super2@user.com',
        'user1@user.com',
        'user2@user.com',
        'user3@user.com',
        'user4@user.com',
        'user5@user.com',
        'user6@user.com',
        'user7@user.com',
        'user8@user.com',
        'user9@user.com',
        'user10@user.com',
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
        'nzmentor@user.com',
        'user_country1_noState@user.com',
        'user_country2_noState@user.com',
    ]
    expectedMissingStrings = []

    expectedCountry2ListItems = 5
    expectedCountry2Strings = [
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
        'nzmentor@user.com',
        'user_country2_noState@user.com',
    ]

    expectedChangeInlines = [
        'Coordinator of',
        'School administrator of',
        'Question Responses',
    ]
    expectedMissingChangeInlines = []

    expectedChangeEditableFields = [
        ('email', 'Email address'),
        ('first_name', 'First name'),
        ('last_name', 'Last name'),
        ('homeCountry', 'Home country'),
        ('homeState', 'Home state'),
        ('is_superuser', 'Superuser status'),
        ('is_active', 'Active'),
    ]
    expectedChangeReadonlyFields = [
        ('is_staff', 'Staff status'),
        ('user_permissions', 'User permissions'),
        ('last_login', 'Last login'),
        ('date_joined', 'Date joined'),
    ]

    def testListShowsPermissionStatus(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))

        self.assertIn('is_superuser', response.context['cl'].list_display)
        self.assertIn('is_active', response.context['cl'].list_display)
        self.assertContains(response, 'By superuser status')
        self.assertContains(response, 'By active')

class User_Coordinators_Base(User_Base):
    expectedCountry2ListItems = 4
    expectedCountry2Strings = [
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
        'nzmentor@user.com',
    ]
    expectedListItems = 7
    expectedStrings = [
        'super1@user.com',
        'user2@user.com',
        'user3@user.com',
        'user6@user.com',
        'user7@user.com',
        'user8@user.com',
        'user10@user.com',
    ]
    expectedMissingStrings = [
        'super2@user.com',
        'user1@user.com',
        'user4@user.com',
        'user5@user.com',
        'user9@user.com',
        'user_country1_noState@user.com',
        'user_country2_noState@user.com',
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
        'nzmentor@user.com',
    ]

    def testListHidesPermissionStatus(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))

        self.assertNotIn('is_superuser', response.context['cl'].list_display)
        self.assertNotIn('is_active', response.context['cl'].list_display)
        self.assertNotContains(response, 'By superuser status')
        self.assertNotContains(response, 'By active')

class Test_User_FullCoordinator(User_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
    deleteLoadsCode = 403

    def testBulkActionSkipsConnectedVisitor(self):
        visitor = self.user_country2_state1_school1_mentor1
        ownUser = self.user_state1_school1_mentor1
        self.enterVisitor(self.otherCountryVisitor)

        self.client.post(reverse(f'admin:{self.modelURLName}_changelist'), data={
            'action': 'setForcePasswordChange',
            '_selected_action': [visitor.pk, ownUser.pk],
        })

        visitor.refresh_from_db()
        ownUser.refresh_from_db()
        self.assertFalse(visitor.forcePasswordChange)
        self.assertTrue(ownUser.forcePasswordChange)

    def testPostAddWrongState(self):
        payload = self.validPayload.copy()
        payload['homeState'] = self.state2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

    def testCannotChangeSuperuser(self):
        response = self.client.get(
            reverse(f'admin:{self.modelURLName}_change', args=(self.user_state1_super1.id,))
        )
        self.assertEqual(response.status_code, GET_SUCCESS)
        self.assertNotContains(response, 'Save')
        self.assertNotContains(response, 'Save and continue editing')
        self.assertContains(response, 'Close')

    def testCannotDeleteSuperuser(self):
        response = self.client.get(
            reverse(f'admin:{self.modelURLName}_delete', args=(self.user_state1_super1.id,))
        )
        self.assertEqual(response.status_code, 403)

class Test_User_CountryWideFullCoordinator(User_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    expectedCountry2ListItems = 5
    expectedCountry2Strings = [
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
        'nzmentor@user.com',
        'user_country2_noState@user.com',
    ]
    country2AddPayload = {
        'homeCountry': 'country2',
        'homeState': 'country2_state1',
    }

    expectedListItems = 13
    expectedStrings = [
        'super1@user.com',
        'super2@user.com',
        'user1@user.com',
        'user2@user.com',
        'user3@user.com',
        'user4@user.com',
        'user5@user.com',
        'user6@user.com',
        'user7@user.com',
        'user8@user.com',
        'user9@user.com',
        'user10@user.com',
        'user_country1_noState@user.com',
    ]
    expectedMissingStrings = [
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
        'nzmentor@user.com',
        'user_country2_noState@user.com',
    ]

class Test_User_ViewCoordinator(User_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    expectedMissingAddInlines = []
    expectedAddEditableFields = []
    expectedChangeEditableFields = []

class User_EventCoordinators_Base(User_Coordinators_Base):
    # Only users entered in the coordinated event can be viewed
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'nzmentor@user.com',
    ]
    expectedListItems = 1
    expectedStrings = [
        'user6@user.com',
    ]
    expectedMissingStrings = [
        'super1@user.com',
        'super2@user.com',
        'user2@user.com',
        'user7@user.com',
        'user9@user.com',
        'user_country1_noState@user.com',
        'nzmentor@user.com',
    ]
    expectedTwoEventListItems = 2
    expectedTwoEventStrings = [
        'user9@user.com',
    ]

    # Users are view only, and no access to school administrators or coordinators
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED
    changePostCode = POST_DENIED

    expectedMissingAddInlines = []
    expectedAddEditableFields = []
    expectedChangeEditableFields = []
    expectedChangeInlines = []
    expectedMissingChangeInlines = [
        'Coordinator of',
        'School administrator of',
    ]

    @classmethod
    def additionalSetup(cls):
        super().additionalSetup()
        createTeams(cls)
        Team.objects.create(event=cls.state2_openCompetition, division=cls.division3, mentorUser=cls.user_state2_school3_mentor4, school=cls.school3_state2, name='Team 4')
        # Access to registered users only lasts for recent events
        Event.objects.update(year=datetime.date.today().year)

class Test_User_EventFullCoordinator(User_EventCoordinators_Base, Base_Test_EventFullCoordinator, TestCase):
    pass

class Test_User_EventViewCoordinator(User_EventCoordinators_Base, Base_Test_EventViewCoordinator, TestCase):
    pass
