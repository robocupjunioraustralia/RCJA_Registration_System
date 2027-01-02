from common.baseTests import createStates
from django.core.management import call_command
from django.test import TestCase
from django.core.exceptions import ValidationError
from unittest.mock import patch, Mock

from users.models import User
from schools.models import School, SchoolAdministrator
from regions.models import Country, State, Region
from coordination.models import Coordinator
from events.models import Year

from users.forms import UserForm, UserSignupForm
from userquestions.models import Question, QuestionResponse
from io import StringIO

class TestUserManager(TestCase):
    def setUp(self):
        self.country = Country.objects.get(alphaCode='AUS')
        # Use create (instead of create_user) here beause not setting password and testing the user object and manager
        self.user1 = User.objects.create(adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email='test@test.com', homeCountry=self.country)

    def test_get_by_natural_key_exact(self):
        self.assertEqual(User.objects.get_by_natural_key('test@test.com'), self.user1)

    def test_get_by_natural_key_differentCase(self):
        self.assertEqual(User.objects.get_by_natural_key('TEST@test.com'), self.user1)

    def test_get_by_natural_key_DoesNotExist(self):
        self.assertRaises(User.DoesNotExist, lambda : User.objects.get_by_natural_key('not@test.com'))

    def test_create_user_requires_home_country(self):
        with self.assertRaisesMessage(ValueError, 'The home country must be set'):
            User.objects.create_user(email='missing@example.com', password='password')

    def test_create_superuser_requires_home_country(self):
        with self.assertRaisesMessage(ValueError, 'The home country must be set'):
            User.objects.create_superuser(email='missing@example.com', password='password')

    def test_create_user_rejects_empty_home_country(self):
        with self.assertRaisesMessage(ValueError, 'The home country must be set'):
            User.objects.create_user(email='missing@example.com', homeCountry='')

    def test_create_user_accepts_country_instance(self):
        user = User.objects.create_user(email='user@example.com', password='password', homeCountry=self.country)
        self.assertEqual(user.homeCountry, self.country)

    def test_create_user_accepts_country_id(self):
        user = User.objects.create_user(email='user@example.com', password='password', homeCountry_id=self.country.pk)
        self.assertEqual(user.homeCountry, self.country)

    def test_create_superuser_accepts_country_id(self):
        user = User.objects.create_superuser(email='super@example.com', password='password', homeCountry=self.country.pk)
        self.assertEqual(user.homeCountry, self.country)
        self.assertTrue(user.is_superuser)

    def test_create_user_rejects_both_country_values(self):
        with self.assertRaisesMessage(ValueError, 'Specify either homeCountry or homeCountry_id, not both'):
            User.objects.create_user(email='user@example.com', homeCountry=self.country, homeCountry_id=self.country.pk)

    def test_createsuperuser_command_accepts_country_id(self):
        call_command('createsuperuser', interactive=False, email='command@example.com', homeCountry=str(self.country.pk), stdout=StringIO())
        user = User.objects.get(email='command@example.com')
        self.assertEqual(user.homeCountry, self.country)
        self.assertTrue(user.is_superuser)

    @patch('django.contrib.auth.management.commands.createsuperuser.getpass.getpass', side_effect=['test-password', 'test-password'])
    @patch('builtins.input')
    def test_createsuperuser_command_prompts_for_country(self, mock_input, mock_password):
        mock_input.return_value = str(self.country.pk)
        stdin = Mock()
        stdin.isatty.return_value = True
        call_command('createsuperuser', interactive=True, email='prompt@example.com', stdin=stdin, stdout=StringIO())
        self.assertIn('Home country', mock_input.call_args.args[0])
        self.assertEqual(User.objects.get(email='prompt@example.com').homeCountry, self.country)

def unitTestsSetup(self):
    country = Country.objects.get(alphaCode='AUS')
    self.state1 = State.objects.create(country=country, typeCompetition=True, typeUserRegistration=True, name='Victoria', abbreviation='VIC')
    self.region1 = Region.objects.create(country=country, name='Region 1')

    # Use create (instead of create_user) here beause not setting password and testing the user object and manager
    self.user1 = User.objects.create(adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email='test@test.com', first_name="First", last_name="Last", homeCountry=country, homeState=self.state1)
    self.school1 = School.objects.create(country=country, name='School 1', state=self.state1, region=self.region1)

