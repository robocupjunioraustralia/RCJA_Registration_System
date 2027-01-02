from common.baseTests import createStates
from django.test import TestCase
from django.core.exceptions import ValidationError

from regions.models import Country
from regions.utils import SITE_DETAILS_DEFAULTS
from schools.models import School

class TestSchoolNameExistsMessage(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.country = Country.objects.create(name='New Zealand', alphaCode='NZL')
        School.objects.create(name='School 1', country=cls.country)

    def assertSupportEmail(self, supportEmail):
        # Different case because the constraint is case insensitive
        school = School(name='school 1', country=Country.objects.get(pk=self.country.pk))
        with self.assertRaises(ValidationError) as cm:
            school.validate_constraints()
        self.assertEqual(cm.exception.messages, [
            f'School with this name exists. Please ask your school administrator to add you. If your school administrator has left, please contact us at {supportEmail}.'
        ])

    def testDefaultSupportEmail(self):
        self.assertSupportEmail(SITE_DETAILS_DEFAULTS['supportEmail'])

    def testCountrySupportEmail(self):
        Country.objects.filter(pk=self.country.pk).update(supportEmail='support@example.com')
        self.assertSupportEmail('support@example.com')

    def testOtherCountrySupportEmailNotUsed(self):
        Country.objects.exclude(pk=self.country.pk).update(supportEmail='other@example.com')
        self.assertSupportEmail(SITE_DETAILS_DEFAULTS['supportEmail'])

    def testSameNameInOtherCountryValid(self):
        School(name='School 1', country=Country.objects.get(alphaCode='AUS')).validate_constraints()

class TestSchoolRegionFieldClean(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)

    def testNoStateNoRegionValid(self):
        # State and region are required fields but not handled by clean
        school = School(
            name='New School',
            state=None,
            region=None,
        )

        try:
            school.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testStateNoRegionValid(self):
        # State and region are required fields but not handled by clean
        school = School(
            name='New School',
            state=self.state1,
            region=None,
        )

        try:
            school.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testNoStateCountryWideRegionValid(self):
        # State and region are required fields but not handled by clean
        school = School(
            name='New School',
            state=None,
            region=self.region1,
        )

        try:
            school.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testStateCountryWideRegionValid(self):
        school = School(
            name='New School',
            state=self.state1,
            region=self.region1,
        )

        try:
            school.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testCorrectStateRegionValid(self):
        school = School(
            name='New School',
            state=self.state1,
            region=self.region2_state1,
        )

        try:
            school.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testIncorrectStateRegionInvalid(self):
        school = School(
            name='New School',
            state=self.state2,
            region=self.region2_state1,
        )

        self.assertRaises(ValidationError, school.clean)

    def testNoStateRegionInvalid(self):
        # State and region are required fields but not handled by clean
        school = School(
            name='New School',
            state=None,
            region=self.region2_state1,
        )

        self.assertRaises(ValidationError, school.clean)
