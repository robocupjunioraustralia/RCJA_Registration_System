from common.baseTests import Base_Test_NotStaff, Base_Test_SuperUser, Base_Test_FullCoordinator, Base_Test_CountryWideFullCoordinator, Base_Test_ViewCoordinator, Base_Test_EventFullCoordinator, Base_Test_EventViewCoordinator, createStates, createUsers, createSchools, createCountry2, createEvents, ADDDELETE_PAGE_DENIED_VIEWONLY, POST_DENIED, POST_VALIDATION_FAILURE, GET_SUCCESS, POST_SUCCESS

from django.http import HttpRequest
from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch

import datetime

from events.models import Event, Division, Year, AvailableDivision, Venue
from eventfiles.models import MentorEventFileType, EventAvailableFileType
from coordination.models import Coordinator, EventCoordinator
from teams.models import Team

# Division

class Division_Base:
    modelName = 'Division'
    modelURLName = 'events_division'
    state1Obj = 'division1_state1'
    state2Obj = 'division2_state2'
    countryWideObj = 'division3'
    country2Obj = 'country2_division1_state1'
    expectedCountry2ListItems = 2
    expectedCountry2Strings = [
        'NZ State Division',
        'NZ Country-wide Division',
    ]
    validPayload = {
        'name': 'New Division',
        'state': 0,
    }

    @classmethod
    def additionalSetup(cls):
        createEvents(cls)

    @classmethod
    def updatePayload(cls):
        cls.validPayload['state'] = cls.state1.id
        cls.validPayload['country'] = cls.state1.country.id

class Test_Division_NotStaff(Division_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_Division_SuperUser(Division_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 6
    expectedStrings = [
        'Division 1',
        'Division 2',
        'Division 3',
        'Division 4',
        'NZ State Division',
        'NZ Country-wide Division',
    ]
    expectedMissingStrings = []

    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

class Division_Coordinators_Base(Division_Base):
    countryWideChangeLoadsCode = GET_SUCCESS
    expectedListItems = 3
    expectedStrings = [
        'Division 1',
        'Division 3',
        'Division 4',
    ]
    expectedMissingStrings = [
        'Division 2',
        'NZ State Division',
        'NZ Country-wide Division',
    ]

class Test_Division_FullCoordinator(Division_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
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

    def testStateCoordinatorWithCountryWidePermInOtherCountryCannotAddCountryWide(self):
        Coordinator.objects.create(user=self.loggedInUser, country=self.country2, state=None, permissionLevel='full', position="text")
        payload = self.validPayload.copy()
        payload['state'] = ''

        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'You do not have permission to save this object with the selected country or state.')
        self.assertFalse(Division.objects.filter(name=payload['name']).exists())

    def testPostAddWithoutCountryFailsClosed(self):
        Coordinator.objects.create(user=self.loggedInUser, country=self.country2, state=None, permissionLevel='full', position="text")
        payload = self.validPayload.copy()
        del payload['country']

        with patch.object(Division._meta.get_field('country'), 'blank', True):
            response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)

        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'You do not have permission to save this object with the selected country or state.')
        self.assertFalse(Division.objects.filter(name=payload['name']).exists())

class Test_Division_CountryWideFullCoordinator(Division_Coordinators_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    country2CountryWideObj = 'country2_division2'
    country2AddPayload = {
        'country': 'country2',
        'state': 'country2_state1',
    }

    expectedListItems = 4
    expectedStrings = [
        'Division 1',
        'Division 2',
        'Division 3',
        'Division 4',
    ]
    expectedMissingStrings = [
        'NZ State Division',
        'NZ Country-wide Division',
    ]

    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

    def testPostAddWrongState(self):
        payload = self.validPayload.copy()
        payload['state'] = self.state2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

    def testCountryWideChangeEditable(self):
        if self.countryWideObjID is not None:
            response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.countryWideObjID,)))
            self.assertContains(response, 'Save and continue editing')

