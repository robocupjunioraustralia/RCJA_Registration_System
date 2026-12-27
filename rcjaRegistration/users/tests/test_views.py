import unittest

from regions.models import Country
from common.baseTests import createStates, createUsers, createCountry2
from django.test import TestCase
from django.core.exceptions import ValidationError
from unittest.mock import patch, Mock
from django.urls import reverse
from django.test import Client
from django.http import HttpRequest

from users.models import User
from coordination.models import Coordinator
from events.models import Year

class Test_LoginRequired(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        cls.year = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2021, displayEventsOnWebsite=True)

    def testsetCurrentAdminYear(self):
        response = self.client.post(reverse('users:setCurrentAdminYear', kwargs= {'year':self.year.year}))
        self.assertEqual(response.url, f"/accounts/login/?next=/user/setCurrentAdminYear/{self.year.year}")
        self.assertEqual(response.status_code, 302)

    def testsetCurrentAdminState(self):
        response = self.client.post(reverse('users:setCurrentAdminState', kwargs= {'stateID':self.state1.id}))
        self.assertEqual(response.url, f"/accounts/login/?next=/user/setCurrentAdminState/{self.state1.id}")
        self.assertEqual(response.status_code, 302)

    def testsetCurrentAdminCountry(self):
        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':self.state1.country.id}))
        self.assertEqual(response.url, f"/accounts/login/?next=/user/setCurrentAdminCountry/{self.state1.country.id}")
        self.assertEqual(response.status_code, 302)

    def testadminChangelog(self):
        response = self.client.get(reverse('users:adminChangelog'))
        self.assertEqual(response.url, f"/accounts/login/?next=/user/adminChangelog/")
        self.assertEqual(response.status_code, 302)

class Test_StaffRequired(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        cls.year = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2021, displayEventsOnWebsite=True)

    def setUp(self):
        self.login = self.client.login(request=HttpRequest(), username=self.email_user_notstaff, password=self.password)

    def testsetCurrentAdminYear(self):
        self.assertEqual(self.user_notstaff.currentlySelectedAdminYear, None)

        response = self.client.post(reverse('users:setCurrentAdminYear', kwargs= {'year':self.year.year}))
        self.assertEqual(response.status_code, 403)

        # Check no update to value
        self.user_notstaff.refresh_from_db()
        self.assertEqual(self.user_notstaff.currentlySelectedAdminYear, None)

    def testsetCurrentAdminState(self):
        self.assertEqual(self.user_notstaff.currentlySelectedAdminState, None)

        response = self.client.post(reverse('users:setCurrentAdminState', kwargs= {'stateID':self.state1.id}))
        self.assertEqual(response.status_code, 403)

        # Check no update to value
        self.user_notstaff.refresh_from_db()
        self.assertEqual(self.user_notstaff.currentlySelectedAdminState, None)

    def testsetCurrentAdminCountry(self):
        self.assertEqual(self.user_notstaff.currentlySelectedAdminCountry, None)

        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':self.state1.country.id}))
        self.assertEqual(response.status_code, 403)

        # Check no update to value
        self.user_notstaff.refresh_from_db()
        self.assertEqual(self.user_notstaff.currentlySelectedAdminCountry, None)

    def testadminChangelog(self):
        response = self.client.get(reverse('users:adminChangelog'))
        self.assertEqual(response.status_code, 403)

class Test_pageLoads(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)

    def setUp(self):
        self.login = self.client.login(request=HttpRequest(), username=self.email_user_state1_fullcoordinator, password=self.password)

    def testadminChangelog(self):
        response = self.client.get(reverse('users:adminChangelog'))
        self.assertEqual(response.status_code, 200)

class Test_response_setCurrentAdminYear(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        cls.year = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2021, displayEventsOnWebsite=True)

    def setUp(self):
        self.login = self.client.login(request=HttpRequest(), username=self.email_user_state1_fullcoordinator, password=self.password)

    def testAdminHeaderListsEachCalendarYearOnce(self):
        year2 = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2022, displayEventsOnWebsite=True)
        other_country = Country.objects.create(name='New Zealand', alphaCode='NZL')
        Year.objects.create(country=other_country, year=self.year.year)

        response = self.client.get(reverse('admin:index'))
        url = reverse('users:setCurrentAdminYear', kwargs={'year': self.year.year})
        self.assertContains(response, f'<option value="{url}">{self.year.year}</option>', count=1, html=True)

    def testSuccess(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, None)

        response = self.client.post(reverse('users:setCurrentAdminYear', kwargs= {'year':self.year.year}))
        self.assertEqual(response.status_code, 302)

        # Check updated
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, self.year.year)

    def testRedirectNoReferer(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, None)

        response = self.client.post(reverse('users:setCurrentAdminYear', kwargs= {'year':self.year.year}))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/")

    def testRedirectReferer(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, None)

        response = self.client.post(reverse('users:setCurrentAdminYear', kwargs= {'year':self.year.year}), HTTP_REFERER='http://localhost/accounts/profile')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/accounts/profile")

    def testNotExist404(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, None)

        response = self.client.post(reverse('users:setCurrentAdminYear', kwargs= {'year':500}))
        self.assertEqual(response.status_code, 404)

        # Check no update to value
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, None)

    def testNoneSuccess(self):
        self.user_state1_fullcoordinator.currentlySelectedAdminYear = self.year.year
        self.user_state1_fullcoordinator.save()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, self.year.year)

        response = self.client.post(reverse('users:setCurrentAdminYear', kwargs= {'year':0}))
        self.assertEqual(response.status_code, 302)

        # Check updated
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, None)

    def testGetDenied(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, None)

        response = self.client.get(reverse('users:setCurrentAdminYear', kwargs= {'year':self.year.year}))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Forbidden method', status_code=403)

        # Check no update to value
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminYear, None)

