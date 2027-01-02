from regions.models import Country, State
from django.db.models import Q
from django.test import TestCase
from unittest.mock import patch
from common.baseTests import createStates, createUsers, createSchools, createEvents, createCountry2
from coordination.permissions import coordinatorFilterQueryset, selectedCountryFilterQueryset, selectedFilterQueryset, checkCoordinatorPermission, checkCoordinatorPermissionLevel, getFilteringPermissionLevels, getEventFilteringPermissionLevels, getEventCoordinatorPermissions, checkStateAndCountryCoordinatorPermission
from coordination.permissions.utils import getObjectCountry, getEventCoordinatorScope, getConnectedFilter, filterByPK, isCountryWideObject, isConnected, checkStateAndCountryConnectedViewPermission, checkEventCoordinatorPermission
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ImproperlyConfigured

import datetime

from users.models import User
from coordination.models import Coordinator, EventCoordinator
from events.models import Division, Event, Year
from teams.models import Team

class RequestObj:
    def __init__(self):
        pass

class BaseModelTest:
    def __init__(self, country):
        self.country = country

    class _meta:
        model_name = 'testmodelonly'
        app_label = 'testapponly'

    def getCountry(self):
        return self.country

class ModelTestState(BaseModelTest):
    def __init__(self, state):
        super().__init__(state.country)
        self.state = state

    def getState(self):
        return self.state

class ModelTestStateCountryWidePermissions(BaseModelTest):
    def __init__(self, state):
        super().__init__(state.country)
        self.state = state

    def getState(self):
        return self.state

class ModelTestCountryWide(BaseModelTest):
    pass

class ModelTestCountryWideStateViewCountryWide(BaseModelTest):
    stateCoordinatorViewCountryWide = True

class ModelTestLevelPermissions(BaseModelTest):
    """No relationship to state, so all objects are country-wide"""
    stateCoordinatorViewCountryWide = True

    @classmethod
    def stateCoordinatorPermissions(cls, level):
        if level in ['full']:
            return ['add', 'view', 'change', 'delete']
        elif level in ['viewall']:
            return ['view']
        return []

class ModelTestLevelPermissionsState(ModelTestLevelPermissions):
    """Related to state, country-wide if state is None"""
    def __init__(self, country, state):
        super().__init__(country)
        self.state = state

    def getState(self):
        return self.state

class ModelTestLevelPermissionsNoViewCountryWide(ModelTestLevelPermissions):
    stateCoordinatorViewCountryWide = False

class ModelTestLevelPermissionsStateNoViewCountryWide(ModelTestLevelPermissionsState):
    stateCoordinatorViewCountryWide = False

class ModelTestEventPermissions(BaseModelTest):
    """The same permissions for state and event coordinators"""
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return {'full': ['add', 'view', 'change', 'delete'], 'viewall': ['view']}.get(level, [])

    @classmethod
    def eventCoordinatorPermissions(cls, level):
        return cls.stateCoordinatorPermissions(level)

class ModelTestEventScope(ModelTestEventPermissions):
    eventCoordinatorScope = 'event'

    def __init__(self, event):
        super().__init__(event.state.country)
        self.event = event

    def getEvent(self):
        return self.event

    def getState(self):
        return self.event.state

class ModelTestStateScope(ModelTestEventPermissions):
    eventCoordinatorScope = 'state'
    stateCoordinatorViewCountryWide = True

    def __init__(self, country, state):
        super().__init__(country)
        self.state = state

    def getState(self):
        return self.state

class ModelTestStateScopeNoViewCountryWide(ModelTestStateScope):
    stateCoordinatorViewCountryWide = False

class ModelTestConnectedScope(ModelTestEventPermissions):
    eventCoordinatorScope = 'connected'
    connectedEventLookup = 'baseeventattendance__event'

class ModelTestNoEventPermissions(BaseModelTest):
    pass

def connectedSetUp(self):
    """mentor4 from state 2 is the object under test, enterEvent connects them to an event"""
    createStates(self)
    createUsers(self)
    createSchools(self)
    createEvents(self)
    self.visitor = self.user_state2_school3_mentor4

def enterEvent(self, event, year=None):
    event.year = year or datetime.date.today().year
    Event.objects.filter(pk=event.pk).update(year=event.year)
    Team.objects.create(event=event, division=self.division3, mentorUser=self.visitor, school=self.school3_state2, name=f'Team {event.pk}')

def appointEventCoordinator(user, event, permissionLevel='full'):
    return EventCoordinator.objects.create(user=user, event=event, permissionLevel=permissionLevel, position='Text')

class Test_getEventCoordinatorScope(TestCase):
    def testNoDeclaration(self):
        self.assertIsNone(getEventCoordinatorScope(ModelTestNoEventPermissions))

    def testValidScopes(self):
        for model, scope in [(ModelTestEventScope, 'event'), (ModelTestStateScope, 'state'), (ModelTestConnectedScope, 'connected')]:
            with self.subTest(scope=scope):
                self.assertEqual(getEventCoordinatorScope(model), scope)

    def testMissingScope(self):
        self.assertRaises(ImproperlyConfigured, getEventCoordinatorScope, ModelTestEventPermissions)

    def testInvalidScope(self):
        with patch.object(ModelTestEventScope, 'eventCoordinatorScope', 'other'):
            self.assertRaises(ImproperlyConfigured, getEventCoordinatorScope, ModelTestEventScope)

    def testConnectedScopeWithoutLookup(self):
        with patch.object(ModelTestStateScope, 'eventCoordinatorScope', 'connected'):
            self.assertRaises(ImproperlyConfigured, getEventCoordinatorScope, ModelTestStateScope)

