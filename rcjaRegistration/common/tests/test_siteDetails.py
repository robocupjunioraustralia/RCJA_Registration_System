from django.test import TestCase
from django.urls import reverse

from regions.models import Country
from users.models import User

class Test_SiteDetails(TestCase):
    def setUp(self):
        self.country = Country.objects.get(alphaCode='AUS')
        self.country.domain = 'testserver'
        self.country.save()
        self.user = User.objects.create_user(homeCountry=self.country, email='user@user.com', password='password')

    def setDetails(self):
        self.country.organisationName = "Test & Organisation's"
        self.country.supportEmail = 'support@example.com'
        self.country.supportEmailSubject = 'Help & support/feedback'
        self.country.save()

    def testLoginDefault(self):
        response = self.client.get(reverse('login'))
        self.assertContains(response, '<h1> RoboCup Junior Australia</h1>')
        self.assertContains(response, 'href="mailto:entersupport@robocupjunior.org.au?Subject=RCJA%20Registration%20System"')

    def testLoginDefaultNoMatchingCountry(self):
        self.setDetails()
        Country.objects.update(domain=None)
        self.testLoginDefault()

    def testLoginCountry(self):
        self.setDetails()
        response = self.client.get(reverse('login'))
        self.assertContains(response, '<h1> Test &amp; Organisation&#x27;s</h1>')
        self.assertContains(response, 'href="mailto:support@example.com?Subject=Help%20%26%20support%2Ffeedback"')
        self.assertNotContains(response, 'RoboCup Junior Australia')

    def testLoginCountryOnDomainAlias(self):
        self.setDetails()
        self.country.domain = 'primary.example.com, testserver'
        self.country.save()
        response = self.client.get(reverse('login'))
        self.assertContains(response, '<h1> Test &amp; Organisation&#x27;s</h1>')

    def testOtherPages(self):
        self.setDetails()
        self.assertContains(self.client.get(reverse('users:signup')), 'Test &amp; Organisation&#x27;s - Mentor Signup')
        self.assertContains(self.client.get(reverse('password_reset')), '<h1> Test &amp; Organisation&#x27;s</h1>')
        self.assertContains(self.client.post(reverse('logout')), '<h1>Test &amp; Organisation&#x27;s</h1>')

        self.client.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.get(reverse('users:details'))
        self.assertContains(response, 'mailto:support@example.com?Subject=Update%20School%20Administrator')
        self.assertContains(response, 'Test &amp; Organisation&#x27;s</a>')

    def testSupportEmailEncodedInLinks(self):
        # ? is valid in an email address, but unencoded would add extra fields to the email
        self.country.supportEmail = 'a?bcc=other@example.com'
        self.country.full_clean()
        self.country.save()
        self.assertContains(self.client.get(reverse('login')), 'href="mailto:a%3Fbcc%3Dother@example.com?Subject=')

        self.client.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')
        self.assertContains(self.client.get(reverse('users:details')), 'href="mailto:a%3Fbcc%3Dother@example.com?Subject=Update%20School%20Administrator">a?bcc=other@example.com</a>')

    def assertAdminSiteTitle(self, title):
        superuser = User.objects.create_superuser(homeCountry=self.country, adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email='super@user.com', password='password')
        # Admin login page is only shown when email MFA is disabled
        with self.settings(EMAIL_MFA_ENABLED=False):
            response = self.client.get(reverse('admin:login'))
        self.assertContains(response, f'| {title}</title>')

        self.client.force_login(superuser, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.get(reverse('admin:index'))
        self.assertContains(response, f'<title>Administration Home | {title}</title>')
        self.assertContains(response, title, count=2) # Browser tab and header

    def testAdminSiteTitleDefault(self):
        self.assertAdminSiteTitle('RCJA Admin')

    def testAdminSiteTitleCountry(self):
        self.country.organisationShortTitle = 'Test & Organisation'
        self.country.save()
        self.assertAdminSiteTitle('Test &amp; Organisation Admin')

    def testDashboardTitleDefault(self):
        self.client.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')
        self.assertContains(self.client.get(reverse('events:dashboard')), '<title> RCJA Home </title>')

    def testDashboardTitleCountry(self):
        self.country.organisationShortTitle = 'Test & Organisation'
        self.country.save()
        self.client.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')
        self.assertContains(self.client.get(reverse('events:dashboard')), '<title> Test &amp; Organisation Home </title>')

    def testDashboardTitleNoMatchingCountry(self):
        self.country.organisationShortTitle = 'Test Organisation'
        self.country.domain = None
        self.country.save()
        self.client.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')
        self.assertContains(self.client.get(reverse('events:dashboard')), '<title> RCJA Home </title>')
