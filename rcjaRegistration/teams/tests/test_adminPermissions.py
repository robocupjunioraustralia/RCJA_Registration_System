from regions.models import Country
from common.baseTests import Base_Test_NotStaff, Base_Test_SuperUser, Base_Test_FullCoordinator, Base_Test_CountryWideFullCoordinator, Base_Test_ViewCoordinator, Base_Test_EventFullCoordinator, Base_Test_EventViewCoordinator, EventCoordinatorRegistrationTestsMixin, SavedRegistrationValuesTestsMixin, createEvents, createTeams, createInvoices, POST_VALIDATION_FAILURE, POST_SUCCESS

from django.test import TestCase
from django.urls import reverse

import datetime

from events.models import Event
from teams.models import Team
from schools.models import SchoolAdministrator

# Team

class Team_Base:
    modelName = 'Team'
    modelURLName = 'teams_team'
    state1Obj = 'state1_event1_team1'
    state2Obj = 'state2_event1_team3'
    country2Obj = 'country2_state1_event1_team1'
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'NZ Team',
    ]
    validPayload = {
        'event': 0,
        'division': 0,
        'mentorUser': 0,
        'school': 0,
        'name': 'New Team',
        'hardwarePlatform': 0,
        'softwarePlatform': 0,
        'student_set-TOTAL_FORMS': 0,
        'student_set-INITIAL_FORMS': 0,
        'student_set-MIN_NUM_FORMS': 0,
        'student_set-MAX_NUM_FORMS': 1000,
    }

    @classmethod
    def additionalSetup(cls):
        createEvents(cls)
        createInvoices(cls)
        createTeams(cls)

    @classmethod
    def updatePayload(cls):
        cls.validPayload['event'] = cls.state1_openCompetition.id
        cls.validPayload['division'] = cls.division3.id
        cls.validPayload['mentorUser'] = cls.user_state1_school1_mentor1.id
        cls.validPayload['school'] = cls.school1_state1.id
        cls.validPayload['hardwarePlatform'] = cls.hardwarePlatform.id
        cls.validPayload['softwarePlatform'] = cls.softwarePlatform.id

class Test_Team_NotStaff(Team_Base, Base_Test_NotStaff, TestCase):
    pass

