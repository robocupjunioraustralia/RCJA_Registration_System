from events.models import Event, Year
from regions.models import Country
from django.test import TestCase
from django.urls import reverse
from django.http import HttpRequest

from coordination.models import Coordinator, EventCoordinator
from users.models import User
from regions.models import State, Region

# Create your tests here.

def commonSetUp(self):
    self.user1 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email1, password=self.password)
    self.user2 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email2, password=self.password)

    self.state1 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name='Victoria', abbreviation='VIC')
    self.state2 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name='South Australia', abbreviation='SA')

    self.user3 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email3, password=self.password, homeState=self.state1)
    self.usersuper = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.emailsuper, password=self.password, is_staff=True, is_superuser=True)

class TestCoordinatorChangeUpdatesUserPermissions(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    emailsuper = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        commonSetUp(self)

    def testCoordinatorUserChange(self):
        # Setup
        self.coordinator1 = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Thing')
        self.assertEqual(self.user1.is_staff, True)
        self.assertEqual(self.user1.is_superuser, False)

        # test changing user field on coordinator
        self.coordinator1.user = self.user2
        self.coordinator1.save()
        self.user1.refresh_from_db()
        # Check user 1
        self.assertEqual(self.user1.is_staff, False)
        self.assertEqual(self.user1.is_superuser, False)

        # Check user 2
        self.assertEqual(self.user2.is_staff, True)
        self.assertEqual(self.user2.is_superuser, False)

    def testDelete(self):
        # Setup
        self.coordinator1 = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Thing')
        self.assertTrue(self.user1.is_staff)
        self.assertFalse(self.user1.is_superuser)

        # Delete
        self.coordinator1.delete()
        self.user1.refresh_from_db()
        
        # Check delete success
        self.assertFalse(Coordinator.objects.exists())

        # Check permissions update
        self.assertFalse(self.user1.is_staff)
        self.assertFalse(self.user1.is_superuser)

    def testDeleteRemovesAdminStateFilter(self):
        # Setup
        self.coordinator1 = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Thing')
        self.coordinator2 = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user2, state=self.state2, permissionLevel='full', position='Thing')
        self.user1.currentlySelectedAdminState = self.state1
        self.user1.save()

        self.user1.refresh_from_db()
        self.assertEqual(self.user1.currentlySelectedAdminState, self.state1)

        # Delete
        self.coordinator1.delete()
        self.user1.refresh_from_db()

        # Check state filter cleared
        self.assertIsNone(self.user1.currentlySelectedAdminState)

    def testRemoveSuperuserRemovesAdminStateFilter(self):
        # Setup
        self.user1.is_superuser = True
        self.user1.currentlySelectedAdminState = self.state1
        self.user1.save()

        self.user1.refresh_from_db()
        self.assertEqual(self.user1.currentlySelectedAdminState, self.state1)

        # Remove superuser
        self.user1.is_superuser = False
        self.user1.save()
        self.user1.refresh_from_db()

        # Check state filter cleared
        self.assertIsNone(self.user1.currentlySelectedAdminState)

    def testDeleteRemovesAdminCountryFilter(self):
        # Setup
        country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.coordinator1 = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Thing')
        self.coordinator2 = Coordinator.objects.create(country=country2, user=self.user1, state=None, permissionLevel='full', position='Thing')
        self.user1.currentlySelectedAdminCountry = country2
        self.user1.save()

        self.user1.refresh_from_db()
        self.assertEqual(self.user1.currentlySelectedAdminCountry, country2)

        # Delete
        self.coordinator2.delete()
        self.user1.refresh_from_db()

        # Check country filter cleared
        self.assertIsNone(self.user1.currentlySelectedAdminCountry)

    def testCountryChangeRemovesAdminCountryFilterAndKeepsStaff(self):
        country1 = Country.objects.get(alphaCode='AUS')
        country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        country3 = Country.objects.create(name='Singapore', alphaCode='SGP')
        coordinator = Coordinator.objects.create(country=country1, user=self.user1, state=None, permissionLevel='full', position='Thing')
        coordinator3 = Coordinator.objects.create(country=country3, user=self.user1, state=None, permissionLevel='full', position='Thing')
        self.user1.currentlySelectedAdminCountry = country1
        self.user1.save()
        self.user1.refresh_from_db()
        self.assertEqual(self.user1.currentlySelectedAdminCountry, country1)
        self.assertTrue(self.user1.is_staff)

        coordinator.country = country2
        coordinator.save()
        self.user1.refresh_from_db()

        self.assertIsNone(self.user1.currentlySelectedAdminCountry)
        self.assertTrue(self.user1.is_staff)

    def testDeleteKeepsAdminCountryFilterIfStillViewable(self):
        # Setup
        country1 = Country.objects.get(alphaCode='AUS')
        country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        country3 = Country.objects.create(name='Singapore', alphaCode='SGP')
        self.coordinator1 = Coordinator.objects.create(country=country1, user=self.user1, state=self.state1, permissionLevel='full', position='Thing')
        self.coordinator2 = Coordinator.objects.create(country=country2, user=self.user1, state=None, permissionLevel='full', position='Thing')
        self.coordinator3 = Coordinator.objects.create(country=country3, user=self.user1, state=None, permissionLevel='full', position='Thing')
        self.user1.currentlySelectedAdminCountry = country1
        self.user1.save()
        self.user1.refresh_from_db()
        self.assertEqual(self.user1.currentlySelectedAdminCountry, country1)

        # Delete
        self.coordinator2.delete()
        self.user1.refresh_from_db()

        # Check country filter kept
        self.assertEqual(self.user1.currentlySelectedAdminCountry, country1)

    def testDeleteRemovesAdminCountryFilterIfStillViewableButLastCountry(self):
        # Setup
        country1 = Country.objects.get(alphaCode='AUS')
        country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.coordinator1 = Coordinator.objects.create(country=country1, user=self.user1, state=self.state1, permissionLevel='full', position='Thing')
        self.coordinator2 = Coordinator.objects.create(country=country2, user=self.user1, state=None, permissionLevel='full', position='Thing')
        self.user1.currentlySelectedAdminCountry = country1
        self.user1.save()
        self.user1.refresh_from_db()
        self.assertEqual(self.user1.currentlySelectedAdminCountry, country1)

        # Delete
        self.coordinator2.delete()
        self.user1.refresh_from_db()

        # Check country filter kept
        self.assertIsNone(self.user1.currentlySelectedAdminCountry)
    
    def testDeleteRemovesAdminYearFilter(self):
        # Setup
        Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2024, displayEventsOnWebsite=True)
        self.coordinator1 = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Thing')
        self.user1.currentlySelectedAdminYear = 2024
        self.user1.save()

        self.user1.refresh_from_db()
        self.assertEqual(self.user1.currentlySelectedAdminYear, 2024)

        # Delete
        self.coordinator1.delete()
        self.user1.refresh_from_db()

        # Check year filter cleared
        self.assertIsNone(self.user1.currentlySelectedAdminYear)

    def testDeletedKeepsAdminYearFilterIfStillViewable(self):
        # Setup
        Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2024, displayEventsOnWebsite=True)
        country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.coordinator1 = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Thing')
        self.coordinator2 = Coordinator.objects.create(country=country2, user=self.user1, state=None, permissionLevel='full', position='Thing')
        self.user1.currentlySelectedAdminYear = 2024
        self.user1.save()

        # Delete one coordinator
        self.coordinator2.delete()
        self.user1.refresh_from_db()

        # Check year filter kept
        self.assertEqual(self.user1.currentlySelectedAdminYear, 2024)

    def testRemoveSuperuserRemovesAdminCountryFilter(self):
        # Setup
        country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.user1.is_superuser = True
        self.user1.currentlySelectedAdminCountry = Country.objects.get(alphaCode='AUS')
        self.user1.save()

        self.user1.refresh_from_db()
        self.assertEqual(self.user1.currentlySelectedAdminCountry, Country.objects.get(alphaCode='AUS'))

        # Remove superuser
        self.user1.is_superuser = False
        self.user1.save()
        self.user1.refresh_from_db()

        # Check country filter cleared
        self.assertIsNone(self.user1.currentlySelectedAdminCountry)

    def testAdminBulkDeleteFails(self):
        # Setup
        self.client.login(request=HttpRequest(), username=self.emailsuper, password=self.password)

        self.coordinator1 = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Thing')
        self.assertTrue(self.user1.is_staff)
        self.assertFalse(self.user1.is_superuser)
        numCoordinators = Coordinator.objects.count()

        # Bulk delete coordinator
        payload = {
            'post': "yes",
            '_selected_action': self.coordinator1.id,
            'action': 'delete_selected'
        }

        response = self.client.post(reverse('admin:coordination_coordinator_changelist'), data=payload)
        self.user1.refresh_from_db()

        # Check delete failure - bulk delete disabled
        self.assertEqual(response.status_code, 302)
        self.assertEqual(numCoordinators, Coordinator.objects.count())