class TestUserModelMethods(TestCase):
    def setUp(self):
        unitTestsSetup(self)

    def test_getState(self):
        self.assertEqual(self.user1.getState(), self.state1)

    def test_getCountry(self):
        self.assertEqual(self.user1.getCountry(), self.user1.homeCountry)

    def test_clean_differentEmail(self):
        user2 = User(email='not@test.com')
        try:
            user2.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def test_clean_sameEmail(self):
        user2 = User(email='test@test.com')
        self.assertRaises(ValidationError, user2.clean)

    def test_clean_emailDifferentCase(self):
        user2 = User(email='TEST@test.com')
        self.assertRaises(ValidationError, user2.clean)
    
    def test_setPassword(self):
        user2 = User(email='TEST@test.com', forcePasswordChange=True)
        self.assertEqual(user2.forcePasswordChange, True)

        user2.set_password('pass')

        self.assertEqual(user2.forcePasswordChange, False)

    def test_setCurrentlySelectedSchool_schoolAdminExists(self):
        self.assertEqual(self.user1.currentlySelectedSchool, None)
        SchoolAdministrator.objects.create(school=self.school1, user=self.user1)
        self.assertEqual(self.user1.currentlySelectedSchool, self.school1)

    def test_setCurrentlySelectedSchool_schoolAdminDoesNotExist(self):
        self.user1.currentlySelectedSchool = self.school1
        self.assertEqual(self.user1.currentlySelectedSchool, self.school1)

        self.user1.setCurrentlySelectedSchool()
        self.assertEqual(self.user1.currentlySelectedSchool, None)

    def test_fullname_or_email_namePresent(self):
        self.assertEqual(self.user1.fullname_or_email(), "First Last")

    def test_fullname_or_email_nameNotPresent(self):
        user2 = User(email='not@test.com')
        self.assertEqual(user2.fullname_or_email(), "not@test.com")

    def test_str_namePresent(self):
        self.assertEqual(str(self.user1), "First Last (test@test.com)")

    def test_str_nameNotPresent(self):
        user2 = User(email='not@test.com')
        self.assertEqual(str(user2), "not@test.com")

    def test_adminViewableStates_notStaff(self):
        self.assertFalse(self.user1.adminViewableStates().exists())

    def test_adminViewableStates_superUser(self):
        self.user1.is_superuser = True
        self.user1.save()

        qs = self.user1.adminViewableStates()
        self.assertTrue(qs.exists())
        self.assertQuerySetEqual(qs, State.objects.all(), ordered=False)

    def test_adminViewableStates_coordinator(self):
        self.state2 = State.objects.create(country=self.state1.country, typeCompetition=True, typeUserRegistration=True, name='State 2', abbreviation='ST2', typeWebsite=True)
        Coordinator.objects.create(country=self.state1.country, user=self.user1, state=self.state1, permissionLevel='full', position='Position')

        qs = self.user1.adminViewableStates()
        self.assertTrue(qs.exists())
        self.assertQuerySetEqual(qs, State.objects.filter(id=self.state1.id), ordered=False)

    def setUpSelectedCountryStates(self):
        self.country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.country2State = State.objects.create(country=self.country2, name='NZ State', abbreviation='NZS')
        self.user1.is_superuser = True
        self.user1.save()

    def test_adminViewableStates_noSelectedCountry(self):
        self.setUpSelectedCountryStates()

        self.assertQuerySetEqual(self.user1.adminViewableStates(), State.objects.all(), ordered=False)

    def test_adminViewableStates_filteredToSelectedCountry1(self):
        self.setUpSelectedCountryStates()
        self.user1.currentlySelectedAdminCountry = self.state1.country
        self.user1.save(update_fields=['currentlySelectedAdminCountry'])

        self.assertQuerySetEqual(self.user1.adminViewableStates(), State.objects.filter(country=self.state1.country), ordered=False)

    def test_adminViewableStates_filteredToSelectedCountry2(self):
        self.setUpSelectedCountryStates()
        self.user1.currentlySelectedAdminCountry = self.country2
        self.user1.save(update_fields=['currentlySelectedAdminCountry'])

        self.assertQuerySetEqual(self.user1.adminViewableStates(), State.objects.filter(id=self.country2State.id), ordered=False)

    def test_adminViewableCountries_notStaff(self):
        self.assertFalse(self.user1.adminViewableCountries().exists())

    def test_adminViewableCountries_superUser(self):
        Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.user1.is_superuser = True
        self.user1.save()

        qs = self.user1.adminViewableCountries()
        self.assertTrue(qs.exists())
        self.assertQuerySetEqual(qs, Country.objects.all(), ordered=False)

    def test_adminViewableCountries_coordinator(self):
        Country.objects.create(name='New Zealand', alphaCode='NZL')
        Coordinator.objects.create(country=self.state1.country, user=self.user1, state=self.state1, permissionLevel='viewall', position='Position')

        qs = self.user1.adminViewableCountries()
        self.assertQuerySetEqual(qs, Country.objects.filter(id=self.state1.country.id), ordered=False)

    def test_adminViewableCountries_countryWideCoordinator(self):
        Country.objects.create(name='New Zealand', alphaCode='NZL')
        Coordinator.objects.create(country=self.state1.country, user=self.user1, state=None, permissionLevel='full', position='Position')

        qs = self.user1.adminViewableCountries()
        self.assertQuerySetEqual(qs, Country.objects.filter(id=self.state1.country.id), ordered=False)

    def test_adminViewableCountries_multipleCountries(self):
        country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        state2 = State.objects.create(country=country2, name='NZ State', abbreviation='NZS')
        Coordinator.objects.create(country=self.state1.country, user=self.user1, state=self.state1, permissionLevel='full', position='Position')
        Coordinator.objects.create(country=country2, user=self.user1, state=state2, permissionLevel='full', position='Position')

        qs = self.user1.adminViewableCountries()
        self.assertQuerySetEqual(qs, Country.objects.filter(id__in=[self.state1.country.id, country2.id]), ordered=False)

    def test_adminViewableCountries_notFilteredBySelectedCountry(self):
        # All viewable countries must remain listed so the user can change the selected country
        country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.user1.is_superuser = True
        self.user1.save()
        self.user1.currentlySelectedAdminCountry = country2
        self.user1.save(update_fields=['currentlySelectedAdminCountry'])

        qs = self.user1.adminViewableCountries()
        self.assertQuerySetEqual(qs, Country.objects.all(), ordered=False)

    def setUpYears(self):
        self.country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        Year.objects.create(country=self.state1.country, year=2025)
        Year.objects.create(country=self.state1.country, year=2026)
        Year.objects.create(country=self.country2, year=2026)
        Year.objects.create(country=self.country2, year=2027)

    def expectedYears(self, years):
        return sorted(set(years.values_list('year', flat=True)), reverse=True)

    def test_adminViewableYears_notStaff(self):
        self.setUpYears()

        self.assertEqual(list(self.user1.adminViewableYears()), [])

    def test_adminViewableYears_superUser(self):
        self.setUpYears()
        self.user1.is_superuser = True
        self.user1.save()

        self.assertEqual(list(self.user1.adminViewableYears()), self.expectedYears(Year.objects.all()))

    def test_adminViewableYears_coordinator(self):
        self.setUpYears()
        Coordinator.objects.create(country=self.state1.country, user=self.user1, state=self.state1, permissionLevel='viewall', position='Position')

        self.assertEqual(list(self.user1.adminViewableYears()), self.expectedYears(Year.objects.filter(country=self.state1.country)))

    def test_adminViewableYears_filteredToSelectedCountry(self):
        self.setUpYears()
        self.user1.is_superuser = True
        self.user1.save()
        self.user1.currentlySelectedAdminCountry = self.country2
        self.user1.save(update_fields=['currentlySelectedAdminCountry'])

        self.assertEqual(list(self.user1.adminViewableYears()), [2027, 2026])