class Test_getEventCoordinatorPermissions(TestCase):
    def testNoDeclaration(self):
        self.assertEqual(getEventCoordinatorPermissions(ModelTestNoEventPermissions, 'full'), [])

    def testEventScopeAllPermissions(self):
        self.assertEqual(getEventCoordinatorPermissions(ModelTestEventScope, 'full'), ['add', 'view', 'change', 'delete'])

    def testOtherScopesViewOnly(self):
        for model in [ModelTestStateScope, ModelTestConnectedScope]:
            with self.subTest(model=model.__name__):
                self.assertEqual(getEventCoordinatorPermissions(model, 'full'), ['view'])

    def testLevelWithoutPermissions(self):
        self.assertEqual(getEventCoordinatorPermissions(ModelTestEventScope, 'other'), [])

class Test_getEventFilteringPermissionLevels(TestCase):
    def testLevelsWithAnyPermission(self):
        self.assertEqual(getEventFilteringPermissionLevels(ModelTestEventScope, ['view']), ['viewall', 'full'])
        self.assertEqual(getEventFilteringPermissionLevels(ModelTestEventScope, ['add', 'change']), ['full'])

    def testLimitedByScope(self):
        self.assertEqual(getEventFilteringPermissionLevels(ModelTestStateScope, ['change']), [])

    def testNoDeclaration(self):
        self.assertEqual(getEventFilteringPermissionLevels(ModelTestNoEventPermissions, ['view']), [])

class Test_getConnectedFilter(TestCase):
    def testConditionsUseLookupAndOnlyRecentEvents(self):
        expected = Q(lookup__state=1, lookup__year__gte=datetime.date.today().year - 1)

        self.assertEqual(getConnectedFilter('lookup', state=1), expected)

class Test_filterByPK(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)

    # State 1 and state 2 both have two coordinators
    condition = Q(coordinator__permissionLevel__in=['full', 'viewall'])

    def testNoDuplicates(self):
        qs = filterByPK(State.objects.all(), self.condition)

        self.assertQuerySetEqual(qs, [self.state1, self.state2], ordered=False)

    def testExistingFiltersKept(self):
        qs = filterByPK(State.objects.filter(pk=self.state1.pk), self.condition)

        self.assertQuerySetEqual(qs, [self.state1])

class Test_isCountryWideObject(TestCase):
    def testModelWithoutState(self):
        self.assertTrue(isCountryWideObject(ModelTestCountryWide, ModelTestCountryWide(None)))
        self.assertTrue(isCountryWideObject(ModelTestCountryWide, None))

    def testBlankState(self):
        self.assertTrue(isCountryWideObject(ModelTestStateScope, ModelTestStateScope(None, None)))

    def testHasState(self):
        self.assertFalse(isCountryWideObject(ModelTestStateScope, ModelTestStateScope(None, 'state')))
        self.assertFalse(isCountryWideObject(ModelTestStateScope, None))

class Test_isConnected(TestCase):
    def setUp(self):
        connectedSetUp(self)

    def testNoLookup(self):
        self.assertFalse(isConnected(ModelTestCountryWide(None)))

    def testUnsavedObject(self):
        self.assertFalse(isConnected(User()))

    def testRecentEvents(self):
        for yearsAgo, expected in [(0, True), (1, True), (2, False)]:
            with self.subTest(yearsAgo=yearsAgo):
                Team.objects.all().delete()
                enterEvent(self, self.state1_openCompetition, datetime.date.today().year - yearsAgo)

                self.assertEqual(isConnected(self.visitor, pk=self.state1_openCompetition.pk), expected)

    def testConditionsApplyToSameRegistration(self):
        enterEvent(self, self.state1_openCompetition, datetime.date.today().year - 2)
        enterEvent(self, self.state2_openCompetition)

        # The state 1 event is too old, and the recent event isn't in state 1
        self.assertFalse(isConnected(self.visitor, state=self.state1))
        self.assertTrue(isConnected(self.visitor, state=self.state2))

class Test_checkStateAndCountryConnectedViewPermission(TestCase):
    def setUp(self):
        connectedSetUp(self)
        enterEvent(self, self.state1_openCompetition)
        self.request = RequestObj()
        self.request.user = self.user_state1_fullcoordinator

    def check(self, permission='view', model=ModelTestConnectedScope, obj=None):
        return checkStateAndCountryConnectedViewPermission(self.request, model, obj or self.visitor, permission)

    def testStateCoordinatorOfEventState(self):
        self.assertTrue(self.check())

    def testStateCoordinatorOfOtherState(self):
        self.request.user = self.user_state2_fullcoordinator

        self.assertFalse(self.check())

    def testOnlyView(self):
        self.assertFalse(self.check('change'))

    def testNoneObj(self):
        self.assertFalse(checkStateAndCountryConnectedViewPermission(self.request, ModelTestConnectedScope, None, 'view'))

    def testModelWithoutLookup(self):
        self.assertFalse(self.check(model=ModelTestStateScope))

    def testLevelWithoutView(self):
        self.coord_state1_fullcoordinator.permissionLevel = 'schoolmanager'
        self.coord_state1_fullcoordinator.save()

        self.assertFalse(self.check())

    def testCountryWideCoordinator(self):
        self.coord_state2_fullcoordinator.state = None
        self.coord_state2_fullcoordinator.save()
        self.request.user = self.user_state2_fullcoordinator

        self.assertTrue(self.check())

        # countryWideCoordinatorPermissions is used instead of stateCoordinatorPermissions if defined
        with patch.object(ModelTestConnectedScope, 'countryWideCoordinatorPermissions', lambda level: [], create=True):
            self.assertFalse(self.check())