class TestEventCoordinatorChangeUpdatesUserPermissions(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    emailsuper = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        commonSetUp(self)
        Year.objects.create(country=self.state1.country, year=2024, displayEventsOnWebsite=True)
        self.event1 = self.createEvent(self.state1)
        self.event2 = self.createEvent(self.state2)

    def createEvent(self, state):
        return Event.objects.create(year=2024, state=state, name=f'{state} Competition', eventType='competition', status='published', directEnquiriesTo=self.usersuper)

    def appoint(self, user):
        return EventCoordinator.objects.create(user=user, event=self.event1, permissionLevel='full', position='Thing')

    def assertEventCoordinatorPermissions(self, user, expected):
        # Fetched again so permissions are not read from the cache
        user = User.objects.get(pk=user.pk)
        self.assertEqual(user.is_staff, expected)
        self.assertFalse(user.is_superuser)
        self.assertEqual(user.has_perm('events.change_event'), expected)
        self.assertEqual(user.has_perm('teams.add_team'), expected)

    def testCreate(self):
        self.assertEventCoordinatorPermissions(self.user1, False)

        self.appoint(self.user1)

        self.assertEventCoordinatorPermissions(self.user1, True)

    def testUserChange(self):
        coordinator = self.appoint(self.user1)

        self.assertEventCoordinatorPermissions(self.user1, True)
        self.assertEventCoordinatorPermissions(self.user2, False)
        coordinator.user = self.user2
        coordinator.save()

        self.assertEventCoordinatorPermissions(self.user1, False)
        self.assertEventCoordinatorPermissions(self.user2, True)

    def testEventChange(self):
        coordinator = self.appoint(self.user1)
        self.user1.currentlySelectedAdminState = self.state1
        self.user1.save()
        self.user1.refresh_from_db()
        self.assertEqual(self.user1.currentlySelectedAdminState, self.state1)

        coordinator = EventCoordinator.objects.get(pk=coordinator.pk)
        coordinator.event = self.event2
        coordinator.save()

        self.assertEventCoordinatorPermissions(self.user1, True)
        # The state of the previous event can no longer be viewed, so is no longer selected
        self.user1.refresh_from_db()
        self.assertIsNone(self.user1.currentlySelectedAdminState)

    def testDelete(self):
        coordinator = self.appoint(self.user1)
        self.assertEventCoordinatorPermissions(self.user1, True)

        coordinator.delete()

        self.assertEventCoordinatorPermissions(self.user1, False)

    def testEventDelete(self):
        self.appoint(self.user1)
        self.assertEventCoordinatorPermissions(self.user1, True)

        self.event1.delete()

        self.assertFalse(EventCoordinator.objects.exists())
        self.assertEventCoordinatorPermissions(self.user1, False)
