from regions.models import Country
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, modify_settings
from django.urls import reverse
from django.test import Client
from django.http import HttpRequest
from django.core.exceptions import ValidationError

from regions.models import State, Region
from users.models import User
from coordination.models import Coordinator

import datetime

def commonSetUp(self):
    self.user1 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email1, password=self.password)
    self.user2 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email2, password=self.password)
    self.user3 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email3, password=self.password)
    self.usersuper = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.emailsuper, password=self.password, is_staff=True, is_superuser=True)

    self.state1 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name='Victoria', abbreviation='VIC')
    self.state2 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name='South Australia', abbreviation='SA')

class TestStateClean(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    emailsuper = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        commonSetUp(self)

    def testValid(self):
        state2 = State(
            country=self.state1.country,
            name='New South Wales',
            abbreviation='NSW',
        )

        try:
            state2.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')


    def testNameCaseInsensitive(self):
        state2 = State(
            country=self.state1.country,
            name='VicToria',
            abbreviation='VIC1',
        )
        self.assertRaises(ValidationError, state2.validate_constraints)

    def testAbbreviationCaseInsensitive(self):
        state2 = State(
            country=self.state1.country,
            name='Thing',
            abbreviation='vic',
        )
        self.assertRaises(ValidationError, state2.validate_constraints)

class TestRegionClean(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    emailsuper = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        commonSetUp(self)

    def testStateMustMatchRegionCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        otherState = State.objects.create(country=otherCountry, name='Auckland', abbreviation='AKL')
        region = Region(country=self.state1.country, state=otherState, name='Invalid region')
        self.assertRaises(ValidationError, region.full_clean)

    def testNullStateRemainsValid(self):
        region = Region(country=self.state1.country, state=None, name='Country region')
        self.assertEqual(region.full_clean(), None)

    def testRegionCountryCannotChangeWithSchool(self):
        from schools.models import School
        region = Region.objects.create(country=self.state1.country, state=self.state1, name='Existing region')
        School.objects.create(country=self.state1.country, state=self.state1, region=region, name='Existing school')
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        region.country = otherCountry
        self.assertRaises(ValidationError, region.full_clean)

class TestStateMethods(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    emailsuper = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        commonSetUp(self)

    def testGetState(self):
        self.assertEqual(self.state1, self.state1.getState())

    def testGetCountry(self):
        self.assertEqual(self.state1.getCountry(), self.state1.country)

    def testBankDetailsLines_singleColon(self):
        self.state1.bankDetails = 'BSB: 111222\r\nAccount: 333444'
        self.assertEqual(self.state1.bankDetailsLines(), [('BSB:', '111222'), ('Account:', '333444')])

    def testBankDetailsLines_noColon(self):
        self.state1.bankDetails = 'Bank details\n  Pay online  '
        self.assertEqual(self.state1.bankDetailsLines(), [('Bank details', ''), ('Pay online', '')])

    def testBankDetailsLines_multipleColons(self):
        self.state1.bankDetails = 'Reference: payment: 123'
        self.assertEqual(self.state1.bankDetailsLines(), [('Reference:', 'payment: 123')])

    def testBankDetailsLines_blank(self):
        for details in ('', '\n  \n\t'):
            with self.subTest(details=details):
                self.state1.bankDetails = details
                self.assertEqual(self.state1.bankDetailsLines(), [])
        self.state1.bankDetails = 'BSB: 111222\n\n  \nAccount: 333444'
        self.assertEqual(self.state1.bankDetailsLines(), [('BSB:', '111222'), ('Account:', '333444')])

    def testStr(self):
        self.assertEqual('Victoria', str(self.state1))

    def testSave_abbreviation(self):
        state2 = State(
            country=self.state1.country,
            name='New South Wales',
            abbreviation='nsw',
        )

        self.assertEqual('nsw', state2.abbreviation)
        state2.save()
        self.assertEqual('NSW', state2.abbreviation)