class Test_Division_ViewCoordinator(Division_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    pass

# Divisions are view only for event coordinators, for the event's state and country-wide divisions
class Division_EventCoordinators_Base(Division_Coordinators_Base):
    expectedTwoEventListItems = 4
    expectedTwoEventStrings = [
        'Division 2',
    ]

class Test_Division_EventFullCoordinator(Division_EventCoordinators_Base, Base_Test_EventFullCoordinator, TestCase):
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED
    changePostCode = POST_DENIED

class Test_Division_EventViewCoordinator(Division_EventCoordinators_Base, Base_Test_EventViewCoordinator, TestCase):
    pass

# Year

class Test_YearAdmin(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        createSchools(cls)
        createCountry2(cls)
        createEvents(cls)

    def setUp(self):
        self.client.login(
            request=HttpRequest(),
            username=self.email_user_state1_super1,
            password=self.password,
        )

    def testYearCountryAndYearDisabledWhenEventsExist(self):
        url = reverse('admin:events_year_change', args=(self.year.id,))
        response = self.client.get(url)
        form = response.context['adminform'].form

        self.assertIn('country', form.fields)
        self.assertIn('year', form.fields)
        self.assertTrue(form.fields['country'].disabled)
        self.assertTrue(form.fields['year'].disabled)

    def testYearCountryAndYearRemainEnabledWithoutMatchingEvents(self):
        year = Year.objects.create(country=self.country2, year=2022)
        url = reverse('admin:events_year_change', args=(year.id,))
        response = self.client.get(url)
        form = response.context['adminform'].form

        self.assertFalse(form.fields['country'].disabled)
        self.assertFalse(form.fields['year'].disabled)

# Venue

class Venue_Base:
    modelName = 'Venue'
    modelURLName = 'events_venue'
    state1Obj = 'venue1_state1'
    state2Obj = 'venue3_state2'
    country2Obj = 'country2_venue1_state1'
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'NZ Venue',
    ]
    validPayload = {
        'name': 'New Venue',
        'state': 0,
    }

    @classmethod
    def additionalSetup(cls):
        createEvents(cls)

    @classmethod
    def updatePayload(cls):
        cls.validPayload['state'] = cls.state1.id

class Test_Venue_NotStaff(Venue_Base, Base_Test_NotStaff, TestCase):
    pass

class AdditionalVenueTestsMixin:

    # Test filtering message
    def test_changelist_has_no_filter_message(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertNotContains(response, "Filtered to: ")

class Test_Venue_SuperUser(AdditionalVenueTestsMixin, Venue_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 4
    expectedStrings = [
        'Venue 1',
        'Venue 2',
        'Venue 3',
        'NZ Venue',
    ]
    expectedMissingStrings = []

    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.') # Multiple errors because of checkRequiredFieldsNotNone validation
        self.assertContains(response, 'This field is required.')

class Venue_Coordinators_Base(Venue_Base):
    expectedListItems = 2
    expectedStrings = [
        'Venue 1',
        'Venue 2',
    ]
    expectedMissingStrings = [
        'Venue 3',
        'NZ Venue',
    ]

class Test_Venue_FullCoordinator(AdditionalVenueTestsMixin, Venue_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.') # Multiple errors because of checkRequiredFieldsNotNone validation
        self.assertContains(response, 'This field is required.')

    def testPostAddWrongState(self):
        payload = self.validPayload.copy()
        payload['state'] = self.state2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.') # Multiple errors because of checkRequiredFieldsNotNone validation
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

class Test_Venue_CountryWideFullCoordinator(AdditionalVenueTestsMixin, Venue_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    country2AddPayload = {
        'state': 'country2_state1',
    }

    expectedListItems = 3
    expectedStrings = [
        'Venue 1',
        'Venue 2',
        'Venue 3',
    ]
    expectedMissingStrings = [
        'NZ Venue',
    ]

class Test_Venue_ViewCoordinator(Venue_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    # Test filtering message
    def test_changelist_has_no_filter_message(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertNotContains(response, "Filtered to: ")

# Event

# Venues are view only for event coordinators, for the event's state
class Venue_EventCoordinators_Base(Venue_Coordinators_Base):
    expectedTwoEventListItems = 3
    expectedTwoEventStrings = [
        'Venue 3',
    ]

class Test_Venue_EventFullCoordinator(Venue_EventCoordinators_Base, Base_Test_EventFullCoordinator, TestCase):
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED
    changePostCode = POST_DENIED

class Test_Venue_EventViewCoordinator(Venue_EventCoordinators_Base, Base_Test_EventViewCoordinator, TestCase):
    pass

class Event_Base:
    modelName = 'Event'
    modelURLName = 'events_event'
    state1Obj = 'state1_openCompetition'
    state2Obj = 'state2_openCompetition'
    country2Obj = 'country2_state1_openCompetition'
    expectedCountry2ListItems = 2
    expectedCountry2Strings = [
        'NZ Open Competition',
        'NZ Open Workshop',
    ]
    validPayload = {
        'year': 0,
        'state': 0,
        'name': 'New Event',
        'eventType': 'competition',
        'competition_defaultEntryFee': 50,
        'status': 'published', # Needed for change tests
        'competition_billingType': 'team', # Needed for change tests
        'maxMembersPerTeam': 5, # Needed for change tests
        'startDate': (datetime.datetime.now() + datetime.timedelta(days=15)).date(),
        'endDate': (datetime.datetime.now() + datetime.timedelta(days=15)).date(),
        'registrationsOpenDate': (datetime.datetime.now() + datetime.timedelta(days=-10)).date(),
        'registrationsCloseDate': (datetime.datetime.now() + datetime.timedelta(days=1)).date(),
        'directEnquiriesTo': 0,
        'availabledivision_set-TOTAL_FORMS': 0,
        'availabledivision_set-INITIAL_FORMS': 0,
        'availabledivision_set-MIN_NUM_FORMS': 0,
        'availabledivision_set-MAX_NUM_FORMS': 1000,
        'eventavailablefiletype_set-TOTAL_FORMS': 0,
        'eventavailablefiletype_set-INITIAL_FORMS': 0,
        'eventavailablefiletype_set-MIN_NUM_FORMS': 0,
        'eventavailablefiletype_set-MAX_NUM_FORMS': 1000,
        'eventcoordinator_set-TOTAL_FORMS': 0,
        'eventcoordinator_set-INITIAL_FORMS': 0,
        'eventcoordinator_set-MIN_NUM_FORMS': 0,
        'eventcoordinator_set-MAX_NUM_FORMS': 1000,
    }

    @classmethod
    def additionalSetup(cls):
        createEvents(cls)

    @classmethod
    def updatePayload(cls):
        cls.validPayload['state'] = cls.state1.id
        cls.validPayload['directEnquiriesTo'] = cls.user_state1_super1.id
        cls.validPayload['year'] = cls.year.year

class Test_Event_NotStaff(Event_Base, Base_Test_NotStaff, TestCase):
    pass

class AdditionalEventTestsMixin:
    objectsToRefresh = ['state1_openCompetition']

    def getInlineFormset(self, response, model):
        for inlineAdminFormset in response.context['inline_admin_formsets']:
            if inlineAdminFormset.opts.model is model:
                return inlineAdminFormset.formset
        self.fail(f'Inline formset for {model.__name__} was not found')

    def testGetAvailableDivisionsFilteredToEventCountry(self):
        response = self.client.get(reverse(
            f'admin:{self.modelURLName}_change',
            args=(self.state1_openCompetition.id,),
        ))

        formset = self.getInlineFormset(response, AvailableDivision)
        divisionIds = set(formset.empty_form.fields['division'].queryset.values_list('pk', flat=True))
        self.assertIn(self.division1_state1.pk, divisionIds)
        self.assertNotIn(self.country2_division1_state1.pk, divisionIds)

    def testPostAvailableDivisionWrongCountryRejected(self):
        payload = self.validPayload.copy()
        payload['availabledivision_set-TOTAL_FORMS'] = 1
        payload['availabledivision_set-0-division'] = self.country2_division1_state1.pk
        payload['availabledivision_set-0-division_billingType'] = 'event'

        response = self.client.post(
            reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)),
            data=payload,
        )

        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

    def testGetEventAvailableFileTypesFilteredToEventCountry(self):
        localFileType = MentorEventFileType.objects.create(country=self.state1.country, name='Australian file type')
        otherFileType = MentorEventFileType.objects.create(country=self.country2, name='New Zealand file type')

        response = self.client.get(reverse(
            f'admin:{self.modelURLName}_change',
            args=(self.state1_openCompetition.id,),
        ))

        formset = self.getInlineFormset(response, EventAvailableFileType)
        fileTypeIds = set(formset.empty_form.fields['fileType'].queryset.values_list('pk', flat=True))
        self.assertIn(localFileType.pk, fileTypeIds)
        self.assertNotIn(otherFileType.pk, fileTypeIds)

    def testPostEventAvailableFileTypeWrongCountryRejected(self):
        otherFileType = MentorEventFileType.objects.create(country=self.country2, name='New Zealand file type')
        payload = self.validPayload.copy()
        payload['eventavailablefiletype_set-TOTAL_FORMS'] = 1
        payload['eventavailablefiletype_set-0-fileType'] = otherFileType.pk
        payload['eventavailablefiletype_set-0-uploadDeadline'] = datetime.datetime.now().date()

        response = self.client.post(
            reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)),
            data=payload,
        )

        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.') # Multiple errors because of checkRequiredFieldsNotNone validation
        self.assertContains(response, 'This field is required.')

    def testPostAddBlankYear(self):
        payload = self.validPayload.copy()
        payload['year'] = ''
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertEqual(response.context['adminform'].form.errors, {'year': ['This field is required.'], '__all__': ['Year must not be blank']})

    def testBlankStateDoesNotShowYearError(self):
        payload = self.validPayload.copy()
        payload['state'] = ''
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertNotIn('year', response.context['adminform'].form.errors)

    def testNoStatusFieldOnAdd(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))

        self.assertNotContains(response, '<label>Status:</label>')
        self.assertNotContains(response, '<select name="status" id="id_status">')

    def testDraftCorrectReadonlyFields(self):
        self.state1_openCompetition.status = 'draft'
        self.state1_openCompetition.save()

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)))
        self.checkReadonly(response, [
            ('eventType', 'Event type'),
        ])
        self.checkEditable(response, [
            ('status', 'Status'),
        ])

    def testPublishedWithTeamsCorrectReadonlyFields(self):
        Team.objects.create(event=self.state1_openCompetition, division=self.division3, mentorUser=self.user_state1_super1, name='Test Team')

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)))

        self.checkReadonly(response, [
            ('eventType', 'Event type'),
            ('status', 'Status'),
        ])

    # Test available division inline correct fields
    def test_competition_correct_availableDivisionInline_correct_fields(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)))
        self.assertContains(response, 'division_maxRegistrationsPerSchool')
        self.assertContains(response, 'division_maxRegistrationsForDivision')
        self.assertContains(response, 'division_billingType')
        self.assertContains(response, 'division_entryFee')

    def test_workshop_correct_availableDivisionInline_correct_fields(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openWorkshop.id,)))
        self.assertContains(response, 'division_maxRegistrationsPerSchool')
        self.assertContains(response, 'division_maxRegistrationsForDivision')
        self.assertNotContains(response, 'division_billingType')
        self.assertNotContains(response, 'division_entryFee')

    # Test correct fieldsets
    def test_competition_correct_fieldsets(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)))
        self.assertContains(response, 'Team settings')
        self.assertNotContains(response, 'Capacity limits')

    def test_workshop_correct_fieldsets(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openWorkshop.id,)))
        self.assertNotContains(response, 'Team settings')
        self.assertContains(response, 'Capacity limits')
    
    def test_add_correct_fieldsets(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))
        self.assertContains(response, "Please choose carefully, this can't be changed after the event is created")
        self.assertNotContains(response, 'Team settings')
        self.assertNotContains(response, 'workshopTeacherEntryFee')

    # Test correct inlines
    def test_competition_correct_inlines(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)))
        self.assertContains(response, 'Available Divisions')
        self.assertContains(response, 'Event Available File Types')
    
    def test_workshop_correct_inlines(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openWorkshop.id,)))
        self.assertContains(response, 'Available Divisions')
        self.assertNotContains(response, 'Event Available File Types')

    # Test messaging
    def test_save_message_no_venue(self):
        payload = self.validPayload.copy()
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)), data=payload, follow=True)
        self.assertContains(response, "You haven&#x27;t added a venue yet, we recommend adding a venue.")
    
    def test_save_no_message_yes_venue(self):
        payload = self.validPayload.copy()
        payload['venue'] = self.venue1_state1.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)), data=payload, follow=True)
        self.assertNotContains(response, "You haven&#x27;t added a venue yet, we recommend adding a venue.")

    def test_save_message_no_divisions(self):
        payload = self.validPayload.copy()
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)), data=payload, follow=True)
        self.assertContains(response, "You haven&#x27;t added any divisions yet, people won&#x27;t be able to register.")

    def test_save_no_message_yes_divisions(self):
        payload = self.validPayload.copy()
        payload['availabledivision_set-TOTAL_FORMS'] = 1
        payload['availabledivision_set-0-division'] = self.division3.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)), data=payload, follow=True)
        self.assertNotContains(response, "You haven&#x27;t added any divisions yet, people won&#x27;t be able to register.")

    def test_save_message_draft(self):
        payload = self.validPayload.copy()
        payload['status'] = 'draft'
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)), data=payload, follow=True)
        self.assertContains(response, "Event is not published, publish event to make visible.")

    def test_save_no_message_published(self):
        payload = self.validPayload.copy()
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)), data=payload, follow=True)
        self.assertNotContains(response, "Event is not published, publish event to make visible.")

    def test_save_message_missing_details(self):
        payload = self.validPayload.copy()
        payload['registrationsOpenDate'] = ""
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)), data=payload, follow=True)
        self.assertContains(response, "You haven&#x27;t filled in all details yet, people won&#x27;t be able to register.")

    def test_save_no_message_all_details(self):
        payload = self.validPayload.copy()
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,)), data=payload, follow=True)
        self.assertNotContains(response, "You haven&#x27;t filled in all details yet, people won&#x27;t be able to register.")

    # Test filtering message
    def test_changelist_has_filter_message(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertContains(response, "Filtered to: ")

class Test_Event_SuperUser(AdditionalEventTestsMixin, Event_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 10
    expectedStrings = [
        'State 1 Open Competition',
        'State 1 Open Workshop',
        'State 1 Closed Competition 1',
        'State 1 Closed Competition 2',
        'State 1 Past Competition',
        'State 2 Open Competition',
        'NZ Open Competition',
        'NZ Open Workshop',
    ]
    expectedMissingStrings = []

    # Year selection

    def yearChoices(self, response):
        return [value for value, label in response.context['adminform'].form.fields['year'].choices]

    def testYearChoicesDistinct(self):
        Year.objects.create(country=self.country2, year=2022)
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))
        self.assertEqual(self.yearChoices(response), ['', 2022, 2021])

    def testYearChoicesFilteredToSelectedCountry(self):
        Year.objects.create(country=self.country2, year=2022)
        self.loggedInUser.currentlySelectedAdminCountry = self.state1.country
        self.loggedInUser.save()
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))
        self.assertEqual(self.yearChoices(response), ['', 2021])

    def testYearSetFromStateCountry(self):
        for state, expectedYear in [(self.state1, self.year), (self.country2_state1, self.country2_year)]:
            with self.subTest(state=state):
                payload = self.validPayload.copy()
                payload['state'] = state.id
                response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
                self.assertEqual(response.status_code, POST_SUCCESS)
                self.assertEqual(Event.objects.get(name='New Event', state=state).year, expectedYear.year)

    def testYearNotAvailableForStateCountry(self):
        Year.objects.create(country=self.country2, year=2022)
        payload = self.validPayload.copy()
        payload['year'] = 2022
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertEqual(response.context['adminform'].form.errors, {'__all__': [f'2022 is not an available year for {self.state1.country}']})

    def testChangeYear(self):
        url = reverse(f'admin:{self.modelURLName}_change', args=(self.state1_openCompetition.id,))
        newYear = Year.objects.create(country=self.state1.country, year=2022)
        self.assertContains(self.client.get(url), '<option value="2021" selected>2021</option>', html=True)

        payload = self.validPayload.copy()
        payload['year'] = 2022
        response = self.client.post(url, data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)
        self.state1_openCompetition.refresh_from_db()
        self.assertEqual(self.state1_openCompetition.year, newYear.year)

    # Inlines

    expectedAddInlines = []
    expectedMissingAddInlines = [
        'Available Divisions',
        'Event Available File Types',
    ]
    expectedChangeInlines = [
        'Available Divisions',
        'Event Available File Types',
        'Event coordinators',
    ]
    expectedMissingChangeInlines = []

    # Readonly fields

    expectedAddEditableFields = [
        ('eventType', 'Event type'),
    ]
    expectedAddReadonlyFields = [
    ]
    expectedChangeEditableFields = [
        ('status', 'Status'), # No teams or invoices created in setup data
        ('state', 'State'),
        ('year', 'Year'),
        ('countryWide', 'Country-wide event'),
    ]
    expectedChangeReadonlyFields = [
        ('eventType', 'Event type'),
        ('cmsLink', 'View CMS'),
    ]

