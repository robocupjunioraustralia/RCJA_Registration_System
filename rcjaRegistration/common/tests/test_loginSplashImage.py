from django.test import TestCase
from django.urls import reverse

from regions.models import Country

class Test_LoginSplashImage(TestCase):
    defaultImage = 'url("/static/homeimage2.jpg")'
    countryImage = 'url("https://testing.s3.amazonaws.com/CountryLoginSplashImages/splash.jpg")'

    def setUp(self):
        self.country = Country.objects.get(alphaCode='AUS')
        self.country.domain = 'testserver'
        self.country.loginSplashImage = 'CountryLoginSplashImages/splash.jpg'
        self.country.save()

    def assertImage(self, expected, notExpected, urlName='login'):
        response = self.client.get(reverse(urlName))
        self.assertContains(response, expected)
        self.assertNotContains(response, notExpected)

    def testCountryImage(self):
        for urlName in ['login', 'password_reset', 'users:signup']:
            with self.subTest(urlName=urlName):
                self.assertImage(self.countryImage, self.defaultImage, urlName)

    def testDefaultWhenDomainDoesNotMatch(self):
        self.country.domain = 'other.example.com'
        self.country.save()
        self.assertImage(self.defaultImage, self.countryImage)

    def testDefaultWhenCountryHasNoImage(self):
        for image in [None, '']:
            with self.subTest(image=image):
                self.country.loginSplashImage = image
                self.country.save()
                self.assertImage(self.defaultImage, self.countryImage)
