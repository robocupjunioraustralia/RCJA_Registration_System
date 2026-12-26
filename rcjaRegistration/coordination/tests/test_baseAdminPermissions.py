from django.test import TestCase
from django.core.exceptions import ImproperlyConfigured

from common.baseTests import createStates, createUsers
from coordination.permissions import AdminPermissions
from users.models import User

class RequestObj:
    def __init__(self):
        pass

class Test_AdminPermissions_filterQueryset(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)

        cls.baseQS = User.objects.all()

    def setUp(self):
        self.request = RequestObj()

    def testNoCountryLookup(self):
        self.request.user = self.user_state1_fullcoordinator

        class AdminNoCountryLookup(AdminPermissions):
            statePermissionsFilterLookup = 'homeState__coordinator'

        self.assertRaises(ImproperlyConfigured, lambda: AdminNoCountryLookup.filterQueryset(self.baseQS, self.request, ['full'], ['full']))