class TestMissingRequiredQuestionResponses(TestCase):
    def setUp(self):
        unitTestsSetup(self)

    def createQuestion(self, shortTitle):
        return Question.objects.create(
            country=self.user1.homeCountry,
            shortTitle=shortTitle,
            questionText=shortTitle,
            required=True,
        )

    def test_noQuestions_returnsFalse(self):
        self.assertFalse(self.user1.missingRequiredQuestionResponses(self.user1.homeCountry))

    def test_requiredQuestionWithoutResponse_returnsTrue(self):
        self.createQuestion('required')

        self.assertTrue(self.user1.missingRequiredQuestionResponses(self.user1.homeCountry))

    def test_oneOfTwoRequiredQuestionsHasResponse_returnsTrue(self):
        answeredQuestion = self.createQuestion('answered')
        self.createQuestion('missing')
        QuestionResponse.objects.create(user=self.user1, question=answeredQuestion, response=True)

        self.assertTrue(self.user1.missingRequiredQuestionResponses(self.user1.homeCountry))

    def test_requiredQuestionWithFalseResponse_returnsTrue(self):
        question = self.createQuestion('required')
        QuestionResponse.objects.create(user=self.user1, question=question, response=False)

        self.assertTrue(self.user1.missingRequiredQuestionResponses(self.user1.homeCountry))

    def test_twoRequiredQuestionsWithResponses_returnsFalse(self):
        for shortTitle in ['first', 'second']:
            question = self.createQuestion(shortTitle)
            QuestionResponse.objects.create(user=self.user1, question=question, response=True)

        self.assertFalse(self.user1.missingRequiredQuestionResponses(self.user1.homeCountry))


