from common.baseTests import Base_Test_NotStaff, Base_Test_SuperUser, Base_Test_FullCoordinator, Base_Test_CountryWideFullCoordinator, Base_Test_ViewCoordinator, Base_Test_EventFullCoordinator, Base_Test_EventViewCoordinator, EventCoordinatorNoAccessMixin, ADDDELETE_PAGE_DENIED_VIEWONLY, POST_DENIED, createEvents, createTeams, POST_SUCCESS, POST_VALIDATION_FAILURE

from django.test import TestCase
from django.urls import reverse

import datetime

from events.models import Event
from schools.models import Campus
from teams.models import Team

# School

class School_Base:
    modelName = 'School'
    modelURLName = 'schools_school'
    state1Obj = 'school1_state1'
    state2Obj = 'school3_state2'
    country2Obj = 'country2_school1_state1'
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'NZ School',
    ]
    visitorField = 'school'
    validPayload = {
        'name': 'School 5',
        'state': 0,
        'region': 0,
        'campus_set-TOTAL_FORMS': 0,
        'campus_set-INITIAL_FORMS': 0,
        'campus_set-MIN_NUM_FORMS': 0,
        'campus_set-MAX_NUM_FORMS': 1000,
        'schooladministrator_set-TOTAL_FORMS': 0,
        'schooladministrator_set-INITIAL_FORMS': 0,
        'schooladministrator_set-MIN_NUM_FORMS': 0,
        'schooladministrator_set-MAX_NUM_FORMS': 1000,
    }

    @classmethod
    def additionalSetup(cls):
        createEvents(cls)

    @classmethod
    def updatePayload(cls):
        cls.validPayload['state'] = cls.state1.id
        cls.validPayload['region'] = cls.region1.id
        cls.validPayload['country'] = cls.state1.country_id

class Test_School_NotStaff(School_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_School_SuperUser(School_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 5
    expectedStrings = [
        'School 1',
        'School 2',
        'School 3',
        'School 4',
        'NZ School',
    ]
    expectedMissingStrings = []

    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'This field is required.')

    def test_has_mergeSchools_action(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertContains(response, 'Merge schools')

    def test_megerSchools_action_one_school(self):
        response = self.client.post(reverse(f'admin:{self.modelURLName}_changelist'), data={'action': 'mergeSchools', '_selected_action': [self.school1_state1.id]})
        self.assertRedirects(response, reverse(f'schools:adminMergeSchools', args=[self.school1_state1.id, self.school1_state1.id]))

    def test_megerSchools_action_two_schools(self):
        response = self.client.post(reverse(f'admin:{self.modelURLName}_changelist'), data={'action': 'mergeSchools', '_selected_action': [self.school1_state1.id, self.school2_state1.id]})
        self.assertRedirects(response, reverse(f'schools:adminMergeSchools', args=[self.school1_state1.id, self.school2_state1.id]))

    def test_megerSchools_action_three_schools(self):
        response = self.client.post(reverse(f'admin:{self.modelURLName}_changelist'), data={'action': 'mergeSchools', '_selected_action': [self.school1_state1.id, self.school2_state1.id, self.school3_state2.id]}, follow=True)
        self.assertContains(response, 'Select no more than two schools to merge')

class School_Coordinators_Base(School_Base):
    expectedListItems = 2
    expectedStrings = [
        'School 1',
        'School 2',
    ]
    expectedMissingStrings = [
        'School 3',
        'School 4',
        'NZ School',
    ]

class Test_School_FullCoordinator(School_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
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

    def test_has_no_mergeSchools_action(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertNotContains(response, 'Merge schools')

    def testChangePostSets_forceSchoolDetailsUpdate_blankPostcode(self):
        self.campus1_school1.delete()
        self.campus2_school1.delete()
        self.school1_state1.forceSchoolDetailsUpdate = False
        self.school1_state1.save()

        payload = self.validPayload.copy()
        payload['postcode'] = ''
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.school1_state1.id,)), data=payload)

        self.assertEqual(response.status_code, POST_SUCCESS)
        self.school1_state1.refresh_from_db()
        self.assertTrue(self.school1_state1.forceSchoolDetailsUpdate)

    def testChangePostSets_forceSchoolDetailsUpdate_blankEditedCampusPostcode(self):
        self.campus1_school1.postcode = '3000'
        self.campus1_school1.save()
        self.campus2_school1.delete()
        self.school1_state1.forceSchoolDetailsUpdate = False
        self.school1_state1.save()

        payload = self.validPayload.copy()
        payload['postcode'] = '3000'
        payload.update({
            'campus_set-TOTAL_FORMS': 1,
            'campus_set-INITIAL_FORMS': 1,
            'campus_set-0-id': self.campus1_school1.id,
            'campus_set-0-name': self.campus1_school1.name,
            'campus_set-0-postcode': '',
        })
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.school1_state1.id,)), data=payload)

        self.assertEqual(response.status_code, POST_SUCCESS)
        self.school1_state1.refresh_from_db()
        self.assertTrue(self.school1_state1.forceSchoolDetailsUpdate)

    def testChangePostSets_forceSchoolDetailsUpdate_blankExistingCampusPostcode(self):
        self.school1_state1.forceSchoolDetailsUpdate = False
        self.school1_state1.save()

        payload = self.validPayload.copy()
        payload['postcode'] = '3000'
        payload.update({
            'campus_set-TOTAL_FORMS': 1,
            'campus_set-INITIAL_FORMS': 1,
            'campus_set-0-id': self.campus1_school1.id,
            'campus_set-0-name': self.campus1_school1.name,
            'campus_set-0-postcode': '3000',
        })
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.school1_state1.id,)), data=payload)

        self.assertEqual(response.status_code, POST_SUCCESS)
        self.school1_state1.refresh_from_db()
        self.assertTrue(self.school1_state1.forceSchoolDetailsUpdate)