class Test_checkEventCoordinatorPermission(TestCase):
    def setUp(self):
        connectedSetUp(self)
        createCountry2(self)
        self.country1 = self.state1.country
        self.request = RequestObj()
        self.request.user = self.user_notstaff
        appointEventCoordinator(self.user_notstaff, self.state1_openCompetition)

    def check(self, obj, permission='view', model=None):
        return checkEventCoordinatorPermission(self.request, model or type(obj), obj, permission)

    def testNoDeclaration(self):
        self.assertFalse(self.check(ModelTestNoEventPermissions(self.country1)))

    def testNotEventCoordinator(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertFalse(self.check(None, model=ModelTestEventScope))

    def testLevelWithoutPermission(self):
        EventCoordinator.objects.update(permissionLevel='viewall')

        self.assertFalse(self.check(None, 'change', ModelTestEventScope))
        self.assertTrue(self.check(None, 'view', ModelTestEventScope))

    def testEventScope(self):
        self.assertTrue(self.check(ModelTestEventScope(self.state1_openCompetition), 'change'))
        self.assertFalse(self.check(ModelTestEventScope(self.state1_openWorkshop)))

    def testEventScopeObjWithoutEvent(self):
        self.assertFalse(self.check(ModelTestStateScope(self.country1, self.state1), model=ModelTestEventScope))

    def testStateScope(self):
        self.assertTrue(self.check(ModelTestStateScope(self.country1, self.state1)))
        self.assertFalse(self.check(ModelTestStateScope(self.country1, self.state1), 'change'))
        self.assertFalse(self.check(ModelTestStateScope(self.country1, self.state2)))
        self.assertFalse(self.check(ModelTestStateScope(self.country2, self.country2_state1)))

    def testStateScopeCountryWideObj(self):
        self.assertTrue(self.check(ModelTestStateScope(self.country1, None)))
        self.assertFalse(self.check(ModelTestStateScope(self.country2, None)))
        self.assertFalse(self.check(ModelTestStateScopeNoViewCountryWide(self.country1, None)))

    def testConnectedScope(self):
        self.assertFalse(self.check(self.visitor, model=ModelTestConnectedScope))

        enterEvent(self, self.state1_openCompetition)

        self.assertTrue(self.check(self.visitor, model=ModelTestConnectedScope))
        self.assertFalse(self.check(self.visitor, 'change', ModelTestConnectedScope))

class Test_checkStateAndCountryCoordinatorPermission(TestCase):
    def setUp(self):
        multiCountrySetUp(self)
        self.request.user = self.user_state1_fullcoordinator

    def check(self, obj, permission, model=ModelTestStateScope):
        return checkStateAndCountryCoordinatorPermission(self.request, model, obj, permission)

    def testStateCoordinator(self):
        self.assertTrue(self.check(ModelTestStateScope(self.country1, self.state1), 'change'))
        self.assertFalse(self.check(ModelTestStateScope(self.country1, self.state2), 'view'))
        self.assertTrue(self.check(None, 'change'))

    def testStateCoordinatorCountryWideObj(self):
        self.assertTrue(self.check(ModelTestStateScope(self.country1, None), 'view'))
        self.assertFalse(self.check(ModelTestStateScope(self.country1, None), 'change'))
        self.assertFalse(self.check(ModelTestStateScope(self.country2, None), 'view'))
        self.assertFalse(self.check(ModelTestStateScopeNoViewCountryWide(self.country1, None), 'view', ModelTestStateScopeNoViewCountryWide))

    def testCountryWideCoordinator(self):
        self.request.user = self.user_countryWideCoordinator

        self.assertTrue(self.check(ModelTestStateScope(self.country1, None), 'change'))
        self.assertFalse(self.check(ModelTestStateScope(self.country2, None), 'change'))

        with patch.object(ModelTestStateScope, 'countryWideCoordinatorPermissions', lambda level: ['view'], create=True):
            self.assertFalse(self.check(ModelTestStateScope(self.country1, self.state1), 'change'))

class Test_checkCoordinatorPermission_eventCoordinator(TestCase):
    """How the grants from each type of coordinator combine"""
    def setUp(self):
        connectedSetUp(self)
        self.request = RequestObj()

        # Test models don't have Django permissions
        patcher = patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def check(self, obj, permission, model=None):
        return checkCoordinatorPermission(self.request, model or type(obj), obj, permission)

    def testStateAndEventCoordinatorGrantsCombine(self):
        appointEventCoordinator(self.user_state1_viewcoordinator, self.state2_openCompetition)
        self.request.user = self.user_state1_viewcoordinator

        self.assertTrue(self.check(ModelTestEventScope(self.state2_openCompetition), 'change'))
        # Event coordinator access doesn't extend the state view coordinator's access to state 1
        self.assertFalse(self.check(ModelTestEventScope(self.state1_openCompetition), 'change'))
        self.assertTrue(self.check(ModelTestEventScope(self.state1_openCompetition), 'view'))

    def testConnectedObjectViewOnly(self):
        enterEvent(self, self.state1_openCompetition)
        self.request.user = self.user_state1_fullcoordinator

        self.assertTrue(self.check(self.visitor, 'view', ModelTestConnectedScope))
        # ModelTestConnectedScope has no getState so the visitor is treated as country-wide, which is view only
        self.assertFalse(self.check(self.visitor, 'change', ModelTestConnectedScope))

class Test_coordinatorFilterQueryset_eventCoordinator(TestCase):
    def setUp(self):
        connectedSetUp(self)
        appointEventCoordinator(self.user_notstaff, self.state1_openCompetition)

    def filterEvents(self, eventPermissionLevels):
        return coordinatorFilterQueryset(Event.objects.all(), self.user_notstaff, [], [], 'state__coordinator', False, 'state__country', eventPermissionLevels, 'eventcoordinator')

    def filterDivisions(self):
        return coordinatorFilterQueryset(Division.objects.all(), self.user_notstaff, [], [], 'state__coordinator', 'state', 'country', ['full'], 'state__event__eventcoordinator')

    def filterUsers(self, includeConnected):
        return coordinatorFilterQueryset(User.objects.all(), self.user_notstaff, [], [], 'homeState__coordinator', False, 'homeCountry', ['full'], False, includeConnected)

    def testEventScope(self):
        self.assertQuerySetEqual(self.filterEvents(['full']), [self.state1_openCompetition])

    def testEventScopeLevelNotIncluded(self):
        self.assertFalse(self.filterEvents(['viewall']).exists())

    def testStateScope(self):
        # Two events in the same state, which must not duplicate results
        appointEventCoordinator(self.user_notstaff, self.state1_openWorkshop)

        self.assertQuerySetEqual(self.filterDivisions(), [self.division1_state1, self.division3, self.division4, self.division5], ordered=False)

    def testStateScopeNoViewCountryWide(self):
        with patch.object(Division, 'stateCoordinatorViewCountryWide', False):
            self.assertQuerySetEqual(self.filterDivisions(), [self.division1_state1])

    def testConnectedScope(self):
        enterEvent(self, self.state1_openCompetition)

        self.assertQuerySetEqual(self.filterUsers(includeConnected=True), [self.visitor])
        self.assertFalse(self.filterUsers(includeConnected=False).exists())

class Test_coordinatorFilterQueryset_connected(TestCase):
    def setUp(self):
        connectedSetUp(self)

    def visitorIncluded(self, user, includeConnected=True):
        qs = coordinatorFilterQueryset(User.objects.all(), user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry', includeConnected=includeConnected)
        return self.visitor in qs

    def testStateCoordinator(self):
        enterEvent(self, self.state1_openCompetition)

        self.assertTrue(self.visitorIncluded(self.user_state1_fullcoordinator))
        self.assertFalse(self.visitorIncluded(self.user_state1_fullcoordinator, includeConnected=False))

    def testStateCoordinatorEventInOtherState(self):
        enterEvent(self, self.state2_openCompetition)

        self.assertFalse(self.visitorIncluded(self.user_state1_fullcoordinator))

    def testCountryWideCoordinatorOtherCountry(self):
        createCountry2(self)

        self.assertFalse(self.visitorIncluded(self.user_country2_countrywidecoordinator))

        enterEvent(self, self.country2_state1_openCompetition)

        self.assertTrue(self.visitorIncluded(self.user_country2_countrywidecoordinator))

class Test_getObjectCountry(TestCase):
    def testRaisesImproperlyConfiguredWhenObjectHasNoGetCountry(self):
        with self.assertRaises(ImproperlyConfigured):
            getObjectCountry(object())

def commonSetUp(self):
    createStates(self)
    createUsers(self)

    self.request = RequestObj()
    self.stateObj = ModelTestState(self.state1)
    self.stateCountryWidePermsObj = ModelTestStateCountryWidePermissions(self.state1)
    self.countryWideObj = ModelTestCountryWide(self.state1.country)

    self.email_user_countryWideCoordinator = 'user11@user.com'

    self.user_countryWideCoordinator = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email_user_countryWideCoordinator, password=self.password, homeState=self.state1)
    self.countryWideCoordinator = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user_countryWideCoordinator, state=None, permissionLevel='full')

