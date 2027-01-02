from common.baseTests import createStates
from django.test import RequestFactory, TestCase
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils.functional import SimpleLazyObject

from regions.utils import SITE_DETAILS_DEFAULTS, getCountryForRequest, getRegionsLookup, getSiteDetails
from regions.models import Country, State, Region

from users.models import User
from schools.models import School


class TestCountryMethods(TestCase):
    def testOrganisationNameOrCountryNameWhenOrganisationNameBlank(self):
        country = Country(name='Australia', alphaCode='AUS', organisationName='')

        self.assertEqual('Australia', country.organisationNameOrCountryName())

    def testOrganisationNameOrCountryNameWhenOrganisationNameSet(self):
        country = Country(name='Australia', alphaCode='AUS', organisationName='Test Organisation')

        self.assertEqual('Test Organisation', country.organisationNameOrCountryName())


class TestCountryDomain(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.country = Country.objects.get(alphaCode='AUS')

    def testValidDomains(self):
        for domain in ['enter.example.org.au', 'my-site.example.com', 'localhost', '127.0.0.1', None,
                       'one.example.com,two.example.com', ' one.example.com, two.example.com ']:
            with self.subTest(domain=domain):
                self.country.domain = domain
                self.country.full_clean()

    def testInvalidDomains(self):
        for domain in ['https://example.com', 'example.com:8000', 'example.com/path', 'Example.com', 'example..com', '-example.com', 'example.com.', 'example.com\n',
                       'example.com,', ',example.com', 'example.com,,other.com', 'example.com, HTTPS://other.com',
                       '.'.join(['a' * 63] * 4)]:
            with self.subTest(domain=domain):
                self.country.domain = domain
                with self.assertRaises(ValidationError) as cm:
                    self.country.full_clean()
                self.assertEqual(['domain'], list(cm.exception.message_dict))

    def testDomainsMustBeUniqueAcrossCountries(self):
        self.country.domain = 'first.example.com, shared.example.com'
        self.country.save()
        other = Country(name='New Zealand', alphaCode='NZL', currencyCode='NZD')
        for domains in ['shared.example.com', 'shared.example.com, other.example.com',
                        'other.example.com, shared.example.com']:
            with self.subTest(domains=domains):
                other.domain = domains
                with self.assertRaises(ValidationError) as cm:
                    other.full_clean()
                self.assertIn('domain', cm.exception.message_dict)

        other.domain = 'notshared.example.com, other.example.com'
        try:
            other.full_clean()
            self.country.full_clean()
        except ValidationError as error:
            self.fail(f'ValidationError raised unexpectedly: {error}')

    def testRepeatedDomainInList(self):
        self.country.domain = 'example.com, example.com'
        with self.assertRaises(ValidationError) as cm:
            self.country.full_clean()
        self.assertIn('domain', cm.exception.message_dict)

    def testMultipleCountriesWithoutDomain(self):
        Country(name='New Zealand', alphaCode='NZL', currencyCode='NZD').full_clean()
        Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.assertEqual(2, Country.objects.filter(domain=None).count())

    def testDomainListCanExceedSingleDomainLimit(self):
        self.country.domain = ', '.join(f'{index}.{"a" * 60}.example.com' for index in range(5))
        self.assertGreater(len(self.country.domain), 253)
        try:
            self.country.full_clean()
        except ValidationError as error:
            self.fail(f'ValidationError raised unexpectedly: {error}')
        self.country.save()
        self.country.refresh_from_db()
        self.assertGreater(len(self.country.domain), 253)

class TestGetCountryForRequest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.country = Country.objects.get(alphaCode='AUS')
        cls.country.domain = 'localhost, middle.example.com, last.example.com'
        cls.country.save()
        Country.objects.create(name='New Zealand', alphaCode='NZL')

    def getCountry(self, host):
        with self.settings(ALLOWED_HOSTS=['*']):
            return getCountryForRequest(RequestFactory().get('/', headers={'host': host}))

    def testMatch(self):
        for host in ['localhost', 'localhost:8000', 'LOCALHOST', 'middle.example.com', 'LAST.EXAMPLE.COM:8000']:
            with self.subTest(host=host):
                self.assertEqual(self.country, self.getCountry(host))

    def testNoMatch(self):
        for host in ['example.com', 'sub.localhost', 'middle.example', 'notlast.example.com']:
            with self.subTest(host=host):
                self.assertIsNone(self.getCountry(host))

    def testAmbiguousDomainsFailExplicitly(self):
        Country.objects.filter(alphaCode='NZL').update(domain='other.example.com, middle.example.com')
        with self.assertRaises(Country.MultipleObjectsReturned):
            self.getCountry('middle.example.com')

class TestGetSiteDetails(TestCase):
    countryDetails = {
        'organisationName': 'Test Organisation',
        'organisationShortTitle': 'Test',
        'supportEmail': 'support@example.com',
        'supportEmailSubject': 'Test Subject',
    }

    @classmethod
    def setUpTestData(cls):
        cls.country = Country.objects.create(name='New Zealand', alphaCode='NZL')

    def setCountryDetails(self, **details):
        Country.objects.filter(pk=self.country.pk).update(**details)
        self.country.refresh_from_db()

    def testNoCountry(self):
        self.assertEqual(SITE_DETAILS_DEFAULTS, getSiteDetails(None))

    def testLazyNoCountry(self):
        # The context processor passes a lazy object, which is not None even when it wraps None
        self.assertEqual(SITE_DETAILS_DEFAULTS, getSiteDetails(SimpleLazyObject(lambda: None)))

    def testCountryAllBlank(self):
        self.assertEqual(SITE_DETAILS_DEFAULTS, getSiteDetails(self.country))

    def testCountryAllSet(self):
        self.setCountryDetails(**self.countryDetails)
        self.assertEqual(self.countryDetails, getSiteDetails(self.country))

    def testEachFieldFallsBackIndependently(self):
        for field, value in self.countryDetails.items():
            with self.subTest(field=field):
                self.setCountryDetails(**{**dict.fromkeys(self.countryDetails, ''), field: value})
                self.assertEqual({**SITE_DETAILS_DEFAULTS, field: value}, getSiteDetails(self.country))

class TestRegionClean(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)

    def testValidNoState(self):
        School.objects.create(name='New School', country=Country.objects.get(alphaCode='AUS'), state=self.state2, region=self.region2_state1)
        User.objects.create(adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email='test@test.com', homeCountry=Country.objects.get(alphaCode='AUS'), homeState=self.state2, homeRegion=self.region2_state1)

        try:
            self.region1.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testValidState(self):
        self.assertEqual(self.region2_state1.state, self.state1)

        try:
            self.region2_state1.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testInvalidStateUser(self):
        User.objects.create(adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email='test@test.com', homeCountry=Country.objects.get(alphaCode='AUS'), homeState=self.state2, homeRegion=self.region2_state1)

        self.assertEqual(self.region2_state1.state, self.state1)
        self.assertRaises(ValidationError, self.region2_state1.clean)

    def testInvalidStateSchool(self):
        School.objects.create(name='New School', country=Country.objects.get(alphaCode='AUS'), state=self.state2, region=self.region2_state1)

        self.assertEqual(self.region2_state1.state, self.state1)
        self.assertRaises(ValidationError, self.region2_state1.clean)

class TestRegionMethods(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)

    def testGetStateNone(self):
        self.assertEqual(None, self.region1.getState())

    def testGetState(self):
        self.assertEqual(self.state1, self.region2_state1.getState())

    def testGetCountry(self):
        self.assertEqual(self.region2_state1.getCountry(), self.region2_state1.country)

    def testStr(self):
        self.assertEqual('Region 1', str(self.region1))

class TestGetRegionsLookup(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)

    def testLookupLength(self):
        self.state1.typeUserRegistration = False
        self.state1.save()

        lookup = getRegionsLookup(self.state1.country)

        self.assertEqual(State.objects.filter(typeUserRegistration=True).count() + 1, len(lookup))

    def testRegistrationIn(self):
        lookup = getRegionsLookup(self.state1.country)

        self.assertIn(self.state1.id, [x.id for x in lookup])

    def testNotUserRegistrationNotIn(self):
        self.state1.typeUserRegistration = False
        self.state1.save()

        lookup = getRegionsLookup(self.state1.country)

        self.assertNotIn(self.state1.id, [x.id for x in lookup])

    def testBlankIn(self):
        lookup = getRegionsLookup(self.state1.country)

        self.assertIn('', [x.id for x in lookup])

    def testStateContent(self):
        lookup = getRegionsLookup(self.state1.country)

        self.assertEqual(2, lookup[1].regions.count())

    def testBlankContent(self):
        lookup = getRegionsLookup(self.state1.country)

        self.assertEqual(1, lookup[0].regions.count())

    def testOtherCountryNotIn(self):
        country2 = Country.objects.create(name='New Zealand', alphaCode='NZL')
        country2State = State.objects.create(country=country2, typeUserRegistration=True, name='NZ State', abbreviation='NZS')
        country2Region = Region.objects.create(country=country2, name='NZ Country-wide Region')
        country2StateRegion = Region.objects.create(country=country2, name='NZ State Region', state=country2State)

        self.assertEqual(
            {
                '': [self.region1],
                self.state1.id: [self.region1, self.region2_state1],
                self.state2.id: [self.region1, self.region3_state2],
            },
            {x.id: list(x.regions) for x in getRegionsLookup(self.state1.country)},
        )
        self.assertEqual(
            {
                '': [country2Region],
                country2State.id: [country2Region, country2StateRegion],
            },
            {x.id: list(x.regions) for x in getRegionsLookup(country2)},
        )
