from regions.models import Country
from django.test import TestCase
from unittest.mock import patch
from common.baseTests import createStates, createUsers, createEvents, createCountry2
from coordination.permissions import coordinatorFilterQueryset, selectedCountryFilterQueryset, selectedFilterQueryset, checkCoordinatorPermission, checkCoordinatorPermissionLevel, getFilteringPermissionLevels
from coordination.permissions.utils import getObjectCountry
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ImproperlyConfigured

from users.models import User
from coordination.models import Coordinator
from events.models import Division, Event, Year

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
