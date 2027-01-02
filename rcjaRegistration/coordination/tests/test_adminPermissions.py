from common.baseTests import Base_Test_NotStaff, Base_Test_SuperUser, Base_Test_FullCoordinator, Base_Test_CountryWideFullCoordinator, Base_Test_ViewCoordinator, Base_Test_EventFullCoordinator, Base_Test_EventViewCoordinator, EventCoordinatorNoAccessMixin, Base_Admin_Test, createEvents, POST_VALIDATION_FAILURE, GET_DENIED_ALL, POST_SUCCESS

from django.test import TestCase
from django.urls import reverse
from django.http import HttpRequest

from regions.models import State
from coordination.models import Coordinator, EventCoordinator

# Coordinator

class Coordinator_Base:
    modelName = 'Coordinator'
    modelURLName = 'coordination_coordinator'
    state1Obj = 'coord_state1_fullcoordinator'
    state2Obj = 'coord_state2_fullcoordinator'
    country2Obj = 'coord_country2_state1_fullcoordinator'
    validPayload = {
        'user': 0,
        'state': 0,
        'permissionLevel': 'full',
        'position': 'Position',
    }

    @classmethod
    def updatePayload(cls):
        cls.validPayload['state'] = cls.state1.id
        cls.validPayload['user'] = cls.user_state1_school1_mentor1.id
        cls.validPayload['country'] = cls.state1.country_id

class Test_Coordinator_NotStaff(Coordinator_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_Coordinator_SuperUser(Coordinator_Base, Base_Test_SuperUser, TestCase):
    expectedCountry2ListItems = 3
    expectedCountry2Strings = [
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
    ]

    expectedListItems = 7
    expectedStrings = [
        'user2@user.com',
        'user3@user.com',
        'user4@user.com',
        'user5@user.com',
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
    ]
    expectedMissingStrings = []

    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

class Coordinator_Coordinators_Base(Coordinator_Base):
    expectedCountry2ListItems = 3 # Includes the logged in user's country 2 coordinator
    expectedCountry2Strings = [
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
    ]

    expectedListItems = 2
    expectedStrings = [
        'user2@user.com',
        'user3@user.com',
    ]
    expectedMissingStrings = [
        'user4@user.com',
        'user5@user.com',
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
    ]

class Test_Coordinator_FullCoordinator(Coordinator_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'This field is required.')

    def testPostAddWrongState(self):
        payload = self.validPayload.copy()
        payload['state'] = self.state2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

class Test_Coordinator_CountryWideFullCoordinator(Coordinator_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    country2CountryWideObj = 'coord_country2_countrywidecoordinator'
    country2AddPayload = {
        'country': 'country2',
        'state': 'country2_state1',
    }

    expectedCountry2ListItems = 4 # Includes the logged in user's country 2 coordinator
    expectedCountry2Strings = [
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
    ]

    expectedListItems = 4
    expectedStrings = [
        'user2@user.com',
        'user3@user.com',
        'user4@user.com',
        'user5@user.com',
    ]
    expectedMissingStrings = [
        'nzfullcoordinator@user.com',
        'nzviewcoordinator@user.com',
        'nzcountrywidecoordinator@user.com',
    ]

    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'This field is required.')

    def testPostAddWrongState(self):
        payload = self.validPayload.copy()
        payload['state'] = self.state2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

class Test_Coordinator_EventFullCoordinator(EventCoordinatorNoAccessMixin, Coordinator_Base, Base_Test_EventFullCoordinator, TestCase):
    pass

class Test_Coordinator_EventViewCoordinator(EventCoordinatorNoAccessMixin, Coordinator_Base, Base_Test_EventViewCoordinator, TestCase):
    pass

class Test_Coordinator_ViewCoordinator(Coordinator_Base, Base_Admin_Test, TestCase):
    listLoadsCode = GET_DENIED_ALL
    changeLoadsCode = GET_DENIED_ALL
    addLoadsCode = GET_DENIED_ALL
    deleteLoadsCode = GET_DENIED_ALL

    def setUp(self):
        super().setUp()
        self.client.login(request=HttpRequest(), username=self.email_user_state1_viewcoordinator, password=self.password)

# EventCoordinator

class EventCoordinator_Base:
    modelName = 'Event coordinator'
    modelURLName = 'coordination_eventcoordinator'
    state1Obj = 'eventcoordinator_state1'
    state2Obj = 'eventcoordinator_state2'
    country2Obj = 'eventcoordinator_country2'
    country2AddPayload = {
        'event': 'country2_state1_openCompetition',
    }
    validPayload = {
        'user': 0,
        'event': 0,
        'permissionLevel': 'full',
        'position': 'Position',
    }

    @classmethod
    def additionalSetup(cls):
        createEvents(cls)
        cls.eventcoordinator_state1 = EventCoordinator.objects.create(
            user=cls.user_state1_school1_mentor1,
            event=cls.state1_openCompetition,
            permissionLevel='full',
            position='Position',
        )
        cls.eventcoordinator_state2 = EventCoordinator.objects.create(
            user=cls.user_state2_school3_mentor4,
            event=cls.state2_openCompetition,
            permissionLevel='full',
            position='Position',
        )
        cls.eventcoordinator_country2 = EventCoordinator.objects.create(
            user=cls.user_country2_state1_school1_mentor1,
            event=cls.country2_state1_openCompetition,
            permissionLevel='full',
            position='Position',
        )

    @classmethod
    def updatePayload(cls):
        cls.validPayload['user'] = cls.user_state1_school1_mentor2.id
        cls.validPayload['event'] = cls.state1_openCompetition.id

class EventCoordinator_Coordinators_Base(EventCoordinator_Base):
    expectedListItems = 1
    expectedStrings = [
        'State 1 Open Competition',
    ]
    expectedMissingStrings = [
        'State 2 Open Competition',
        'NZ Open Competition',
    ]
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'NZ Open Competition',
    ]