class Event_Coordinators_Base(Event_Base):
    expectedListItems = 6
    expectedStrings = [
        'State 1 Open Competition',
        'State 1 Open Workshop',
        'State 1 Closed Competition 1',
        'State 1 Closed Competition 2',
        'State 1 Past Competition',
    ]
    expectedMissingStrings = [
        'State 2 Open Competition',
        'NZ Open Competition',
        'NZ Open Workshop',
    ]

class Test_Event_FullCoordinator(AdditionalEventTestsMixin, Event_Coordinators_Base, Base_Test_FullCoordinator, TestCase):

    # Inlines

    expectedAddInlines = []
    expectedMissingAddInlines = [
        'Available Divisions',
        'Event Available File Types',
    ]
    expectedChangeInlines = [
        'Available Divisions',
        'Event Available File Types',
        'Event coordinators',
    ]
    expectedMissingChangeInlines = []

    # Readonly fields

    expectedAddEditableFields = [
        ('eventType', 'Event type'),
    ]
    expectedAddReadonlyFields = [
    ]
    expectedChangeEditableFields = [
        ('status', 'Status'), # No teams or invoices created in setup data
        ('state', 'State'),
        ('year', 'Year'),
        ('countryWide', 'Country-wide event'),
    ]
    expectedChangeReadonlyFields = [
        ('eventType', 'Event type'),
        ('cmsLink', 'View CMS'),
    ]

    # Event coordinator inline user field, limited to users the coordinator can view

    def appointEventCoordinator(self, user):
        return EventCoordinator.objects.create(user=user, event=self.state1_openCompetition, permissionLevel='full', position='Position')

    def postEventCoordinator(self, user, existing=None, permissionLevel='full'):
        payload = self.validPayload.copy()
        payload.update({
            'eventcoordinator_set-TOTAL_FORMS': 1,
            'eventcoordinator_set-INITIAL_FORMS': 1 if existing else 0,
            'eventcoordinator_set-0-id': existing.pk if existing else '',
            'eventcoordinator_set-0-event': self.state1ObjID,
            'eventcoordinator_set-0-user': user.pk,
            'eventcoordinator_set-0-permissionLevel': permissionLevel,
            'eventcoordinator_set-0-position': 'Position',
        })
        return self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)

    def assertEventCoordinatorSaved(self, response, user, permissionLevel='full'):
        self.assertEqual(response.status_code, POST_SUCCESS)
        coordinator = EventCoordinator.objects.get(event=self.state1_openCompetition)
        self.assertEqual((coordinator.user, coordinator.permissionLevel), (user, permissionLevel))

    def assertEventCoordinatorUserRejected(self, response):
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        formset = self.getInlineFormset(response, EventCoordinator)
        self.assertEqual(formset.errors[0]['user'], ['Select a valid choice. That choice is not one of the available choices.'])

    def testPostAddEventCoordinatorOwnStateUser(self):
        response = self.postEventCoordinator(self.user_state1_school1_mentor1)

        self.assertEventCoordinatorSaved(response, self.user_state1_school1_mentor1)

    def testPostAddEventCoordinatorOtherStateUser(self):
        response = self.postEventCoordinator(self.user_state2_school3_mentor4)

        self.assertEventCoordinatorUserRejected(response)
        self.assertFalse(EventCoordinator.objects.exists())

    def testPostChangeEventCoordinatorOwnStateUser(self):
        existing = self.appointEventCoordinator(self.user_state1_school1_mentor1)

        response = self.postEventCoordinator(self.user_state1_school1_mentor2, existing)

        self.assertEventCoordinatorSaved(response, self.user_state1_school1_mentor2)

    def testPostChangeEventCoordinatorOtherStateUser(self):
        existing = self.appointEventCoordinator(self.user_state1_school1_mentor1)

        response = self.postEventCoordinator(self.user_state2_school3_mentor4, existing)

        self.assertEventCoordinatorUserRejected(response)
        existing.refresh_from_db()
        self.assertEqual(existing.user, self.user_state1_school1_mentor1)

    def testPostChangeEventCoordinatorKeepsExistingOtherStateUser(self):
        existing = self.appointEventCoordinator(self.user_state2_school3_mentor4)

        response = self.postEventCoordinator(self.user_state2_school3_mentor4, existing, permissionLevel='viewall')

        self.assertEventCoordinatorSaved(response, self.user_state2_school3_mentor4, 'viewall')

    # Additional tests

    def testPostAddWrongState(self):
        payload = self.validPayload.copy()
        payload['state'] = self.state2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the errors below.') # Multiple errors because of checkRequiredFieldsNotNone validation
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