def multiCountrySetUp(self):
    commonSetUp(self)
    createCountry2(self)
    self.country1 = self.state1.country

    self.country1State1Obj = ModelTestLevelPermissionsState(self.country1, self.state1)
    self.country1State2Obj = ModelTestLevelPermissionsState(self.country1, self.state2)
    self.country1BlankStateObj = ModelTestLevelPermissionsState(self.country1, None)
    self.country1NoStateObj = ModelTestLevelPermissions(self.country1)

    self.country2State1Obj = ModelTestLevelPermissionsState(self.country2, self.country2_state1)
    self.country2BlankStateObj = ModelTestLevelPermissionsState(self.country2, None)
    self.country2NoStateObj = ModelTestLevelPermissions(self.country2)

class Test_checkCoordinatorPermission(TestCase):
    def setUp(self):
        commonSetUp(self)

    def testDeniedNoUser(self):
        self.request.user = None

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    def testDeniedNotAuthenticated(self):
        self.request.user = AnonymousUser()

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    def testAllowedSuperuser(self):
        self.request.user = self.user_state1_super1

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    def testDeniedInactiveSuperuser(self):
        self.user_state1_super1.is_active = False
        self.request.user = self.user_state1_super1

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    def testDeniedNotStaffSuperuser(self):
        self.user_state1_super1.is_staff = False
        self.request.user = self.user_state1_super1

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testAllowedCountryWideFullCoordinator_statePermissions(self, mock_codename, mock_has_perms):
        self.request.user = self.user_countryWideCoordinator

        @classmethod
        def statePerms(cls, level):
            return ['change']
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedCountryWideFullCoordinator_statePermissions(self, mock_codename, mock_has_perms):
        self.request.user = self.user_countryWideCoordinator

        @classmethod
        def statePerms(cls, level):
            return ['view']
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testAllowedCountryWideFullCoordinator_countryWidePermissions(self, mock_codename, mock_has_perms):
        self.request.user = self.user_countryWideCoordinator

        @classmethod
        def statePerms(cls, level):
            return ['view']
        
        ModelTestStateCountryWidePermissions.stateCoordinatorPermissions = statePerms

        @classmethod
        def countryWidePerms(cls, level):
            return ['change']
        
        ModelTestStateCountryWidePermissions.countryWideCoordinatorPermissions = countryWidePerms

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestStateCountryWidePermissions, self.stateCountryWidePermsObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedCountryWideFullCoordinator_countryWidePermissions(self, mock_codename, mock_has_perms):
        self.request.user = self.user_countryWideCoordinator

        @classmethod
        def statePerms(cls, level):
            return ['view']
        
        ModelTestStateCountryWidePermissions.stateCoordinatorPermissions = statePerms

        @classmethod
        def countryWidePerms(cls, level):
            return ['view']
        
        ModelTestStateCountryWidePermissions.countryWideCoordinatorPermissions = countryWidePerms

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestStateCountryWidePermissions, self.stateCountryWidePermsObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testAllowedStateCoordinator(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return ['change']
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedStateCoordinator_wrongPerm(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return ['view']
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedStateCoordinator_wrongState(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state2_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return ['change']
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testAllowedStateCoordinator_NoneObj(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return []
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestState, None, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedStateCoordinator_noStateObjView(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return []

        ModelTestState.stateCoordinatorPermissions = statePerms
        self.stateObj.state = None

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'view'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testAllowedStateCoordinator_noStateObjViewStateViewCountryWide(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        # State coordinators need view in stateCoordinatorPermissions to view country-wide objects in their country
        @classmethod
        def statePerms(cls, level):
            return ['view']

        ModelTestCountryWideStateViewCountryWide.stateCoordinatorPermissions = statePerms
        self.stateObj.state = None

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestCountryWideStateViewCountryWide, self.stateObj, 'view'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedStateCoordinator_noStateObjChange(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return []
        
        ModelTestState.stateCoordinatorPermissions = statePerms
        self.stateObj.state = None

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedStateCoordinator_countryWideObjView(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return []

        ModelTestCountryWide.stateCoordinatorPermissions = statePerms

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestCountryWide, self.countryWideObj, 'view'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testAllowedStateCoordinator_countryWideObjViewStateViewCountryWide(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        # State coordinators need view in stateCoordinatorPermissions to view country-wide objects in their country
        @classmethod
        def statePerms(cls, level):
            return ['view']

        ModelTestCountryWideStateViewCountryWide.stateCoordinatorPermissions = statePerms

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestCountryWideStateViewCountryWide, self.countryWideObj, 'view'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedStateCoordinator_countryWideObjChange(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return []
        
        ModelTestCountryWide.stateCoordinatorPermissions = statePerms
        self.stateObj.state = None

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestCountryWide, self.countryWideObj, 'change'))

class Test_checkCoordinatorPermission_multiCountry(TestCase):
    def setUp(self):
        multiCountrySetUp(self)

        # Test models don't have Django permissions
        patcher = patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def assertPermission(self, expected, obj, permission, model=None):
        model = model or obj.__class__
        with self.subTest(model=model.__name__, country=obj and obj.country, state=getattr(obj, 'state', None), permission=permission):
            self.assertEqual(expected, checkCoordinatorPermission(self.request, model, obj, permission))

    def testCountryWideCoordinator_onlyOwnCountry(self):
        country1Objs = [self.country1State1Obj, self.country1State2Obj, self.country1BlankStateObj, self.country1NoStateObj]
        country2Objs = [self.country2State1Obj, self.country2BlankStateObj, self.country2NoStateObj]

        for user, allowedObjs, deniedObjs in [
            (self.user_countryWideCoordinator, country1Objs, country2Objs),
            (self.user_country2_countrywidecoordinator, country2Objs, country1Objs),
        ]:
            self.request.user = user
            for permission in ['view', 'change', 'delete']:
                for obj in allowedObjs:
                    self.assertPermission(True, obj, permission)
                for obj in deniedObjs:
                    self.assertPermission(False, obj, permission)

    def testAllowedCountryWideCoordinator_noneObjAdd(self):
        self.request.user = self.user_countryWideCoordinator

        self.assertPermission(True, None, 'add', model=ModelTestLevelPermissions)
        self.assertPermission(True, None, 'add', model=ModelTestLevelPermissionsState)

    def testDeniedCountryWideCoordinator_noneObjAddWrongLevel(self):
        self.countryWideCoordinator.permissionLevel = 'viewall'
        self.countryWideCoordinator.save()
        self.request.user = self.user_countryWideCoordinator

        # For models with a state the level is only enforced by the Django permission when obj is None, which is patched here
        self.assertPermission(False, None, 'add', model=ModelTestLevelPermissions)

    def testStateCoordinator_onlyOwnState(self):
        self.request.user = self.user_state1_fullcoordinator

        for permission in ['view', 'change', 'delete']:
            self.assertPermission(True, self.country1State1Obj, permission)
            self.assertPermission(False, self.country1State2Obj, permission)
            self.assertPermission(False, self.country2State1Obj, permission)

    def testStateCoordinator_viewCountryWideObjOnlyOwnCountry(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertPermission(True, self.country1BlankStateObj, 'view')
        self.assertPermission(True, self.country1NoStateObj, 'view')
        self.assertPermission(False, self.country2BlankStateObj, 'view')
        self.assertPermission(False, self.country2NoStateObj, 'view')

    def testDeniedStateCoordinator_viewCountryWideObjNotViewCountryWide(self):
        self.request.user = self.user_state1_fullcoordinator
        country1Objs = [
            ModelTestLevelPermissionsStateNoViewCountryWide(self.country1, None),
            ModelTestLevelPermissionsNoViewCountryWide(self.country1),
        ]

        for obj in country1Objs:
            self.assertPermission(False, obj, 'view')

        # Being a country-wide coordinator of a different country must not give access
        Coordinator.objects.create(country=self.country2, user=self.user_state1_fullcoordinator, state=None, permissionLevel='full', position='Position')

        for obj in country1Objs:
            self.assertPermission(False, obj, 'view')
        self.assertPermission(True, ModelTestLevelPermissionsStateNoViewCountryWide(self.country2, None), 'view')
        self.assertPermission(True, ModelTestLevelPermissionsNoViewCountryWide(self.country2), 'view')

    def testDeniedStateCoordinator_changeCountryWideObjOwnCountry(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertPermission(False, self.country1BlankStateObj, 'change')
        self.assertPermission(False, self.country1NoStateObj, 'change')

class Test_checkCoordinatorPermissionLevel(TestCase):
    def setUp(self):
        commonSetUp(self)

    def testDeniedNoUser(self):
        self.request.user = None

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedNotAuthenticated(self):
        self.request.user = AnonymousUser()

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testAllowedSuperuser(self):
        self.request.user = self.user_state1_super1

        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedInactiveSuperuser(self):
        self.user_state1_super1.is_active = False
        self.request.user = self.user_state1_super1

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedNotStaffSuperuser(self):
        self.user_state1_super1.is_staff = False
        self.request.user = self.user_state1_super1

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedNoneObj(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, None, ['full']))

    def testDeniedNoGetState(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.countryWideObj, ['full']))

    def testAllowedStateCoordinator(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedStateCoordinator_wrongLevel(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['other']))

    def testDeniedStateCoordinator_wrongState(self):
        self.request.user = self.user_state2_fullcoordinator

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedStateCoordinator_countryWideObj(self):
        self.request.user = self.user_state1_fullcoordinator

        self.stateObj.state = None

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testAllowedCountryWideCoordinator(self):
        self.request.user = self.user_countryWideCoordinator

        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedCountryWideCoordinator_wrongLevel(self):
        self.request.user = self.user_countryWideCoordinator

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['other']))

    def testAllowedCountryWideCoordinator_countryWideObj(self):
        self.request.user = self.user_countryWideCoordinator

        self.stateObj.state = None

        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

class Test_checkCoordinatorPermissionLevel_multiCountry(TestCase):
    def setUp(self):
        multiCountrySetUp(self)

    def testCountryWideCoordinator_onlyOwnCountry(self):
        self.request.user = self.user_countryWideCoordinator

        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.country1State1Obj, ['full']))
        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.country1BlankStateObj, ['full']))
        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.country2State1Obj, ['full']))
        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.country2BlankStateObj, ['full']))

    def testStateCoordinator_countryWideCoordinatorOtherCountry(self):
        # State coordinator of state 1 in country 1 and country-wide coordinator of country 2
        Coordinator.objects.create(country=self.country2, user=self.user_state1_fullcoordinator, state=None, permissionLevel='full', position='Position')
        self.request.user = self.user_state1_fullcoordinator

        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.country1State1Obj, ['full']))
        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.country2State1Obj, ['full']))
        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.country1State2Obj, ['full']))