class TestUpdateUserPermissions(TestCase):
    def setUp(self):
        unitTestsSetup(self)

    def testNotStaff(self):
        self.user1.is_staff = True
        self.assertTrue(self.user1.is_staff)

        self.user1.updateUserPermissions()

        self.assertFalse(self.user1.is_staff)

    def testStaffSuperuser(self):
        self.user1.is_superuser = True
        self.assertFalse(self.user1.is_staff)

        self.user1.updateUserPermissions()

        self.assertTrue(self.user1.is_staff)

    def testStaffCoordinator(self):
        self.assertFalse(self.user1.is_staff)
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Position') # Calls update user permissions

        self.assertTrue(self.user1.is_staff)

    def testNotCoordiantorNoPermissions(self):
        self.assertFalse(self.user1.user_permissions.exists())
        self.user1.updateUserPermissions()

        self.assertFalse(self.user1.user_permissions.exists())

    def testCoordiantorPermissions(self):
        self.assertFalse(self.user1.user_permissions.exists())
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Position') # Calls update user permissions

        self.assertTrue(self.user1.user_permissions.exists())

    def testCoordinatorRemovedClearsPermisisons(self):
        self.coord1 = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Position') # Calls update user permissions

        self.assertTrue(self.user1.user_permissions.exists())
        self.assertTrue(self.user1.is_staff)

        self.coord1.delete()

        self.assertFalse(self.user1.user_permissions.exists())
        self.assertFalse(self.user1.is_staff)

    def testCorrectPermissionsAddedFullState(self):
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Position') # Calls update user permissions

        self.assertTrue(self.user1.user_permissions.filter(codename__contains='view').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='add').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='change').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='delete').exists())

    def testCorrectPermissionsAddedViewallState(self):
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='viewall', position='Position') # Calls update user permissions

        self.assertTrue(self.user1.user_permissions.filter(codename__contains='view').exists())
        self.assertFalse(self.user1.user_permissions.filter(codename__contains='add').exists())
        self.assertFalse(self.user1.user_permissions.filter(codename__contains='change').exists())
        self.assertFalse(self.user1.user_permissions.filter(codename__contains='delete').exists())

    def testCorrectPermissionsAddedFullCountryWide(self):
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=None, permissionLevel='full', position='Position') # Calls update user permissions

        self.assertTrue(self.user1.user_permissions.filter(codename__contains='view').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='add').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='change').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='delete').exists())

    def testCorrectPermissionsAddedViewallCountryWide(self):
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=None, permissionLevel='viewall', position='Position') # Calls update user permissions

        self.assertTrue(self.user1.user_permissions.filter(codename__contains='view').exists())
        self.assertFalse(self.user1.user_permissions.filter(codename__contains='add').exists())
        self.assertFalse(self.user1.user_permissions.filter(codename__contains='change').exists())
        self.assertFalse(self.user1.user_permissions.filter(codename__contains='delete').exists())

    def testCorrectPermissionsAddedBillingmanager(self):
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='billingmanager', position='Position') # Calls update user permissions

        self.assertTrue(self.user1.user_permissions.filter(codename__contains='school').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='schooladministrator').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='campus').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='invoice').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='event').exists())

    def testCorrectPermissionsAddedSchoolmanager(self):
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='schoolmanager', position='Position') # Calls update user permissions

        self.assertTrue(self.user1.user_permissions.filter(codename__contains='school').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='schooladministrator').exists())
        self.assertTrue(self.user1.user_permissions.filter(codename__contains='campus').exists())
        self.assertFalse(self.user1.user_permissions.filter(codename__contains='invoice').exists())
        self.assertFalse(self.user1.user_permissions.filter(codename__contains='event').exists())