class AdditionalTeamPostTestsMixin:

    def testPostAddBlankEvent(self):
        payload = self.validPayload.copy()
        del payload['event']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.')
        self.assertContains(response, 'This field is required.')

    # Campus field

    def testAddCampusField(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))

        self.assertNotContains(response, 'Campus:')
        self.assertContains(response, 'You can select campus after you have clicked save.')

    def testChangeCampusField(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_event1_team1.id,)))

        self.assertContains(response, 'Campus:')
        self.assertNotContains(response, 'You can select campus after you have clicked save.')

    # Test admin validation

    def testPostWorkshopEvent(self):
        payload = self.validPayload.copy()
        payload['event'] = self.state1_openWorkshop.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.')
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

    def testMultipleSchoolsSchoolBlank(self):
        SchoolAdministrator.objects.create(user=self.user_state1_school1_mentor1, school=self.school2_state1)

        payload = self.validPayload.copy()
        del payload['school']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)

        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, f"School must not be blank because {self.user_state1_school1_mentor1.fullname_or_email()} is an administrator of multiple schools. Please select a school.")

    def testMultipleSchoolsSchoolNotBlank(self):
        SchoolAdministrator.objects.create(user=self.user_state1_school1_mentor1, school=self.school2_state1)

        payload = self.validPayload.copy()
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)

        self.assertEqual(response.status_code, POST_SUCCESS)

    def testNotAdminOfSchool(self):
        payload = self.validPayload.copy()
        payload['mentorUser'] = self.user_state1_school2_mentor3.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)

        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, f"is not an administrator of")

    def testRemoveSchoolDenied(self):
        payload = self.validPayload.copy()
        del payload['school']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_event1_team1.id,)), data=payload)

        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, f"remove {self.school1_state1} from this team while {self.user_state1_school1_mentor1.fullname_or_email()} is still an admin of this school.")

    # Test auto school set
    def testSchoolAutoSet(self):
        payload = self.validPayload.copy()
        del payload['school']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload, follow=True)

        self.assertContains(response, 'was added successfully. You may edit it again below.')
        self.assertContains(response, f'({self.school1_state1}) automatically added to New Team')

    # Test invoice override
    def testPostInvoiceOverride_success(self):
        payload = self.validPayload.copy()
        payload['invoiceOverride'] = self.state1_event1_invoice1.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)

        self.assertEqual(response.status_code, POST_SUCCESS)

    def testPostInvoiceOverride_wrong_event(self):
        payload = self.validPayload.copy()
        payload['invoiceOverride'] = self.state2_event1_invoice2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)

        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

    # Test autocomplete filtering
    def test_event_autocomplete_contains_no_workshops(self):
        response = self.client.get(reverse('admin:autocomplete')+f"?app_label=teams&model_name=team&field_name=event", HTTP_REFERER=reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        self.assertNotContains(response, self.state1_openWorkshop.name)

class Test_Team_SuperUser(AdditionalTeamPostTestsMixin, Team_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 4
    expectedStrings = [
        'Team 1',
        'Team 2',
        'Team 3',
        'NZ Team',
    ]
    expectedMissingStrings = []

    def test_event_autocomplete_contains_correct_competitions(self):
        response = self.client.get(reverse('admin:autocomplete')+f"?app_label=teams&model_name=team&field_name=event", HTTP_REFERER=reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        self.assertContains(response, self.state1_openCompetition.name)
        self.assertContains(response, self.state2_openCompetition.name)

class Team_Coordinators_Base(Team_Base):
    expectedListItems = 2
    expectedStrings = [
        'Team 1',
        'Team 2',
    ]
    expectedMissingStrings = [
        'Team 3',
        'NZ Team',
    ]

class Test_Team_FullCoordinator(SavedRegistrationValuesTestsMixin, AdditionalTeamPostTestsMixin, Team_Coordinators_Base, Base_Test_FullCoordinator, TestCase):

    # Additional tests

    def testPostAddWrongEvent(self):
        payload = self.validPayload.copy()
        payload['event'] = self.state2_openCompetition.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.')
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

    def test_event_autocomplete_contains_correct_competitions(self):
        from coordination.models import Coordinator
        self.coord_state2_viewcoordinator = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user_state1_fullcoordinator, state=self.state2, permissionLevel='viewall', position='Text')
        response = self.client.get(reverse('admin:autocomplete')+f"?app_label=teams&model_name=team&field_name=event", HTTP_REFERER=reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        self.assertContains(response, self.state1_openCompetition.name)
        self.assertNotContains(response, self.state2_openCompetition.name)

class Test_Team_CountryWideFullCoordinator(AdditionalTeamPostTestsMixin, Team_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    country2AddPayload = {
        'event': 'country2_state1_openCompetition',
    }

    expectedListItems = 3
    expectedStrings = [
        'Team 1',
        'Team 2',
        'Team 3',
    ]
    expectedMissingStrings = [
        'NZ Team',
    ]

class Test_Team_ViewCoordinator(Team_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    def test_event_autocomplete_contains_correct_competitions(self):
        response = self.client.get(reverse('admin:autocomplete')+f"?app_label=teams&model_name=team&field_name=event", HTTP_REFERER=reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        self.assertNotContains(response, self.state1_openCompetition.name)
        self.assertNotContains(response, self.state2_openCompetition.name)

class Team_EventCoordinators_Base(Team_Coordinators_Base):
    expectedTwoEventListItems = 3
    expectedTwoEventStrings = [
        'Team 3',
    ]

    @classmethod
    def additionalSetup(cls):
        super().additionalSetup()
        # Mentors and schools can only be selected if entered in a recent event
        Event.objects.update(year=datetime.date.today().year)

class Test_Team_EventFullCoordinator(SavedRegistrationValuesTestsMixin, EventCoordinatorRegistrationTestsMixin, AdditionalTeamPostTestsMixin, Team_EventCoordinators_Base, Base_Test_EventFullCoordinator, TestCase):

    def createRegistration(self, mentorUser, school):
        Team.objects.create(event=self.state1_openCompetition, division=self.division3, mentorUser=mentorUser, school=school, name='Other Mentor Team')

    def testNotAdminOfSchool(self):
        # Mentor has to be entered in the event to be selectable
        self.createRegistration(self.user_state1_school2_mentor3, self.school2_state1)
        super().testNotAdminOfSchool()

    def testPostAddOtherEvent(self):
        for event in [self.state1_closedCompetition1, self.state2_openCompetition]:
            with self.subTest(event=event.name):
                payload = self.validPayload.copy()
                payload['event'] = event.id
                response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
                self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
                self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

class Test_Team_EventViewCoordinator(Team_EventCoordinators_Base, Base_Test_EventViewCoordinator, TestCase):
    pass