class Test_getFilteringPermissionLevels(TestCase):
    def testStatePermissionsOneLevel(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['full']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            elif level in ['viewall', 'billingmanager']:
                return [
                    'view',
                ]
            return []
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestState, ['change'])
        self.assertEqual(['full'], statePermissionLevels)
        self.assertEqual(['full'], countryWideCoordinatorPermissionLevels)

    def testStatePermissionsTwoLevels(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['full']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            elif level in ['viewall', 'billingmanager']:
                return [
                    'view',
                ]
            return []
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestState, ['view', 'change'])
        self.assertEqual(['viewall', 'billingmanager', 'full', 'full'], statePermissionLevels)
        self.assertEqual(['viewall', 'billingmanager', 'full', 'full'], countryWideCoordinatorPermissionLevels)

    def testStatePermissionsOverride(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['full']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            elif level in ['viewall', 'billingmanager']:
                return [
                    'view',
                ]
            return []
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestState, ['view', 'change'], ['full'])
        self.assertEqual(['full'], statePermissionLevels)
        self.assertEqual(['full'], countryWideCoordinatorPermissionLevels)

    def testStatePermissionsEmptyOverride(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['full']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            elif level in ['viewall', 'billingmanager']:
                return [
                    'view',
                ]
            return []
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestState, ['view', 'change'], [])
        self.assertEqual([], statePermissionLevels)
        self.assertEqual([], countryWideCoordinatorPermissionLevels)

    def testCountryWidePermissions(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'view',
                    'change',
                ]
            return []
        
        ModelTestCountryWide.stateCoordinatorPermissions = statePerms

        @classmethod
        def countryWidePerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            return []
        
        ModelTestCountryWide.countryWideCoordinatorPermissions = countryWidePerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestCountryWide, ['add'])
        self.assertEqual([], statePermissionLevels)
        self.assertEqual(['billingmanager'], countryWideCoordinatorPermissionLevels)

    def testCountryWidePermissionsOverride(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'view',
                    'change',
                ]
            return []
        
        ModelTestCountryWide.stateCoordinatorPermissions = statePerms

        @classmethod
        def countryWidePerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            return []
        
        ModelTestCountryWide.countryWideCoordinatorPermissions = countryWidePerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestCountryWide, ['add'], ['full', 'level2'])
        self.assertEqual(['full', 'level2'], statePermissionLevels)
        self.assertEqual(['full', 'level2'], countryWideCoordinatorPermissionLevels)

    def testCountryWidePermissionsEmptyOverride(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'view',
                    'change',
                ]
            return []
        
        ModelTestCountryWide.stateCoordinatorPermissions = statePerms

        @classmethod
        def countryWidePerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            return []
        
        ModelTestCountryWide.countryWideCoordinatorPermissions = countryWidePerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestCountryWide, ['add'], [])
        self.assertEqual([], statePermissionLevels)
        self.assertEqual([], countryWideCoordinatorPermissionLevels)

