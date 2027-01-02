from regions.models import Country
from common.baseTests.populateDatabase import createStates, createUsers, createEvents

from django.test import RequestFactory, TestCase
from django.urls import reverse

from events.models import Event, Year
from .views import StateViewSet
from regions.models import State

# Unit tests

class TestEventsBaseQueryset(TestCase):
    def setUp(self):
        createStates(self)
        createUsers(self)
        createEvents(self)
        self.country.domain = 'testserver'
        self.country.save()
        self.request = RequestFactory().get('/')

    def testPublishedEventIncluded(self):
        qs = StateViewSet.eventsBaseQueryset(self, 'ST1')
        self.assertIn(self.state1_openCompetition, qs)

    def testPublishedEventIncludedLowercase(self):
        qs = StateViewSet.eventsBaseQueryset(self, 'st1')
        self.assertIn(self.state1_openCompetition, qs)

    def testDraftEventNotIncluded(self):
        self.state1_openCompetition.status = 'draft'
        self.state1_openCompetition.save()

        qs = StateViewSet.eventsBaseQueryset(self, 'ST1')
        self.assertNotIn(self.state1_openCompetition, qs)

    def testDisplayWebsiteFalseNotIncluded(self):
        self.year.displayEventsOnWebsite = False
        self.year.save()

        qs = StateViewSet.eventsBaseQueryset(self, 'ST1')
        self.assertNotIn(self.state1_openCompetition, qs)

    def testGlobalEventIncluded(self):
        self.stateNational = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCountryWide=True, name='National', abbreviation='NAT', typeWebsite=True)
        self.state1_openCompetition.countryWide = True
        self.state1_openCompetition.save()

        qs = StateViewSet.eventsBaseQueryset(self, 'NAT')
        self.assertIn(self.state1_openCompetition, qs)

    def testGlobalEventNotIncluded(self):
        self.state1_openCompetition.countryWide = True
        self.state1_openCompetition.save()

        qs = StateViewSet.eventsBaseQueryset(self, 'ST1')
        self.assertNotIn(self.state1_openCompetition, qs)

    def testGlobalEventIncluded_includeGlobal(self):
        self.state1_openCompetition.countryWide = True
        self.state1_openCompetition.save()

        qs = StateViewSet.eventsBaseQueryset(self, 'ST1', includeGlobal=True)
        self.assertIn(self.state1_openCompetition, qs)

    def testGlobalEventIncluded_globalState(self):
        self.stateNational = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCountryWide=True, typeCompetition=True, name='National', abbreviation='NAT', typeWebsite=True)
        self.state1_openCompetition.state = self.stateNational
        self.state1_openCompetition.save()

        qs = StateViewSet.eventsBaseQueryset(self, 'NAT')
        self.assertIn(self.state1_openCompetition, qs)

    def testTbcEventIncluded(self):
        qs = StateViewSet.eventsBaseQueryset(self, 'ST1', includeGlobal=True)
        self.assertIn(self.state1_TbcCompetition, qs)

    def testOtherCountriesGlobalEventsExcluded(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        otherState = State.objects.create(country=otherCountry, name='National', abbreviation='NAT', typeCountryWide=True)
        otherEvent = Event.objects.create(state=otherState, year=self.year.year, name='Other event', eventType='competition', status='published', countryWide=True, directEnquiriesTo=self.user_state1_super1)
        nationalState = State.objects.create(country=self.country, name='National', abbreviation='NAT', typeCountryWide=True, typeWebsite=True)
        self.state1_openCompetition.countryWide = True
        self.state1_openCompetition.save()

        for abbreviation, includeGlobal in [('ST1', True), (nationalState.abbreviation, False)]:
            with self.subTest(abbreviation=abbreviation):
                qs = StateViewSet.eventsBaseQueryset(self, abbreviation, includeGlobal)
                self.assertIn(self.state1_openCompetition, qs)
                self.assertNotIn(otherEvent, qs)

    def testOtherCountryWebsiteYearDoesNotPublishEvents(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        Year.objects.create(country=otherCountry, year=self.year.year, displayEventsOnWebsite=True)
        self.year.displayEventsOnWebsite = False
        self.year.save()

        qs = StateViewSet.eventsBaseQueryset(self, 'ST1')
        self.assertNotIn(self.state1_openCompetition, qs)

# View tests

class TestStates(TestCase):
    def setUp(self):
        createStates(self)
        createUsers(self)
        createEvents(self)
        self.country.domain = 'testserver'
        self.country.save()

    # List view

    def testListViewLoads(self):
        response = self.client.get('/api/v1/public/states/')
        self.assertEqual(response.status_code, 200)

    def testCorrectListContent(self):
        response = self.client.get('/api/v1/public/states/')
        self.assertJSONEqual(response.content, [{"id":self.state1.id,"name":"State 1","abbreviation":"ST1"},{"id":self.state2.id,"name":"State 2","abbreviation":"ST2"}])

    def testCorrectListContentNotWebsite(self):
        self.state1.typeWebsite = False
        self.state1.save()

        response = self.client.get('/api/v1/public/states/')
        self.assertJSONEqual(response.content, [{"id":self.state2.id,"name":"State 2","abbreviation":"ST2"}])

    def testCorrectListContentExcludesOtherCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL', domain='other.example.com')
        State.objects.create(country=otherCountry, typeWebsite=True, name='Other State', abbreviation='OTH')

        response = self.client.get('/api/v1/public/states/')
        self.assertJSONEqual(response.content, [{"id":self.state1.id,"name":"State 1","abbreviation":"ST1"},{"id":self.state2.id,"name":"State 2","abbreviation":"ST2"}])

    def testUnknownCountryReturnsNoStatesOrEvents(self):
        self.country.domain = None
        self.country.save()

        self.assertJSONEqual(self.client.get('/api/v1/public/states/').content, [])
        self.assertEqual(self.client.get('/api/v1/public/states/ST1/').status_code, 404)
        self.assertEqual(self.client.get('/api/v1/public/states/ST1/allEvents/').status_code, 404)

    def testStateAbbreviationsAreScopedByCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        State.objects.create(country=otherCountry, typeWebsite=True, name='Other State', abbreviation='ST1')

        response = self.client.get('/api/v1/public/states/ST1/')
        self.assertJSONEqual(response.content, {"id":self.state1.id,"name":"State 1","abbreviation":"ST1"})
        self.assertEqual(self.client.get('/api/v1/public/states/ST1/allEvents/').status_code, 200)

    def testPaginationOnePageNoLink(self):
        response = self.client.get('/api/v1/public/states/')
        self.assertFalse('Link' in response.headers)

    def testPaginationTwoPagesLink(self):
        for i in range(50):
            self.state1 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name=f'New State {i}', abbreviation=f'N{i}', typeWebsite=True)
        
        response = self.client.get('/api/v1/public/states/')
        self.assertTrue('Link' in response.headers)
        self.assertEqual(
            response.headers['Link'],
            '<http://testserver/api/v1/public/states/?page=2>; rel="next", <http://testserver/api/v1/public/states/?page=2>; rel="last"'
        )

    def testPaginationPageTwoLoads(self):
        for i in range(50):
            self.state1 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name=f'New State {i}', abbreviation=f'N{i}', typeWebsite=True)
        
        response = self.client.get('/api/v1/public/states/?page=2')
        self.assertEqual(response.status_code, 200)

    # Details view

    def testDetailViewLoads(self):
        response = self.client.get('/api/v1/public/states/ST1/')
        self.assertEqual(response.status_code, 200)

    def testDetailViewLoadsLowercase(self):
        response = self.client.get('/api/v1/public/states/st1/')
        self.assertEqual(response.status_code, 200)

    def testCorrectDetailContent(self):
        response = self.client.get('/api/v1/public/states/ST1/')
        self.assertJSONEqual(response.content, {"id":self.state1.id,"name":"State 1","abbreviation":"ST1"})

    def testNotWebsiteState404(self):
        self.state1.typeWebsite = False
        self.state1.save()

        response = self.client.get('/api/v1/public/states/ST1/')
        self.assertEqual(response.status_code, 404)

    def testPostDenied(self):
        response = self.client.post('/api/v1/public/states/ST1/', data={})
        self.assertEqual(response.status_code, 403)

