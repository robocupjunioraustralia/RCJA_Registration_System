from django.http import HttpRequest
from django.test import TestCase
from django.urls import reverse

from common.baseTests import createStates, createUsers
from regions.models import Country

COUNTRY_LOGO = '<img src="https://testing.s3.amazonaws.com/CountryLogos/logo.png"'
DEFAULT_LOGO = '<img src="/static/favicon-32x32.png"'

SQUARE_LOGO_URL = 'https://testing.s3.amazonaws.com/CountrySquareLogos/square.png'
COUNTRY_FAVICON = f'<link rel="icon" href="{SQUARE_LOGO_URL}">'
DEFAULT_FAVICONS = {
    'admin:index': '<link rel="shortcut icon" href="/static/favicon.ico" />',
    'events:dashboard': '<link rel="icon" type="image/png" sizes="32x32" href="/static/favicon-32x32.png">',
    'users:termsAndConditions': '<link rel="icon" type="image/png" sizes="32x32" href="/static/favicon-32x32.png">',
    'login': '<link rel="icon" type="image/png" sizes="32x32" href="/static/favicon-32x32.png">',
}

class Test_Logo(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        cls.country = Country.objects.get(alphaCode='AUS')
        cls.country.domain = 'testserver'
        cls.country.logo = 'CountryLogos/logo.png'
        cls.country.squareLogo = 'CountrySquareLogos/square.png'
        cls.country.save()

    def setUp(self):
        self.client.login(request=HttpRequest(), username=self.email_user_state1_super1, password=self.password)

    def assertLogo(self, expected, notExpected):
        for urlName in ['admin:index', 'events:dashboard']:
            with self.subTest(urlName=urlName):
                response = self.client.get(reverse(urlName))
                self.assertContains(response, expected)
                self.assertNotContains(response, notExpected)

    def testCountryLogo(self):
        self.assertLogo(COUNTRY_LOGO, DEFAULT_LOGO)

    def testDefaultWhenDomainDoesNotMatch(self):
        Country.objects.filter(pk=self.country.pk).update(domain='other.example.com')
        self.assertLogo(DEFAULT_LOGO, COUNTRY_LOGO)

    def testDefaultWhenCountryHasNoLogo(self):
        Country.objects.filter(pk=self.country.pk).update(logo='')
        self.assertLogo(DEFAULT_LOGO, COUNTRY_LOGO)

    def getFaviconPage(self, urlName):
        # Login redirects authenticated users
        if urlName == 'login':
            self.client.logout()
        return self.client.get(reverse(urlName))

    def testCountryFavicon(self):
        for urlName, defaultFavicon in DEFAULT_FAVICONS.items():
            with self.subTest(urlName=urlName):
                response = self.getFaviconPage(urlName)
                self.assertContains(response, COUNTRY_FAVICON)
                self.assertNotContains(response, defaultFavicon)

    def testDefaultFavicon(self):
        Country.objects.filter(pk=self.country.pk).update(squareLogo='')
        for urlName, defaultFavicon in DEFAULT_FAVICONS.items():
            with self.subTest(urlName=urlName):
                response = self.getFaviconPage(urlName)
                self.assertContains(response, defaultFavicon)
                self.assertNotContains(response, COUNTRY_FAVICON)

    def testHomeScreenIcon(self):
        countryIcon = f'<link rel="apple-touch-icon" href="{SQUARE_LOGO_URL}">'
        defaultIcon = '<link rel="apple-touch-icon" sizes="180x180" href="/static/apple-touch-icon.png">'
        for urlName in ['events:dashboard', 'login']:
            with self.subTest(urlName=urlName):
                self.client.force_login(self.user_state1_super1, backend='django.contrib.auth.backends.ModelBackend')
                Country.objects.filter(pk=self.country.pk).update(squareLogo='CountrySquareLogos/square.png')
                response = self.getFaviconPage(urlName)
                self.assertContains(response, countryIcon)
                self.assertNotContains(response, defaultIcon)
                self.assertContains(response, '<link rel="manifest" href="/site.webmanifest">')

                Country.objects.filter(pk=self.country.pk).update(squareLogo='')
                response = self.client.get(reverse(urlName))
                self.assertContains(response, defaultIcon)
                self.assertNotContains(response, countryIcon)