class Test_coordinatorFilterQueryset(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)

        cls.baseQS = User.objects.all()

    def setUp(self):
        self.request = RequestObj()

    def testSuperuser(self):
        self.user_state1_super1.refresh_from_db()
        self.request.user = self.user_state1_super1
        
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry')

        self.assertEqual(self.baseQS, qs)

    def testCountryWideFull(self):
        self.coord_state1_fullcoordinator.state = None
        self.coord_state1_fullcoordinator.save()
        self.request.user = self.user_state1_fullcoordinator
        
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry')

        self.assertQuerySetEqual(self.baseQS, qs, ordered=False)

    def testCountryWideWronglevel(self):
        self.coord_state1_fullcoordinator.state = None
        self.coord_state1_fullcoordinator.save()
        self.request.user = self.user_state1_fullcoordinator
        
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['wrong'], ['wrong'], 'homeState__coordinator', False, 'homeCountry')

        self.assertFalse(qs.exists())

    def testNoUser(self):
        self.request.user = None

        self.assertRaises(PermissionDenied, lambda: coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry'))

    def testNotAuthenticated(self):
        self.request.user = AnonymousUser()

        self.assertRaises(PermissionDenied, lambda: coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry'))

    def testNoperms(self):
        self.request.user = self.user_notstaff
        self.user_notstaff.is_active = True
        self.user_notstaff.is_staff = True
        
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry')

        self.assertFalse(qs.exists())

    def testInactiveSuperuser(self):
        self.user_state1_super1.refresh_from_db()
        self.user_state1_super1.is_active = False
        self.request.user = self.user_state1_super1

        self.assertRaises(PermissionDenied, lambda: coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry'))

    def testNotStaffSuperuser(self):
        self.user_state1_super1.refresh_from_db()
        self.user_state1_super1.is_staff = False
        self.request.user = self.user_state1_super1

        self.assertRaises(PermissionDenied, lambda: coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry'))

    def testNoLookups(self):
        self.request.user = self.user_state1_fullcoordinator

        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], False, False, False)

        self.assertQuerySetEqual(self.baseQS, qs, ordered=False)

    def testStateLookupNoCountryLookup(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertRaises(ImproperlyConfigured, lambda: coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, False))

    def testCountryLookupOnly(self):
        self.request.user = self.user_state1_fullcoordinator
        
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], False, False, 'homeCountry')

        self.assertQuerySetEqual(self.baseQS, qs, ordered=False)

    def testNoStateLookups(self):
        self.request.user = self.user_state1_fullcoordinator
        
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], False, 'homeState', 'homeCountry')

        self.assertQuerySetEqual(self.baseQS.filter(homeState=None), qs, ordered=False)

    def testCoordinatorNoCountryWide(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertTrue(self.baseQS.filter(homeState=self.state2).exists())
        self.assertTrue(self.baseQS.filter(homeState=None).exists())
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry')

        self.assertEqual(7, qs.count())
        self.assertFalse(qs.filter(homeState=self.state2).exists())
        self.assertFalse(qs.filter(homeState=None).exists())

    def testCoordinatorCountryWide(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertTrue(self.baseQS.filter(homeState=self.state2).exists())
        self.assertTrue(self.baseQS.filter(homeState=None).exists())
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', 'homeState', 'homeCountry')

        self.assertEqual(8, qs.count())
        self.assertFalse(qs.filter(homeState=self.state2).exists())
        self.assertTrue(qs.filter(homeState=None).exists())

    def testCoordinatorMixedPermissions(self):
        createEvents(self)
        self.request.user = self.user_notstaff
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user_notstaff, state=self.state1, permissionLevel='eventmanager', position='Position')
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user_notstaff, state=self.state2, permissionLevel='schoolmanager', position='Position')

        baseqs = Event.objects.all()
        self.assertTrue(baseqs.filter(state=self.state2).exists())

        qs = coordinatorFilterQueryset(baseqs, self.request.user, ['eventmanager', 'viewall'], ['eventmanager', 'viewall'], 'state__coordinator', False, 'state__country')

        self.assertEqual(6, qs.count())
        self.assertFalse(qs.filter(state=self.state2).exists())

