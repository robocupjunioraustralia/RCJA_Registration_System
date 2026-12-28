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
from events.models import Event, Year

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

class ModelTestStateGlobalPermissions(BaseModelTest):
    def __init__(self, state):
        super().__init__(state.country)
        self.state = state

    def getState(self):
        return self.state

class ModelTestGlobal(BaseModelTest):
    pass

class ModelTestGlobalStateViewGlobal(BaseModelTest):
    stateCoordinatorViewCountryWide = True

class Test_getObjectCountry(TestCase):
    def testRaisesImproperlyConfiguredWhenObjectHasNoGetCountry(self):
        with self.assertRaises(ImproperlyConfigured):
            getObjectCountry(object())

def commonSetUp(self):
    createStates(self)
    createUsers(self)

    self.request = RequestObj()
    self.stateObj = ModelTestState(self.state1)
    self.stateGlobalPermsObj = ModelTestStateGlobalPermissions(self.state1)
    self.globalObj = ModelTestGlobal(self.state1.country)

    self.email_user_globalCoordinator = 'user11@user.com'

    self.user_globalCoordinator = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email_user_globalCoordinator, password=self.password, homeState=self.state1)
    self.globalCoordinator = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user_globalCoordinator, state=None, permissionLevel='full')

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
    def testAllowedGlobalFullCoordinator_statePermissions(self, mock_codename, mock_has_perms):
        self.request.user = self.user_globalCoordinator

        @classmethod
        def statePerms(cls, level):
            return ['change']
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedGlobalFullCoordinator_statePermissions(self, mock_codename, mock_has_perms):
        self.request.user = self.user_globalCoordinator

        @classmethod
        def statePerms(cls, level):
            return ['view']
        
        ModelTestState.stateCoordinatorPermissions = statePerms

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestState, self.stateObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testAllowedGlobalFullCoordinator_globalPermissions(self, mock_codename, mock_has_perms):
        self.request.user = self.user_globalCoordinator

        @classmethod
        def statePerms(cls, level):
            return ['view']
        
        ModelTestStateGlobalPermissions.stateCoordinatorPermissions = statePerms

        @classmethod
        def countryWidePerms(cls, level):
            return ['change']
        
        ModelTestStateGlobalPermissions.countryWideCoordinatorPermissions = countryWidePerms

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestStateGlobalPermissions, self.stateGlobalPermsObj, 'change'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedGlobalFullCoordinator_globalPermissions(self, mock_codename, mock_has_perms):
        self.request.user = self.user_globalCoordinator

        @classmethod
        def statePerms(cls, level):
            return ['view']
        
        ModelTestStateGlobalPermissions.stateCoordinatorPermissions = statePerms

        @classmethod
        def countryWidePerms(cls, level):
            return ['view']
        
        ModelTestStateGlobalPermissions.countryWideCoordinatorPermissions = countryWidePerms

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestStateGlobalPermissions, self.stateGlobalPermsObj, 'change'))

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
    def testAllowedStateCoordinator_noStateObjViewStateViewGlobal(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        # State coordinators need view in stateCoordinatorPermissions to view country-wide objects in their country
        @classmethod
        def statePerms(cls, level):
            return ['view']

        ModelTestGlobalStateViewGlobal.stateCoordinatorPermissions = statePerms
        self.stateObj.state = None

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestGlobalStateViewGlobal, self.stateObj, 'view'))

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
    def testDeniedStateCoordinator_globalObjView(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return []

        ModelTestGlobal.stateCoordinatorPermissions = statePerms

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestGlobal, self.globalObj, 'view'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testAllowedStateCoordinator_globalObjViewStateViewGlobal(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        # State coordinators need view in stateCoordinatorPermissions to view country-wide objects in their country
        @classmethod
        def statePerms(cls, level):
            return ['view']

        ModelTestGlobalStateViewGlobal.stateCoordinatorPermissions = statePerms

        self.assertTrue(checkCoordinatorPermission(self.request, ModelTestGlobalStateViewGlobal, self.globalObj, 'view'))

    @patch('django.contrib.auth.get_permission_codename', return_value='')
    @patch('django.contrib.auth.models.PermissionsMixin.has_perm', return_value=True)
    def testDeniedStateCoordinator_globalObjChange(self, mock_codename, mock_has_perms):
        self.request.user = self.user_state1_fullcoordinator

        @classmethod
        def statePerms(cls, level):
            return []
        
        ModelTestGlobal.stateCoordinatorPermissions = statePerms
        self.stateObj.state = None

        self.assertFalse(checkCoordinatorPermission(self.request, ModelTestGlobal, self.globalObj, 'change'))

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

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.globalObj, ['full']))

    def testAllowedStateCoordinator(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedStateCoordinator_wrongLevel(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['other']))

    def testDeniedStateCoordinator_wrongState(self):
        self.request.user = self.user_state2_fullcoordinator

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedStateCoordinator_globalObj(self):
        self.request.user = self.user_state1_fullcoordinator

        self.stateObj.state = None

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testAllowedGlobalCoordinator(self):
        self.request.user = self.user_globalCoordinator

        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

    def testDeniedGlobalCoordinator_wrongLevel(self):
        self.request.user = self.user_globalCoordinator

        self.assertFalse(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['other']))

    def testAllowedGlobalCoordinator_globalObj(self):
        self.request.user = self.user_globalCoordinator

        self.stateObj.state = None

        self.assertTrue(checkCoordinatorPermissionLevel(self.request, self.stateObj, ['full']))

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

    def testGlobalPermissions(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'view',
                    'change',
                ]
            return []
        
        ModelTestGlobal.stateCoordinatorPermissions = statePerms

        @classmethod
        def globalPerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            return []
        
        ModelTestGlobal.countryWideCoordinatorPermissions = globalPerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestGlobal, ['add'])
        self.assertEqual([], statePermissionLevels)
        self.assertEqual(['billingmanager'], countryWideCoordinatorPermissionLevels)

    def testGlobalPermissionsOverride(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'view',
                    'change',
                ]
            return []
        
        ModelTestGlobal.stateCoordinatorPermissions = statePerms

        @classmethod
        def globalPerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            return []
        
        ModelTestGlobal.countryWideCoordinatorPermissions = globalPerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestGlobal, ['add'], ['full', 'level2'])
        self.assertEqual(['full', 'level2'], statePermissionLevels)
        self.assertEqual(['full', 'level2'], countryWideCoordinatorPermissionLevels)

    def testGlobalPermissionsEmptyOverride(self):
        @classmethod
        def statePerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'view',
                    'change',
                ]
            return []
        
        ModelTestGlobal.stateCoordinatorPermissions = statePerms

        @classmethod
        def globalPerms(cls, level):
            if level in ['billingmanager']:
                return [
                    'add',
                    'view',
                    'change',
                    'delete'
                ]
            return []
        
        ModelTestGlobal.countryWideCoordinatorPermissions = globalPerms

        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(ModelTestGlobal, ['add'], [])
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

    def testGlobalFull(self):
        self.coord_state1_fullcoordinator.state = None
        self.coord_state1_fullcoordinator.save()
        self.request.user = self.user_state1_fullcoordinator
        
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry')

        self.assertQuerySetEqual(self.baseQS, qs, ordered=False)

    def testGlobalWronglevel(self):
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

    def testCoordinatorNoGlobals(self):
        self.request.user = self.user_state1_fullcoordinator

        self.assertTrue(self.baseQS.filter(homeState=self.state2).exists())
        self.assertTrue(self.baseQS.filter(homeState=None).exists())
        qs = coordinatorFilterQueryset(self.baseQS, self.request.user, ['full'], ['full'], 'homeState__coordinator', False, 'homeCountry')

        self.assertEqual(7, qs.count())
        self.assertFalse(qs.filter(homeState=self.state2).exists())
        self.assertFalse(qs.filter(homeState=None).exists())

    def testCoordinatorGlobals(self):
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