class Test_School_CountryWideFullCoordinator(School_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    country2AddPayload = {
        'country': 'country2',
        'state': 'country2_state1',
    }

    expectedListItems = 4
    expectedStrings = [
        'School 1',
        'School 2',
        'School 3',
        'School 4',
    ]
    expectedMissingStrings = [
        'NZ School',
    ]

class Test_School_ViewCoordinator(School_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    pass

class School_EventCoordinators_Base(School_Base):
    # Only schools entered in the coordinated event can be viewed
    expectedListItems = 1
    expectedStrings = [
        'School 1',
    ]
    expectedMissingStrings = [
        'School 2',
        'School 3',
        'School 4',
        'NZ School',
    ]
    expectedTwoEventListItems = 2
    expectedTwoEventStrings = [
        'School 3',
    ]

    @classmethod
    def additionalSetup(cls):
        super().additionalSetup()
        createTeams(cls)
        Team.objects.create(event=cls.state2_openCompetition, division=cls.division3, mentorUser=cls.user_state2_school3_mentor4, school=cls.school3_state2, name='Team 4')
        # Access to registered schools only lasts for recent events
        Event.objects.update(year=datetime.date.today().year)

class Test_School_EventFullCoordinator(School_EventCoordinators_Base, Base_Test_EventFullCoordinator, TestCase):
    # Schools are view only, even for full event coordinators
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED
    changePostCode = POST_DENIED

class Test_School_EventViewCoordinator(School_EventCoordinators_Base, Base_Test_EventViewCoordinator, TestCase):
    pass

# School Administrator

class SchoolAdministrator_Base:
    modelName = 'School administrator'
    modelURLName = 'schools_schooladministrator'
    state1Obj = 'schooladmin_mentor1'
    state2Obj = 'schooladmin_mentor4'
    country2Obj = 'country2_schooladmin_mentor1'
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'NZ School',
    ]
    validPayload = {
        'user': 0,
        'school': 0,
    }

    @classmethod
    def updatePayload(cls):
        cls.validPayload['user'] = cls.user_state2_school3_mentor4.id # Can edit users from any state, is only the school field that is filtered
        cls.validPayload['school'] = cls.school1_state1.id

class Test_SchoolAdministrator_NotStaff(SchoolAdministrator_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_SchoolAdministrator_SuperUser(SchoolAdministrator_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 5
    expectedStrings = [
        'School 1',
        'School 2',
        'School 3',
        'NZ School',
    ]
    expectedMissingStrings = []

    def testPostAddBlankSchool(self):
        payload = self.validPayload.copy()
        del payload['school']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.') # Multiple errors because of checkRequiredFieldsNotNone validation
        self.assertContains(response, 'This field is required.')

class SchoolAdministrator_Coordinators_Base(SchoolAdministrator_Base):
    expectedListItems = 3
    expectedStrings = [
        'School 1',
        'School 2',
    ]
    expectedMissingStrings = [
        'School 3',
        'NZ School',
    ]

class Test_SchoolAdministrator_FullCoordinator(SchoolAdministrator_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
    def testPostAddBlankSchool(self):
        payload = self.validPayload.copy()
        del payload['school']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.') # Multiple errors because of checkRequiredFieldsNotNone validation
        self.assertContains(response, 'This field is required.')

    def testPostAddSchoolWrongState(self):
        payload = self.validPayload.copy()
        payload['school'] = self.school4_state2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.') # Multiple errors because of checkRequiredFieldsNotNone validation
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

class Test_SchoolAdministrator_CountryWideFullCoordinator(SchoolAdministrator_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    country2AddPayload = {
        'school': 'country2_school1_state1',
    }

    expectedListItems = 4
    expectedStrings = [
        'School 1',
        'School 2',
        'School 3',
    ]
    expectedMissingStrings = [
        'NZ School',
    ]

class Test_SchoolAdministrator_ViewCoordinator(SchoolAdministrator_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    pass

class Test_SchoolAdministrator_EventFullCoordinator(EventCoordinatorNoAccessMixin, SchoolAdministrator_Base, Base_Test_EventFullCoordinator, TestCase):
    pass

class Test_SchoolAdministrator_EventViewCoordinator(EventCoordinatorNoAccessMixin, SchoolAdministrator_Base, Base_Test_EventViewCoordinator, TestCase):
    pass