class Test_Event_CountryWideFullCoordinator(AdditionalEventTestsMixin, Event_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    country2AddPayload = {
        'state': 'country2_state1',
    }

    expectedListItems = 8
    expectedStrings = [
        'State 1 Open Competition',
        'State 1 Open Workshop',
        'State 1 Closed Competition 1',
        'State 1 Closed Competition 2',
        'State 1 Past Competition',
        'State 2 Open Competition',
    ]
    expectedMissingStrings = [
        'NZ Open Competition',
        'NZ Open Workshop',
    ]

class Test_Event_ViewCoordinator(Event_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    expectedChangeMissingFields = [
        ('cmsLink', 'View CMS'),
    ]

    # Additional tests

    def test_cmsLink_present_if_cmsEventId(self):
        getattr(self, self.state1Obj).cmsEventId = 'TEST'
        getattr(self, self.state1Obj).save()
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.checkReadonly(response, [('cmsLink', 'View CMS'),])

    # Test filtering message
    def test_changelist_has_filter_message(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertContains(response, "Filtered to: ")

class Event_EventCoordinators_Base(Event_Base):
    expectedListItems = 1
    expectedStrings = [
        'State 1 Open Competition',
    ]
    expectedMissingStrings = [
        'State 1 Open Workshop',
        'State 1 Closed Competition 1',
        'State 2 Open Competition',
        'NZ Open Competition',
        'NZ Open Workshop',
    ]
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'NZ Open Competition',
    ]
    expectedTwoEventListItems = 2
    expectedTwoEventStrings = [
        'State 2 Open Competition',
    ]
    # Event coordinators can't add or delete events
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED

class Test_Event_EventFullCoordinator(Event_EventCoordinators_Base, Base_Test_EventFullCoordinator, TestCase):
    objectsToRefresh = ['state1_openCompetition']
    expectedChangeInlines = [
        'Available Divisions',
        'Event Available File Types',
    ]
    expectedMissingChangeInlines = [
        'Event coordinators',
    ]
    expectedChangeEditableFields = [
        ('name', 'Name'),
        ('status', 'Status'),
    ]
    expectedChangeReadonlyFields = [
        ('state', 'State'),
        ('year', 'Year'),
        ('countryWide', 'Country-wide event'),
    ]

    def testPostChangeCannotMoveEvent(self):
        payload = self.validPayload.copy()
        payload['state'] = self.state2.id
        payload['year'] = 2022
        payload['countryWide'] = 'on'
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

        self.state1_openCompetition.refresh_from_db()
        self.assertEqual(self.state1_openCompetition.name, payload['name'])
        self.assertEqual(self.state1_openCompetition.state, self.state1)
        self.assertEqual(self.state1_openCompetition.year, self.year.year)
        self.assertFalse(self.state1_openCompetition.countryWide)

class Test_Event_EventViewCoordinator(Event_EventCoordinators_Base, Base_Test_EventViewCoordinator, TestCase):
    expectedMissingChangeInlines = [
        'Event coordinators',
    ]