class Test_EventCoordinator_NotStaff(EventCoordinator_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_EventCoordinator_SuperUser(EventCoordinator_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 3
    expectedStrings = [
        'State 1 Open Competition',
        'State 2 Open Competition',
    ]
    expectedMissingStrings = []
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'NZ Open Competition',
    ]

class Test_EventCoordinator_FullCoordinator(EventCoordinator_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
    def postEventCoordinator(self, user, existing=None, permissionLevel='full'):
        if existing:
            url = reverse(f'admin:{self.modelURLName}_change', args=(existing.pk,))
        else:
            url = reverse(f'admin:{self.modelURLName}_add')
        payload = dict(self.validPayload, user=user.pk, permissionLevel=permissionLevel)
        return self.client.post(url, data=payload)

    def assertEventCoordinatorSaved(self, response, user, existing=None, permissionLevel='full'):
        self.assertEqual(response.status_code, POST_SUCCESS)
        coordinator = EventCoordinator.objects.get(pk=existing.pk) if existing else EventCoordinator.objects.latest('pk')
        self.assertEqual(
            (coordinator.event, coordinator.user, coordinator.permissionLevel),
            (self.state1_openCompetition, user, permissionLevel),
        )

    def assertEventCoordinatorUserRejected(self, response):
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertEqual(response.context['adminform'].form.errors['user'], ['Select a valid choice. That choice is not one of the available choices.'])

    def testPostAddEventCoordinatorOwnStateUser(self):
        response = self.postEventCoordinator(self.user_state1_school1_mentor2)

        self.assertEventCoordinatorSaved(response, self.user_state1_school1_mentor2)

    def testPostAddEventCoordinatorOtherStateUser(self):
        response = self.postEventCoordinator(self.user_state2_school3_mentor4)

        self.assertEventCoordinatorUserRejected(response)
        self.assertFalse(EventCoordinator.objects.filter(event=self.state1_openCompetition, user=self.user_state2_school3_mentor4).exists())

    def testPostChangeEventCoordinatorOwnStateUser(self):
        existing = self.eventcoordinator_state1

        response = self.postEventCoordinator(self.user_state1_school1_mentor2, existing)

        self.assertEventCoordinatorSaved(response, self.user_state1_school1_mentor2, existing)

    def testPostChangeEventCoordinatorOtherStateUser(self):
        existing = self.eventcoordinator_state1

        response = self.postEventCoordinator(self.user_state2_school3_mentor4, existing)

        self.assertEventCoordinatorUserRejected(response)
        existing.refresh_from_db()
        self.assertEqual(existing.user, self.user_state1_school1_mentor1)

    def testPostChangeEventCoordinatorKeepsExistingOtherStateUser(self):
        existing = self.eventcoordinator_state1
        existing.user = self.user_state2_school3_mentor4
        existing.save()

        response = self.postEventCoordinator(self.user_state2_school3_mentor4, existing, permissionLevel='viewall')

        self.assertEventCoordinatorSaved(response, self.user_state2_school3_mentor4, existing, permissionLevel='viewall')

    def testPostAddUnviewableEvent(self):
        payload = dict(self.validPayload, event=self.state2_openCompetition.id)
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)

        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertIn('Select a valid choice. That choice is not one of the available choices.', response.context['adminform'].form.errors.get('event', []))

class Test_EventCoordinator_EventManager(Test_EventCoordinator_FullCoordinator):
    permissionLevel = 'eventmanager'

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.coord_state1_fullcoordinator.permissionLevel = cls.permissionLevel
        cls.coord_state1_fullcoordinator.save()

class Test_EventCoordinator_CountryWideFullCoordinator(EventCoordinator_Coordinators_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    expectedListItems = 2
    expectedStrings = [
        'State 1 Open Competition',
        'State 2 Open Competition',
    ]
    expectedMissingStrings = [
        'NZ Open Competition',
    ]

class Test_EventCoordinator_EventFullCoordinator(EventCoordinatorNoAccessMixin, EventCoordinator_Base, Base_Test_EventFullCoordinator, TestCase):
    pass

class Test_EventCoordinator_EventViewCoordinator(EventCoordinatorNoAccessMixin, EventCoordinator_Base, Base_Test_EventViewCoordinator, TestCase):
    pass

class Test_EventCoordinator_ViewCoordinator(EventCoordinator_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    pass