class Test_response_setCurrentAdminState(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        cls.year = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2021, displayEventsOnWebsite=True)

    def setUp(self):
        self.login = self.client.login(request=HttpRequest(), username=self.email_user_state1_fullcoordinator, password=self.password)

    def testSuccess(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

        response = self.client.post(reverse('users:setCurrentAdminState', kwargs= {'stateID':self.state1.id}))
        self.assertEqual(response.status_code, 302)

        # Check updated
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, self.state1)

    def testRedirectNoReferer(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

        response = self.client.post(reverse('users:setCurrentAdminState', kwargs= {'stateID':self.state1.id}))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/")

    def testRedirectReferer(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

        response = self.client.post(reverse('users:setCurrentAdminState', kwargs= {'stateID':self.state1.id}), HTTP_REFERER='http://localhost/accounts/profile')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/accounts/profile")

    def testNotExist404(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

        response = self.client.post(reverse('users:setCurrentAdminState', kwargs= {'stateID':500}))
        self.assertEqual(response.status_code, 404)

        # Check no update to value
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

    def testNoneSuccess(self):
        self.user_state1_fullcoordinator.currentlySelectedAdminState = self.state1
        self.user_state1_fullcoordinator.save()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, self.state1)

        response = self.client.post(reverse('users:setCurrentAdminState', kwargs= {'stateID':0}))
        self.assertEqual(response.status_code, 302)

        # Check updated
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

    def testNoPemissionDenied(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

        response = self.client.post(reverse('users:setCurrentAdminState', kwargs= {'stateID': self.state2.id}))
        self.assertEqual(response.status_code, 403)

        # Check updated
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

    def testGetDenied(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

        response = self.client.get(reverse('users:setCurrentAdminState', kwargs= {'stateID':self.state1.id}))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Forbidden method', status_code=403)

        # Check updated
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminState, None)

class Test_response_setCurrentAdminCountry(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        createCountry2(cls)
        cls.country1 = cls.state1.country

        # Country-wide coordinators can view their country
        cls.coord_state1_fullcoordinator.state = None
        cls.coord_state1_fullcoordinator.save()

    def setUp(self):
        self.login = self.client.login(request=HttpRequest(), username=self.email_user_state1_fullcoordinator, password=self.password)

    def testSuccess(self):
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminCountry, None)

        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':self.country1.id}))
        self.assertEqual(response.status_code, 302)

        # Check updated
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminCountry, self.country1)

    def testSuccessSuperUser(self):
        self.client.login(request=HttpRequest(), username=self.email_user_state1_super1, password=self.password)

        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':self.country2.id}))
        self.assertEqual(response.status_code, 302)

        # Check updated
        self.user_state1_super1.refresh_from_db()
        self.assertEqual(self.user_state1_super1.currentlySelectedAdminCountry, self.country2)

    def testSuccessStateCoordinator(self):
        # State coordinators can view (and therefore select) the country of their state
        self.assertIsNotNone(self.coord_state1_viewcoordinator.state)
        self.client.login(request=HttpRequest(), username=self.email_user_state1_viewcoordinator, password=self.password)

        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':self.country1.id}))
        self.assertEqual(response.status_code, 302)

        # Check updated
        self.user_state1_viewcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_viewcoordinator.currentlySelectedAdminCountry, self.country1)

    def testStateCoordinatorOtherCountryDenied(self):
        self.client.login(request=HttpRequest(), username=self.email_user_state1_viewcoordinator, password=self.password)

        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':self.country2.id}))
        self.assertEqual(response.status_code, 403)

        # Check no update to value
        self.user_state1_viewcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_viewcoordinator.currentlySelectedAdminCountry, None)

    def testRedirectNoReferer(self):
        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':self.country1.id}))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/")

    def testRedirectReferer(self):
        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':self.country1.id}), HTTP_REFERER='http://localhost/accounts/profile')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/accounts/profile")

    def testNotExist404(self):
        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':500}))
        self.assertEqual(response.status_code, 404)

        # Check no update to value
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminCountry, None)

    def testNoneSuccess(self):
        self.user_state1_fullcoordinator.currentlySelectedAdminCountry = self.country1
        self.user_state1_fullcoordinator.save()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminCountry, self.country1)

        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':0}))
        self.assertEqual(response.status_code, 302)

        # Check updated
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminCountry, None)

    def testNoPemissionDenied(self):
        response = self.client.post(reverse('users:setCurrentAdminCountry', kwargs= {'countryID': self.country2.id}))
        self.assertEqual(response.status_code, 403)

        # Check no update to value
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminCountry, None)

    def testGetDenied(self):
        response = self.client.get(reverse('users:setCurrentAdminCountry', kwargs= {'countryID':self.country1.id}))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Forbidden method', status_code=403)

        # Check no update to value
        self.user_state1_fullcoordinator.refresh_from_db()
        self.assertEqual(self.user_state1_fullcoordinator.currentlySelectedAdminCountry, None)
