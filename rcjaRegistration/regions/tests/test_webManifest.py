from django.templatetags.static import static
from django.test import TestCase
from django.urls import reverse

from regions.models import Country
from regions.utils import SITE_DETAILS_DEFAULTS

class TestWebManifest(TestCase):
    defaultIcons = [
        {'src': static('android-chrome-192x192.png'), 'sizes': '192x192', 'type': 'image/png'},
        {'src': static('android-chrome-256x256.png'), 'sizes': '256x256', 'type': 'image/png'},
    ]
    countryIcons = [
        {'src': 'https://testing.s3.amazonaws.com/CountrySquareLogos/square.png', 'sizes': 'any'},
    ]

    @classmethod
    def setUpTestData(cls):
        # Test client requests use the testserver domain
        cls.country = Country.objects.create(name='New Zealand', alphaCode='NZL', domain='testserver')

    def setCountryFields(self, **fields):
        Country.objects.filter(pk=self.country.pk).update(**fields)

    def getManifest(self):
        response = self.client.get(reverse('webManifest'))
        self.assertEqual(response.status_code, 200)
        return response.json()

    def testLoadsLoggedOut(self):
        # Browsers request the manifest without cookies, so must not redirect to login
        response = self.client.get(reverse('webManifest'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/manifest+json')

    def testNoMatchingCountry(self):
        self.setCountryFields(domain='other.example.com', organisationName='Test Organisation', squareLogo='CountrySquareLogos/square.png')
        self.assertEqual(self.getManifest(), {
            'name': SITE_DETAILS_DEFAULTS['organisationName'],
            'icons': self.defaultIcons,
            'start_url': reverse('events:dashboard'),
            'theme_color': '#ffffff',
            'background_color': '#ffffff',
            'display': 'standalone',
        })

    def testCountryBlankFields(self):
        manifest = self.getManifest()
        self.assertEqual(manifest['name'], SITE_DETAILS_DEFAULTS['organisationName'])
        self.assertEqual(manifest['icons'], self.defaultIcons)

    def testCountryNameAndSquareLogo(self):
        self.setCountryFields(organisationName='Test Organisation', squareLogo='CountrySquareLogos/square.png')
        manifest = self.getManifest()
        self.assertEqual(manifest['name'], 'Test Organisation')
        self.assertEqual(manifest['icons'], self.countryIcons)

    def testCountryNameOnly(self):
        self.setCountryFields(organisationName='Test Organisation')
        manifest = self.getManifest()
        self.assertEqual(manifest['name'], 'Test Organisation')
        self.assertEqual(manifest['icons'], self.defaultIcons)

    def testCountrySquareLogoOnly(self):
        self.setCountryFields(squareLogo='CountrySquareLogos/square.png')
        manifest = self.getManifest()
        self.assertEqual(manifest['name'], SITE_DETAILS_DEFAULTS['organisationName'])
        self.assertEqual(manifest['icons'], self.countryIcons)

    def testNonSquareLogoNotUsed(self):
        self.setCountryFields(logo='CountryLogos/logo.png')
        self.assertEqual(self.getManifest()['icons'], self.defaultIcons)
