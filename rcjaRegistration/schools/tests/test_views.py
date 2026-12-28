from common.baseTests import createStates, createUsers, createSchools, createCountry2
from django.test import TestCase
from django.urls import reverse

from regions.models import Country
from schools.models import School, SchoolAdministrator

class Base_Test_SchoolFormCountry:
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        createSchools(cls)
        createCountry2(cls)
        # Domain country should not affect the school forms
        Country.objects.filter(pk=cls.state1.country.pk).update(domain='testserver')

    def login(self, user):
        self.client.force_login(user, backend='django.contrib.auth.backends.ModelBackend')

    def assertChoices(self, response, states, regions):
        self.assertCountEqual(response.context['form'].fields['state'].queryset, states)
        self.assertCountEqual(response.context['form'].fields['region'].queryset, regions)
        self.assertCountEqual([x.id for x in response.context['regionsLookup']], ['', *[state.id for state in states]])

    def assertCountry1Choices(self, response):
        self.assertChoices(response, [self.state1, self.state2], [self.region1, self.region2_state1, self.region3_state2])

    def assertCountry2Choices(self, response):
        self.assertChoices(response, [self.country2_state1], [self.country2_region1, self.country2_region2_state1])

class Test_CreateSchoolCountry(Base_Test_SchoolFormCountry, TestCase):
    def payload(self, state, region):
        return {'name': 'New School', 'state': state.id, 'region': region.id, 'postcode': '3000'}

    def testChoicesFilteredToUserCountry(self):
        self.login(self.user_state1_school1_mentor1)
        self.assertCountry1Choices(self.client.get(reverse('schools:create')))

        self.login(self.user_country2_state1_school1_mentor1)
        self.assertCountry2Choices(self.client.get(reverse('schools:create')))

    def testCountrySetFromUser(self):
        self.login(self.user_country2_state1_school1_mentor1)
        response = self.client.post(reverse('schools:create'), self.payload(self.country2_state1, self.country2_region2_state1))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(School.objects.get(name='New School').country, self.country2)

    def testOtherCountryStateAndRegionRejected(self):
        self.login(self.user_country2_state1_school1_mentor1)
        response = self.client.post(reverse('schools:create'), self.payload(self.state1, self.region1))
        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.context['form'].errors, ['state', 'region'])

class Test_SchoolDetailsCountry(Base_Test_SchoolFormCountry, TestCase):
    def setUp(self):
        # Administrator of a school in a different country to their home country
        self.user = self.user_state1_school1_mentor1
        self.school = self.country2_school1_state1
        SchoolAdministrator.objects.create(school=self.school, user=self.user)
        self.user.currentlySelectedSchool = self.school
        self.user.save()
        self.login(self.user)

    def payload(self, state, region):
        payload = {'name': 'Renamed School', 'state': state.id, 'region': region.id, 'postcode': '3000'}
        for prefix in ['campus_set', 'schooladministrator_set']:
            payload.update({
                f'{prefix}-TOTAL_FORMS': 0,
                f'{prefix}-INITIAL_FORMS': 0,
                f'{prefix}-MIN_NUM_FORMS': 0,
                f'{prefix}-MAX_NUM_FORMS': 1000,
            })
        return payload

    def testChoicesFilteredToSchoolCountry(self):
        self.assertCountry2Choices(self.client.get(reverse('schools:details')))

    def testCountryNotChanged(self):
        response = self.client.post(reverse('schools:details'), self.payload(self.country2_state1, self.country2_region2_state1))
        self.assertEqual(response.status_code, 302)
        self.school.refresh_from_db()
        self.assertEqual(self.school.name, 'Renamed School')
        self.assertEqual(self.school.country, self.country2)

    def testUserCountryStateAndRegionRejected(self):
        response = self.client.post(reverse('schools:details'), self.payload(self.state1, self.region1))
        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.context['form'].errors, ['state', 'region'])