class TestUserForm(TestCase):
    validPayload = {
        'first_name': 'First',
        'last_name': 'Last',
        'email': 'not@test.com',
        'mobileNumber': '12345',
        'homeState': 0,
        'homeRegion': 0,
    }

    def setUp(self):
        unitTestsSetup(self)
        self.validPayload['homeState'] = self.state1.id
        self.validPayload['homeRegion'] = self.region1.id

    def createForm(self, data):
        return UserForm(data=data, instance=User(homeCountry=self.state1.country))

    def testValid(self):
        form = self.createForm(self.validPayload)

        self.assertTrue(form.is_valid())

    def testFieldsRequired(self):
        form = self.createForm({})

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["first_name"], ["This field is required."])
        self.assertEqual(form.errors["last_name"], ["This field is required."])
        self.assertEqual(form.errors["email"], ["This field is required."])
        self.assertEqual(form.errors["mobileNumber"], ["This field is required."])
        self.assertEqual(form.errors["homeState"], ["This field is required."])
        self.assertEqual(form.errors["homeRegion"], ["This field is required."])

    def testEmailExists(self):
        payload = self.validPayload.copy()
        payload['email'] = 'test@test.com'
        form = self.createForm(payload)

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["email"], ["User with this email address already exists."])

    def testEmailDifferentCaseExists(self):
        payload = self.validPayload.copy()
        payload['email'] = 'TEST@test.com'
        form = self.createForm(payload)

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["email"], ["User with this email address already exists."])

    def test_first_name_illegalCharacter(self):
        payload = self.validPayload.copy()
        payload['first_name'] = 'First$'
        form = self.createForm(payload)

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["first_name"], ["Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_ and space."])

    def test_last_name_illegalCharacter(self):
        payload = self.validPayload.copy()
        payload['last_name'] = 'Last$'
        form = self.createForm(payload)

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["last_name"], ["Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_ and space."])

    def test_mobileNumber_illegalCharacter(self):
        payload = self.validPayload.copy()
        payload['mobileNumber'] = '12345^'
        form = self.createForm(payload)

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["mobileNumber"], ["Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_()+ and space."])

    def test_invalidRegion(self):
        self.extraState = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name='Extra State', abbreviation='ext')
        self.extraRegion = Region.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Extra Region', state=self.extraState)

        payload = self.validPayload.copy()
        payload['homeRegion'] = self.extraRegion
        form = self.createForm(payload)

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["homeRegion"], ["Region not valid for selected state"])

class TestUserSignupForm(TestUserForm):
    validPayload = {
        'first_name': 'First',
        'last_name': 'Last',
        'email': 'not@test.com',
        'mobileNumber': '12345',
        'homeState': 0,
        'homeRegion': 0,
        'password': 'pass',
        'passwordConfirm': 'pass',
    }

    def createForm(self, data):
        return UserSignupForm(data=data, country=self.state1.country)

    def testPasswordRequired(self):
        payload = self.validPayload.copy()
        del payload['password']
        del payload['passwordConfirm']
        form = self.createForm(payload)

        self.assertFalse(form.is_valid())
        self.assertEqual(form.non_field_errors(), ["Password must not be blank"])

    def testPasswordNotSame(self):
        payload = self.validPayload.copy()
        payload['passwordConfirm'] = 'pass2'
        form = self.createForm(payload)

        self.assertFalse(form.is_valid())
        self.assertEqual(form.non_field_errors(), ["Passwords do not match"])

    @patch('users.forms.validate_password', side_effect = Mock(side_effect=ValidationError('Password too short')))
    def testPasswordNotValid(self, mocked_validate_password):
        form = self.createForm(self.validPayload)

        self.assertFalse(form.is_valid())
        self.assertEqual(form.non_field_errors(), ["Password too short"])

class TestUserRegionFieldClean(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)

    def testNoStateNoRegionValid(self):
        user = User(
            email='test@test.com',
            homeState=None,
            homeRegion=None,
        )

        try:
            user.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testStateNoRegionValid(self):
        user = User(
            email='test@test.com',
            homeState=self.state1,
            homeRegion=None,
        )

        try:
            user.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testNoStateCountryWideRegionValid(self):
        user = User(
            email='test@test.com',
            homeState=None,
            homeRegion=self.region1,
        )

        try:
            user.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testStateCountryWideRegionValid(self):
        user = User(
            email='test@test.com',
            homeState=self.state1,
            homeRegion=self.region1,
        )

        try:
            user.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testCorrectStateRegionValid(self):
        user = User(
            email='test@test.com',
            homeState=self.state1,
            homeRegion=self.region2_state1,
        )

        try:
            user.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testIncorrectStateRegionInvalid(self):
        user = User(
            email='test@test.com',
            homeState=self.state2,
            homeRegion=self.region2_state1,
        )

        self.assertRaises(ValidationError, user.clean)

    def testNoStateRegionInvalid(self):
        user = User(
            email='test@test.com',
            homeState=None,
            homeRegion=self.region2_state1,
        )

        self.assertRaises(ValidationError, user.clean)

    def testStateRegionAndCountryMismatch(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        otherState = State.objects.create(country=otherCountry, name='Auckland', abbreviation='AKL')
        otherRegion = Region.objects.create(country=otherCountry, state=otherState, name='Auckland Region')
        user = User(email='other-country@test.com', homeCountry=otherCountry, homeState=self.state1, homeRegion=otherRegion)
        self.assertRaises(ValidationError, user.clean)