class Test_coordinatorFilterQueryset_multiCountry(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        createEvents(cls)
        createCountry2(cls)
        cls.country1 = cls.state1.country

        cls.state1Events = list(Event.objects.filter(state=cls.state1))
        cls.state2Events = list(Event.objects.filter(state=cls.state2))
        cls.country2Events = [cls.country2_state1_openCompetition, cls.country2_state1_openWorkshop]

        cls.country1BlankStateDivisions = [cls.division3, cls.division4, cls.division5]
        cls.country1Divisions = [cls.division1_state1, cls.division2_state2] + cls.country1BlankStateDivisions
        cls.country2Divisions = [cls.country2_division1_state1, cls.country2_division2]

    def createCoordinator(self, country, state, permissionLevel='full'):
        # user_notstaff has no other coordinators
        Coordinator.objects.create(country=country, user=self.user_notstaff, state=state, permissionLevel=permissionLevel, position='Position')

    # Unordered assertQuerySetEqual compares counts, so these also fail on duplicated rows

    def assertEventsVisible(self, user, expected, levels=['full']):
        qs = coordinatorFilterQueryset(Event.objects.all(), user, levels, levels, 'state__coordinator', False, 'state__country')
        self.assertQuerySetEqual(qs, expected, ordered=False)

    def assertDivisionsVisible(self, user, expected, levels=['full']):
        qs = coordinatorFilterQueryset(Division.objects.all(), user, levels, levels, 'state__coordinator', 'state', 'country')
        self.assertQuerySetEqual(qs, expected, ordered=False)

    def testCountryWideCoordinator_onlyOwnCountry(self):
        self.createCoordinator(self.country1, None)

        self.assertEventsVisible(self.user_notstaff, self.state1Events + self.state2Events)
        self.assertDivisionsVisible(self.user_notstaff, self.country1Divisions)

        self.assertEventsVisible(self.user_country2_countrywidecoordinator, self.country2Events)
        self.assertDivisionsVisible(self.user_country2_countrywidecoordinator, self.country2Divisions)

    def testStateCoordinator_onlyOwnState(self):
        self.assertEventsVisible(self.user_state1_fullcoordinator, self.state1Events)
        self.assertEventsVisible(self.user_state2_fullcoordinator, self.state2Events)

    def testStateCoordinator_nothingFromOtherCountry(self):
        self.assertEventsVisible(self.user_country2_state1_fullcoordinator, self.country2Events)
        self.assertDivisionsVisible(self.user_country2_state1_fullcoordinator, self.country2Divisions)

    def testTwoCountries_stateCoordinatorInBoth(self):
        self.createCoordinator(self.country1, self.state1)
        self.createCoordinator(self.country2, self.country2_state1)

        self.assertEventsVisible(self.user_notstaff, self.state1Events + self.country2Events)

    def testTwoCountries_countryWideCoordinatorInBoth(self):
        self.createCoordinator(self.country1, None)
        self.createCoordinator(self.country2, None)

        self.assertEventsVisible(self.user_notstaff, self.state1Events + self.state2Events + self.country2Events)

    def testTwoCountries_stateAndCountryWideCoordinator(self):
        self.createCoordinator(self.country1, self.state1)
        self.createCoordinator(self.country2, None)

        # Country-wide access in country 2 must not give access to state 2 in country 1
        self.assertEventsVisible(self.user_notstaff, self.state1Events + self.country2Events)

    def testWrongLevelInCountry(self):
        self.createCoordinator(self.country1, None, 'viewall')
        self.createCoordinator(self.country1, self.state1, 'viewall')
        self.createCoordinator(self.country2, None, 'full')

        self.assertEventsVisible(self.user_notstaff, self.country2Events)
        self.assertDivisionsVisible(self.user_notstaff, self.country2Divisions)

    def testBlankStateObjects_onlyVisibleInSameCountry(self):
        self.assertDivisionsVisible(self.user_state1_fullcoordinator, [self.division1_state1] + self.country1BlankStateDivisions)
        self.assertDivisionsVisible(self.user_country2_state1_fullcoordinator, [self.country2_division1_state1, self.country2_division2])

    def testNoDuplicates_twoCoordinatorsSameState(self):
        self.createCoordinator(self.country1, self.state1, 'full')
        self.createCoordinator(self.country1, self.state1, 'viewall')

        self.assertEventsVisible(self.user_notstaff, self.state1Events, levels=['full', 'viewall'])
        self.assertDivisionsVisible(self.user_notstaff, [self.division1_state1] + self.country1BlankStateDivisions, levels=['full', 'viewall'])

class ModelAdminTest:
    def __init__(self):
        pass

class Test_selectedFilterQueryset(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        createEvents(cls)
        cls.year2 = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2022, displayEventsOnWebsite=True)

        cls.baseQS = Event.objects.all()

    def setUp(self):
        ModelAdminTest.stateSelectedFilterLookup = None
        ModelAdminTest.yearSelectedFilterLookup = None

    def testNoLookups(self):
        self.user_state1_super1.currentlySelectedAdminState = self.state1
        self.user_state1_super1.currentlySelectedAdminYear = self.year2.year

        qs = selectedFilterQueryset(ModelAdminTest, self.baseQS, self.user_state1_super1)

        self.assertQuerySetEqual(self.baseQS, qs, ordered=False)

    def testNoSelection(self):
        ModelAdminTest.stateSelectedFilterLookup = 'state'
        ModelAdminTest.yearSelectedFilterLookup = 'year'

        qs = selectedFilterQueryset(ModelAdminTest, self.baseQS, self.user_state1_super1)

        self.assertQuerySetEqual(self.baseQS, qs, ordered=False)

    def testStateLookup(self):
        self.user_state1_super1.currentlySelectedAdminState = self.state1
        ModelAdminTest.stateSelectedFilterLookup = 'state'

        qs = selectedFilterQueryset(ModelAdminTest, self.baseQS, self.user_state1_super1)

        self.assertQuerySetEqual(Event.objects.filter(state=self.state1), qs, ordered=False)

    def testYearLookup(self):
        self.user_state1_super1.currentlySelectedAdminYear = self.year2.year
        ModelAdminTest.yearSelectedFilterLookup = 'year'

        qs = selectedFilterQueryset(ModelAdminTest, self.baseQS, self.user_state1_super1)

        self.assertFalse(qs.exists())

        self.user_state1_super1.currentlySelectedAdminYear = self.year.year
        qs = selectedFilterQueryset(ModelAdminTest, self.baseQS, self.user_state1_super1)
        self.assertQuerySetEqual(Event.objects.filter(year=self.year.year), qs, ordered=False)

class ModelAdminCountryTest:
    countryFilterLookup = 'state__country'

class Test_selectedCountryFilterQueryset(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        createEvents(cls)
        createCountry2(cls)

        cls.baseQS = Event.objects.all()

    def testNoSelection(self):
        qs = selectedCountryFilterQueryset(ModelAdminCountryTest, self.baseQS, self.user_state1_super1)

        self.assertQuerySetEqual(self.baseQS, qs, ordered=False)

    def testCountry1Selected(self):
        self.user_state1_super1.currentlySelectedAdminCountry = self.state1.country

        qs = selectedCountryFilterQueryset(ModelAdminCountryTest, self.baseQS, self.user_state1_super1)

        self.assertTrue(qs.exists())
        self.assertQuerySetEqual(Event.objects.filter(state__country=self.state1.country), qs, ordered=False)
        self.assertFalse(qs.filter(state__country=self.country2).exists())

    def testCountry2Selected(self):
        self.user_state1_super1.currentlySelectedAdminCountry = self.country2

        qs = selectedCountryFilterQueryset(ModelAdminCountryTest, self.baseQS, self.user_state1_super1)

        self.assertQuerySetEqual(Event.objects.filter(state__country=self.country2), qs, ordered=False)
        self.assertFalse(qs.filter(state__country=self.state1.country).exists())

    def testDoesNotApplyCoordinatorPermissions(self):
        # Only filters to the selected country, permissions filtering is applied separately
        self.user_state1_fullcoordinator.currentlySelectedAdminCountry = self.state1.country

        qs = selectedCountryFilterQueryset(ModelAdminCountryTest, self.baseQS, self.user_state1_fullcoordinator)

        self.assertTrue(qs.filter(state=self.state2).exists())