class TestEvents(TestCase):
    def setUp(self):
        createStates(self)
        createUsers(self)
        createEvents(self)
        self.country.domain = 'testserver'
        self.country.save()

    # All events

    def testAllEventsLoads(self):
        response = self.client.get('/api/v1/public/states/ST1/allEvents/')
        self.assertEqual(response.status_code, 200)

    def testAllEventsInAllEvents(self):
        response = self.client.get('/api/v1/public/states/ST1/allEvents/')
        self.assertContains(response, 'State 1 Open Competition')
        self.assertContains(response, 'State 1 Closed Competition 1')
        self.assertContains(response, 'State 1 Closed Competition 2')
        self.assertContains(response, 'State 1 Open Workshop')
        self.assertContains(response, 'State 1 Past Competition')
        self.assertContains(response, 'State 1 TBC Competition')

    def testAllEventsDetailedLoads(self):
        response = self.client.get('/api/v1/public/states/ST1/allEventsDetailed/')
        self.assertEqual(response.status_code, 200)

    def testAllEventsInAllEventsDetailed(self):
        response = self.client.get('/api/v1/public/states/ST1/allEventsDetailed/')
        self.assertContains(response, 'State 1 Open Competition')
        self.assertContains(response, 'State 1 Closed Competition 1')
        self.assertContains(response, 'State 1 Closed Competition 2')
        self.assertContains(response, 'State 1 Open Workshop')
        self.assertContains(response, 'State 1 Past Competition')
        self.assertContains(response, 'State 1 TBC Competition')

    # Upcoming events

    def testUpcomingEventsLoads(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingEvents/')
        self.assertEqual(response.status_code, 200)

    def testUpcomingEventsLoadsLowercase(self):
        response = self.client.get('/api/v1/public/states/st1/upcomingEvents/')
        self.assertEqual(response.status_code, 200)

    def testAllUpcomingEventsInUpcomingEvents(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingEvents/')
        self.assertContains(response, 'State 1 Open Competition')
        self.assertContains(response, 'State 1 Closed Competition 1')
        self.assertContains(response, 'State 1 Closed Competition 2')
        self.assertContains(response, 'State 1 Open Workshop')
        self.assertContains(response, 'State 1 TBC Competition')

    def testPastEventNotInUpcomingEvents(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingEvents/')
        self.assertNotContains(response, 'State 1 Past Competition')

    def testUpcomingEventsNotWebsiteState404(self):
        self.state1.typeWebsite = False
        self.state1.save()

        response = self.client.get('/api/v1/public/states/ST1/upcomingEvents/')
        self.assertEqual(response.status_code, 404)

    def testUpcomingCompetitionsLoads(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingCompetitions/')
        self.assertEqual(response.status_code, 200)

    def testUpcomingCompetitionsInUpcomingCompetitions(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingCompetitions/')
        self.assertContains(response, 'State 1 Open Competition')
        self.assertContains(response, 'State 1 Closed Competition 1')
        self.assertContains(response, 'State 1 Closed Competition 2')
        self.assertContains(response, 'State 1 TBC Competition')

    def testOtherStateEventNotInUpcomingCompetitions(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingCompetitions/')
        self.assertNotContains(response, 'State 2 Open Competition')

    def testPastEventNotInUpcomingCompetitions(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingCompetitions/')
        self.assertNotContains(response, 'State 1 Past Competition')

    def testWorkshopNotInUpcomingCompetitions(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingCompetitions/')
        self.assertNotContains(response, 'State 1 Open Workshop')

    def testUpcomingWorkshopsLoads(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingWorkshops/')
        self.assertEqual(response.status_code, 200)

    def testWorkshopInUpcomingWorkshops(self):
        response = self.client.get('/api/v1/public/states/ST1/upcomingWorkshops/')
        self.assertContains(response, 'State 1 Open Workshop')

    # Past events

    def testPastEventsLoads(self):
        response = self.client.get('/api/v1/public/states/ST1/pastEvents/')
        self.assertEqual(response.status_code, 200)

    def testPastCompetitionsLoads(self):
        response = self.client.get('/api/v1/public/states/ST1/pastCompetitions/')
        self.assertEqual(response.status_code, 200)

    def testPastEventInPastCompetitions(self):
        response = self.client.get('/api/v1/public/states/ST1/pastCompetitions/')
        self.assertContains(response, 'State 1 Past Competition')

    def testUpcomingCompetitionNotInPastCompetitions(self):
        response = self.client.get('/api/v1/public/states/ST1/pastCompetitions/')
        self.assertNotContains(response, 'State 1 Open Competition')

    def testPastWorkshopsLoads(self):
        response = self.client.get('/api/v1/public/states/ST1/pastWorkshops/')
        self.assertEqual(response.status_code, 200)

    def testTbcEventNotInPastCompetitions(self):
        response = self.client.get('/api/v1/public/states/ST1/pastCompetitions/')
        self.assertNotContains(response, 'State 1 TBC Competition')
