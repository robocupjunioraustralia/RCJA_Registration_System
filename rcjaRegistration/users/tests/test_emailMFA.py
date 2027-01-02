import re
import time
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.core import mail
from django.db import IntegrityError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from common.baseTests import createStates
from rcjaRegistration.sentryScrubber import SensitiveEventScrubber
from regions.models import Country
from regions.utils import SITE_DETAILS_DEFAULTS
from users import mfa
from users.models import User, EmailVerificationCode

PASSWORD = 'chdj48958DJFHJGKDFNM'

class Base_Test_EmailMFA:
    email = 'user@user.com'

    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        Country.objects.filter(alphaCode='AUS').update(domain='testserver')
        cls.country = Country.objects.get(alphaCode='AUS')
        cls.user = cls.createUser(cls.email)

    @classmethod
    def createUser(cls, email, **kwargs):
        return User.objects.create_user(**{
            'email': email,
            'password': PASSWORD,
            'homeCountry': cls.country,
            'homeState': cls.state1,
            'homeRegion': cls.region2_state1,
            'first_name': 'First',
            'last_name': 'Last',
            'mobileNumber': '12345',
            'adminChangelogVersionShown': User.ADMIN_CHANGELOG_CURRENT_VERSION,
            **kwargs,
        })

    def login(self, email=None, password=PASSWORD, next=None, **extra):
        data = {'username': email or self.email, 'password': password}
        if next is not None:
            data['next'] = next
        return self.client.post(reverse('login'), data, **extra)

    def logout(self):
        # Unlike client.logout this keeps the other cookies
        self.client.post(reverse('logout'))

    def sentCode(self):
        return re.search(r'^(\d{6})\r?$', mail.outbox[-1].body, re.MULTILINE).group(1)

    def wrongCode(self):
        return '000000' if self.sentCode() != '000000' else '111111'

    def verify(self, token=None, trustDevice=True, **extra):
        data = {'token': token or self.sentCode()}
        if trustDevice:
            data['trustDevice'] = 'on'
        return self.client.post(reverse('users:verifyLogin'), data, **extra)

    def deviceCookie(self, response):
        return next((name, value) for name, value in response.cookies.items() if name.startswith(mfa.DEVICE_COOKIE_PREFIX))

    def resend(self):
        return self.client.post(reverse('users:verifyLogin'), {'resend': ''}, follow=True)

    def endCooldown(self):
        EmailVerificationCode.objects.update(sentAt=timezone.now() - timedelta(minutes=2))

    def assertLoggedIn(self, user=None):
        self.assertEqual(self.client.session.get('_auth_user_id'), str((user or self.user).pk))

    def assertNotLoggedIn(self):
        self.assertNotIn('_auth_user_id', self.client.session)

    def assertCodeRequired(self, response):
        self.assertRedirects(response, reverse('users:verifyLogin'), fetch_redirect_response=False)
        self.assertNotLoggedIn()

class Test_Login(Base_Test_EmailMFA, TestCase):
    def testPasswordOnlyDoesNotLogIn(self):
        self.assertCodeRequired(self.login())
        self.assertEqual(mail.outbox[0].to, [self.email])
        self.assertContains(self.client.get(reverse('users:verifyLogin')), self.email)

        response = self.client.get(reverse('users:details'))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('users:details')}", fetch_redirect_response=False)

    def testCodeStoredHashed(self):
        self.login()
        record = EmailVerificationCode.objects.get()
        self.assertNotIn(self.sentCode(), record.codeHash)
        self.assertEqual(len(record.codeHash), 64)

    def testCorrectCodeLogsInAndVerifiesEmail(self):
        self.login(next='/accounts/profile')
        response = self.verify()
        self.assertRedirects(response, reverse('users:details'))
        self.assertLoggedIn()
        self.user.refresh_from_db()
        self.assertTrue(self.user.emailVerified)
        # The record is kept for the send limit
        self.assertEqual(EmailVerificationCode.objects.get().codeHash, '')

    def testExternalNextIgnored(self):
        self.login(next='https://evil.example.com/')
        self.assertEqual(self.verify().url, settings.LOGIN_REDIRECT_URL)

    def testNextNotTreatedAsURLName(self):
        for nextURL in ['foo', 'logout']:
            with self.subTest(nextURL=nextURL):
                self.login(next=nextURL)
                self.assertEqual(self.verify().url, nextURL)
                self.assertLoggedIn()
                self.client.logout()

    def testSessionKeyCycled(self):
        session = self.client.session
        session['existing'] = True
        session.save()
        keys = [self.client.session.session_key]

        self.login()
        keys.append(self.client.session.session_key)
        self.verify()
        keys.append(self.client.session.session_key)
        self.assertEqual(len(set(keys)), 3)

    def testVerifyWhenLoggedIn(self):
        self.client.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.get(reverse('users:verifyLogin'))
        self.assertRedirects(response, settings.LOGIN_REDIRECT_URL, fetch_redirect_response=False)

    def testWrongPasswordSendsNothing(self):
        self.assertEqual(self.login(password='wrong').status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def testWrongCode(self):
        self.login()
        response = self.verify(self.wrongCode())
        self.assertContains(response, 'That code is incorrect or has expired')
        self.assertNotLoggedIn()

    def testCodeWithSpaces(self):
        self.login()
        code = self.sentCode()
        self.verify(f'{code[:3]} {code[3:]}')
        self.assertLoggedIn()

    def testAttemptLimit(self):
        self.login()
        for _ in range(settings.EMAIL_MFA_CODE_ATTEMPTS):
            self.verify(self.wrongCode())

        self.assertEqual(self.verify().status_code, 200)
        self.assertNotLoggedIn()

    def testLastAttempt(self):
        self.login()
        for _ in range(settings.EMAIL_MFA_CODE_ATTEMPTS - 1):
            self.verify(self.wrongCode())

        self.verify()
        self.assertLoggedIn()

    def testExpiredCode(self):
        self.login()
        EmailVerificationCode.objects.update(expires=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.verify().status_code, 200)
        self.assertNotLoggedIn()

    def testCodeSingleUse(self):
        self.login()
        code = self.sentCode()
        self.assertTrue(mfa.checkCode(self.user, EmailVerificationCode.LOGIN, self.email, code))
        self.assertFalse(mfa.checkCode(self.user, EmailVerificationCode.LOGIN, self.email, code))

    def testCodeOnlyValidForItsUserAndPurpose(self):
        self.login()
        code = self.sentCode()
        other = self.createUser('other@user.com')
        self.assertFalse(mfa.checkCode(other, EmailVerificationCode.LOGIN, self.email, code))
        self.assertFalse(mfa.checkCode(self.user, EmailVerificationCode.EMAIL_CHANGE, self.email, code))

    def testCodeOnlyValidForItsAddress(self):
        self.login()
        code = self.sentCode()
        User.objects.filter(pk=self.user.pk).update(email='changed@user.com')

        self.assertEqual(self.verify(code).status_code, 200)
        self.assertNotLoggedIn()

    def testVerifyWithoutPendingLogin(self):
        response = self.client.get(reverse('users:verifyLogin'))
        self.assertRedirects(response, reverse('login'))

    def testPendingLoginExpires(self):
        self.login()
        session = self.client.session
        session[mfa.PENDING_LOGIN_SESSION_KEY]['created'] -= mfa.PENDING_LOGIN_LIFETIME.total_seconds() + 1
        session.save()

        self.assertRedirects(self.verify(), reverse('login'))
        self.assertNotLoggedIn()

    def testPasswordChangeVoidsPendingLogin(self):
        self.login()
        self.user.set_password('a new password')
        self.user.save()

        self.assertRedirects(self.verify(), reverse('login'))
        self.assertNotLoggedIn()

    def testInactiveUserVoidsPendingLogin(self):
        self.login()
        User.objects.filter(pk=self.user.pk).update(is_active=False)

        self.assertRedirects(self.verify(), reverse('login'))
        self.assertNotLoggedIn()

    def testCancel(self):
        self.login()
        response = self.client.post(reverse('users:verifyLogin'), {'cancel': ''})
        self.assertRedirects(response, reverse('login'))
        self.assertRedirects(self.verify(), reverse('login'))

    @override_settings(EMAIL_MFA_ENABLED=False)
    def testDisabled(self):
        response = self.login()
        self.assertEqual(response.url, settings.LOGIN_REDIRECT_URL)
        self.assertLoggedIn()
        self.assertEqual(len(mail.outbox), 0)

    def testDisabledWhilePending(self):
        self.login()
        with self.settings(EMAIL_MFA_ENABLED=False):
            self.assertRedirects(self.verify(), reverse('login'))
        self.assertNotLoggedIn()

class Test_SendLimits(Base_Test_EmailMFA, TestCase):
    def testCooldown(self):
        self.login()
        response = self.resend()
        self.assertContains(response, 'A code was sent recently')
        self.assertEqual(len(mail.outbox), 1)

        # Logging in again doesn't send another code, the first still works
        self.assertCodeRequired(self.login())
        self.assertEqual(len(mail.outbox), 1)
        self.verify()
        self.assertLoggedIn()

    def testResendReplacesCode(self):
        self.login()
        oldCode = self.sentCode()
        self.endCooldown()
        self.assertContains(self.resend(), 'A new code has been sent')
        self.assertEqual(len(mail.outbox), 2)

        if oldCode != self.sentCode():
            self.assertEqual(self.verify(oldCode).status_code, 200)
        self.verify()
        self.assertLoggedIn()

    def testDailyLimit(self):
        self.login()
        for _ in range(settings.EMAIL_MFA_MAX_CODES_PER_DAY - 1):
            self.endCooldown()
            self.resend()
        self.assertEqual(len(mail.outbox), settings.EMAIL_MFA_MAX_CODES_PER_DAY)

        # A new session doesn't reset the limit
        self.client.cookies.clear()
        self.endCooldown()
        self.login()
        self.assertContains(self.resend(), 'Too many codes have been requested')
        self.assertEqual(len(mail.outbox), settings.EMAIL_MFA_MAX_CODES_PER_DAY)

        EmailVerificationCode.objects.update(windowStart=timezone.now() - timedelta(days=1))
        self.resend()
        self.assertEqual(len(mail.outbox), settings.EMAIL_MFA_MAX_CODES_PER_DAY + 1)

    def testLimitNotResetByLoggingIn(self):
        self.login()
        EmailVerificationCode.objects.update(sendCount=settings.EMAIL_MFA_MAX_CODES_PER_DAY)
        self.verify()
        self.assertLoggedIn()

        self.client.logout()
        self.assertCodeRequired(self.login())
        self.assertContains(self.client.get(reverse('users:verifyLogin')), 'Too many codes have been requested')
        self.assertEqual(len(mail.outbox), 1)

    def testNoCooldownAfterCodeUsed(self):
        self.login()
        self.verify()
        self.client.logout()

        self.login()
        self.assertEqual(len(mail.outbox), 2)
        self.verify()
        self.assertLoggedIn()

    def testSendFailureCanBeRetried(self):
        with patch('users.mfa.sendBrandedEmail', side_effect=OSError), self.assertLogs('users.mfa', 'ERROR'):
            response = self.login()
        self.assertCodeRequired(response)
        self.assertContains(self.client.get(reverse('users:verifyLogin')), "We couldn&#x27;t send the email")
        record = EmailVerificationCode.objects.get()
        self.assertEqual(record.sendCount, 0)
        self.assertLessEqual(record.expires, timezone.now())

        self.resend()
        self.assertEqual(len(mail.outbox), 1)

class Test_TrustedDevice(Base_Test_EmailMFA, TestCase):
    def trustThisDevice(self, **kwargs):
        self.login()
        self.verify(**kwargs)
        self.logout()
        mail.outbox.clear()

    def testTrustedDeviceSkipsCode(self):
        self.trustThisDevice()
        response = self.login()
        self.assertEqual(response.url, settings.LOGIN_REDIRECT_URL)
        self.assertLoggedIn()
        self.assertEqual(len(mail.outbox), 0)

    def testCookieAttributes(self):
        self.login(secure=True)
        _, cookie = self.deviceCookie(self.verify(secure=True))
        self.assertTrue(cookie['httponly'])
        self.assertTrue(cookie['secure'])
        self.assertEqual(cookie['samesite'], 'Lax')
        self.assertEqual(cookie['max-age'], settings.EMAIL_MFA_TRUSTED_DEVICE_AGE)

    def testCookieNotValidForOtherUser(self):
        other = self.createUser('other@user.com', emailVerified=True)
        self.login()
        _, cookie = self.deviceCookie(self.verify())
        self.logout()

        self.client.cookies[mfa._deviceCookieName(other)] = cookie.value
        self.assertCodeRequired(self.login('other@user.com'))

    @override_settings(EMAIL_MFA_TRUSTED_DEVICE_AGE=7 * 86400)
    def testLabelUsesSetting(self):
        self.login()
        self.assertContains(self.client.get(reverse('users:verifyLogin')), 'Trust this device for 7 days')

    @override_settings(SESSION_COOKIE_SECURE=True)
    def testCookieSecureWithSessionCookie(self):
        self.login()
        response = self.verify()
        cookie = next(value for name, value in response.cookies.items() if name.startswith('trustedDevice_'))
        self.assertTrue(cookie['secure'])

    def testNotTrustedByChoice(self):
        self.trustThisDevice(trustDevice=False)
        self.assertCodeRequired(self.login())

    def testOtherUserNotTrusted(self):
        self.createUser('other@user.com', emailVerified=True)
        self.trustThisDevice()
        self.assertCodeRequired(self.login('other@user.com'))

    def testRevokedByPasswordChange(self):
        self.trustThisDevice()
        self.user.set_password('a new password')
        self.user.save()
        self.assertCodeRequired(self.login(password='a new password'))

    def testRevokedByEmailChange(self):
        self.trustThisDevice()
        User.objects.filter(pk=self.user.pk).update(email='changed@user.com')
        self.assertCodeRequired(self.login('changed@user.com'))

    def testUnverifiedEmailNeedsCode(self):
        self.trustThisDevice()
        User.objects.filter(pk=self.user.pk).update(emailVerified=False)
        self.assertCodeRequired(self.login())

    def testExpires(self):
        self.trustThisDevice()
        future = time.time() + settings.EMAIL_MFA_TRUSTED_DEVICE_AGE + 60
        with patch('django.core.signing.time.time', return_value=future):
            self.assertCodeRequired(self.login())

class Test_Signup(Base_Test_EmailMFA, TestCase):
    def signup(self):
        return self.client.post(reverse('users:signup'), {
            'email': 'new@user.com',
            'password': PASSWORD,
            'passwordConfirm': PASSWORD,
            'first_name': 'New',
            'last_name': 'User',
            'mobileNumber': '12345',
            'homeState': self.state1.id,
            'homeRegion': self.region2_state1.id,
        })

    def testSignupNeedsCode(self):
        response = self.signup()
        self.assertCodeRequired(response)
        user = User.objects.get(email='new@user.com')
        self.assertFalse(user.emailVerified)
        self.assertEqual(mail.outbox[0].to, ['new@user.com'])

        self.assertRedirects(self.verify(), reverse('users:details'))
        self.assertLoggedIn(user)

    def testSignupLogsOutCurrentUser(self):
        self.client.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')
        self.assertCodeRequired(self.signup())
        self.verify()
        self.assertLoggedIn(User.objects.get(email='new@user.com'))

    @override_settings(EMAIL_MFA_ENABLED=False)
    def testDisabled(self):
        self.assertRedirects(self.signup(), reverse('users:details'))
        self.assertLoggedIn(User.objects.get(email='new@user.com'))
        self.assertEqual(len(mail.outbox), 0)

class Test_AdminLogin(Base_Test_EmailMFA, TestCase):
    url = '/admin/login/'

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.superuser = cls.createUser('super@user.com', is_staff=True, is_superuser=True)

    def testCredentialsNotAccepted(self):
        response = self.client.post(f'{self.url}?next=/admin/users/user/', {'username': 'super@user.com', 'password': PASSWORD})
        self.assertRedirects(response, f"{reverse('login')}?next=/admin/users/user/", fetch_redirect_response=False)
        self.assertNotLoggedIn()

    def testLoginWithCodeReachesAdmin(self):
        self.login('super@user.com', next='/admin/')
        self.assertRedirects(self.verify(), '/admin/')

    def testExternalNextIgnored(self):
        response = self.client.get(f'{self.url}?next=https://evil.example.com/')
        self.assertEqual(response.url, f"{reverse('login')}?next=/admin/")

    def testLoggedInStaffRedirected(self):
        self.client.force_login(self.superuser, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.get(f'{self.url}?next={self.url}')
        self.assertRedirects(response, '/admin/', fetch_redirect_response=False)

    def testNextNotTreatedAsURLName(self):
        self.client.force_login(self.superuser, backend='django.contrib.auth.backends.ModelBackend')
        for nextURL in ['foo', 'logout']:
            with self.subTest(nextURL=nextURL):
                response = self.client.get(f'{self.url}?next={nextURL}')
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.url, nextURL)

    def testLoggedInNotStaffDenied(self):
        self.client.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')
        self.assertEqual(self.client.get(self.url).status_code, 403)

    @override_settings(EMAIL_MFA_ENABLED=False)
    def testDisabled(self):
        self.assertTemplateUsed(self.client.get(self.url), 'admin/login.html')

    def testAdminEmailChangeRequiresVerification(self):
        self.client.force_login(self.superuser, backend='django.contrib.auth.backends.ModelBackend')
        User.objects.filter(pk=self.user.pk).update(emailVerified=True)
        management = {}
        for prefix in ['coordinator_set', 'schooladministrator_set', 'questionresponse_set']:
            management.update({f'{prefix}-{field}': 0 for field in ['TOTAL_FORMS', 'INITIAL_FORMS', 'MIN_NUM_FORMS', 'MAX_NUM_FORMS']})

        def changeEmail(email):
            response = self.client.post(reverse('admin:users_user_change', args=(self.user.pk,)), {
                'email': email,
                'homeCountry': self.country.pk,
                'homeState': self.state1.pk,
                **management,
            })
            self.assertEqual(response.status_code, 302)
            self.user.refresh_from_db()

        changeEmail('USER@user.com')
        self.assertTrue(self.user.emailVerified)

        changeEmail('changed@user.com')
        self.assertFalse(self.user.emailVerified)

class Test_PasswordReset(Base_Test_EmailMFA, TestCase):
    def resetLink(self):
        return re.search(r'(https?)://([^/]+)(/accounts/reset/\S+)', mail.outbox[-1].body)

    def testResetVerifiesEmail(self):
        self.client.post(reverse('password_reset'), {'email': self.email})
        response = self.client.get(self.resetLink().group(3))
        response = self.client.post(response.url, {'new_password1': 'fkjdshg7834GFD', 'new_password2': 'fkjdshg7834GFD'})

        self.assertRedirects(response, reverse('password_change_done'), fetch_redirect_response=False)
        self.assertLoggedIn()
        self.user.refresh_from_db()
        self.assertTrue(self.user.emailVerified)

    def testSendFailureNotRevealed(self):
        with patch('users.forms.sendBrandedEmail', side_effect=OSError), self.assertLogs('users.forms', 'ERROR'):
            response = self.client.post(reverse('password_reset'), {'email': self.email})
        self.assertRedirects(response, reverse('password_reset_done'))

    @override_settings(ALLOWED_HOSTS=['*'])
    def testLinkUsesHomeCountryDomain(self):
        for domains, requestHost, linkHost in [
            ('home.example.com, second.example.com', 'other.example.com', 'home.example.com'),
            ('home.example.com, second.example.com', 'other.example.com:8000', 'home.example.com:8000'),
            ('home.example.com, second.example.com', 'second.example.com', 'second.example.com'),
            (None, 'other.example.com', 'other.example.com'),
        ]:
            with self.subTest(domains=domains, requestHost=requestHost):
                Country.objects.filter(pk=self.country.pk).update(domain=domains)
                self.client.post(reverse('password_reset'), {'email': self.email}, HTTP_HOST=requestHost)
                self.assertEqual(self.resetLink().group(2), linkHost)

class Test_EmailBranding(Base_Test_EmailMFA, TestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Country.objects.filter(pk=cls.country.pk).update(organisationName="Home & Org's", supportEmail='help@home.example.com')
        Country.objects.create(name='New Zealand', alphaCode='NZL', domain='other.example.com', organisationName='Other Org', supportEmail='help@other.example.com')

    def assertHomeBranding(self, message):
        html = message.alternatives[0][0]
        self.assertTrue(message.subject.startswith("Home & Org's "))
        self.assertIn('Home &', message.from_email)
        self.assertIn(settings.DEFAULT_FROM_EMAIL, message.from_email)
        self.assertEqual(message.reply_to, ['help@home.example.com'])
        self.assertIn("Home & Org's", message.body)
        self.assertIn('Home &amp; Org&#x27;s', html)
        for content in [message.subject, message.from_email, message.body, html]:
            self.assertNotIn('Other Org', content)

    @override_settings(ALLOWED_HOSTS=['*'])
    def testHomeCountryBrandingFromOtherDomain(self):
        self.login(HTTP_HOST='other.example.com')
        self.assertHomeBranding(mail.outbox[-1])
        self.assertNotIn(self.sentCode(), mail.outbox[-1].subject)

        self.client.post(reverse('password_reset'), {'email': self.email}, HTTP_HOST='other.example.com')
        self.assertHomeBranding(mail.outbox[-1])

    def testDefaultDetails(self):
        Country.objects.filter(pk=self.country.pk).update(organisationName='', supportEmail='')
        self.login()
        message = mail.outbox[-1]
        self.assertEqual(message.subject, f"{SITE_DETAILS_DEFAULTS['organisationName']} verification code")
        self.assertEqual(message.reply_to, [SITE_DETAILS_DEFAULTS['supportEmail']])

    def testLogo(self):
        self.login()
        self.assertNotIn('<img', mail.outbox[-1].alternatives[0][0])

        Country.objects.filter(pk=self.country.pk).update(logo='CountryLogo/logo.png')
        self.endCooldown()
        self.resend()
        self.assertIn(f'<img src="https://{settings.PUBLIC_DOMAIN}/CountryLogo/logo.png"', mail.outbox[-1].alternatives[0][0])

class Test_ChangeEmail(Base_Test_EmailMFA, TestCase):
    newEmail = 'new@user.com'

    def setUp(self):
        self.login()
        self.verify()
        mail.outbox.clear()

    def changeEmail(self, email=None, password=PASSWORD):
        return self.client.post(reverse('users:changeEmail'), {
            'email': email or self.newEmail,
            'currentPassword': password,
        })

    def confirm(self, **data):
        return self.client.post(reverse('users:confirmEmailChange'), data or {'token': self.sentCode()})

    def assertEmail(self, email):
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, email)

    def testProfileEmailReadOnly(self):
        response = self.client.get(reverse('users:details'))
        self.assertContains(response, f'<input type="email" value="{self.email}" readonly>')
        self.assertContains(response, f'href="{reverse("users:changeEmail")}"')
        self.assertNotContains(response, 'type="password"')

    def testPasswordRequired(self):
        for password in ['', 'wrong']:
            with self.subTest(password=password):
                response = self.changeEmail(password=password)
                self.assertIn('currentPassword', response.context['form'].errors)
                self.assertEmail(self.email)
        self.assertEqual(len(mail.outbox), 0)

    def testUnavailableAddresses(self):
        self.createUser('other@user.com')
        for email in [self.email, 'OTHER@user.com']:
            with self.subTest(email=email):
                response = self.changeEmail(email)
                self.assertIn('email', response.context['form'].errors)
        self.assertEqual(len(mail.outbox), 0)

    def testNotChangedUntilVerified(self):
        response = self.changeEmail()
        self.assertRedirects(response, reverse('users:confirmEmailChange'))
        self.assertEmail(self.email)
        self.assertEqual(mail.outbox[-1].to, [self.newEmail])

        self.assertContains(self.confirm(token=self.wrongCode()), 'That code is incorrect or has expired')
        self.assertEmail(self.email)

    def testConfirm(self):
        self.changeEmail()
        response = self.confirm()
        self.assertRedirects(response, reverse('users:details'))
        self.assertEmail(self.newEmail)
        self.assertTrue(self.user.emailVerified)
        self.assertLoggedIn()

        self.assertEqual(mail.outbox[-1].to, [self.email])
        self.assertIn(self.newEmail, mail.outbox[-1].body)

        # This device was trusted before the change so still is
        self.logout()
        self.login(self.newEmail)
        self.assertLoggedIn()

    def testUntrustedDeviceStaysUntrusted(self):
        for name in list(self.client.cookies):
            if name.startswith('trustedDevice_'):
                del self.client.cookies[name]

        self.changeEmail()
        self.confirm()
        self.logout()
        self.assertCodeRequired(self.login(self.newEmail))

    def testChangeEmailPagesReachableWhenDetailsUpdateRequired(self):
        User.objects.filter(pk=self.user.pk).update(forceDetailsUpdate=True)
        self.assertEqual(self.client.get(reverse('users:changeEmail')).status_code, 200)
        self.changeEmail()
        self.assertEqual(self.client.get(reverse('users:confirmEmailChange')).status_code, 200)

    def testPasswordChangeRequiredFirst(self):
        User.objects.filter(pk=self.user.pk).update(forcePasswordChange=True)
        response = self.client.get(reverse('users:changeEmail'))
        self.assertRedirects(response, reverse('password_change'), fetch_redirect_response=False)

    def testAddressTakenBeforeConfirm(self):
        self.changeEmail()
        code = self.sentCode()
        self.createUser('NEW@user.com')
        self.assertContains(self.confirm(token=code), 'now used by another account')
        self.assertEmail(self.email)

    def testCancel(self):
        self.changeEmail()
        code = self.sentCode()
        self.assertRedirects(self.confirm(cancel=''), reverse('users:details'))
        self.assertRedirects(self.confirm(token=code), reverse('users:details'))
        self.assertEmail(self.email)
        self.assertEqual(EmailVerificationCode.objects.get(purpose=EmailVerificationCode.EMAIL_CHANGE).sendCount, 1)

    def testDailyLimit(self):
        self.changeEmail()
        EmailVerificationCode.objects.update(sendCount=settings.EMAIL_MFA_MAX_CODES_PER_DAY)
        self.endCooldown()
        response = self.changeEmail('another@user.com')
        self.assertContains(response, 'Too many verification codes')
        self.assertEmail(self.email)

    def testLimitNotResetByConfirming(self):
        self.changeEmail()
        EmailVerificationCode.objects.update(sendCount=settings.EMAIL_MFA_MAX_CODES_PER_DAY)
        self.confirm()
        self.assertEmail(self.newEmail)

        response = self.changeEmail('another@user.com')
        self.assertContains(response, 'Too many verification codes')
        self.assertEqual([message.to for message in mail.outbox], [[self.newEmail], [self.email]])

    def testCooldownAppliesToOtherAddress(self):
        self.changeEmail()
        response = self.changeEmail('another@user.com')
        self.assertContains(response, 'A verification code was sent recently')
        self.assertEqual(len(mail.outbox), 1)

        # The first request is unaffected
        self.confirm()
        self.assertEmail(self.newEmail)

    def testCooldownAppliesAfterCancel(self):
        self.changeEmail()
        self.confirm(cancel='')
        response = self.changeEmail()
        self.assertContains(response, 'A verification code was sent recently')
        self.assertEqual(len(mail.outbox), 1)

    def testSameAddressWithinCooldownKeepsCode(self):
        self.changeEmail()
        self.assertRedirects(self.changeEmail(), reverse('users:confirmEmailChange'))
        self.assertEqual(len(mail.outbox), 1)
        self.confirm()
        self.assertEmail(self.newEmail)

    def testResend(self):
        self.changeEmail()
        oldCode = self.sentCode()
        response = self.client.post(reverse('users:confirmEmailChange'), {'resend': ''}, follow=True)
        self.assertContains(response, 'A code was sent recently')
        self.assertEqual(len(mail.outbox), 1)

        self.endCooldown()
        response = self.client.post(reverse('users:confirmEmailChange'), {'resend': ''}, follow=True)
        self.assertContains(response, 'A new code has been sent')
        self.assertEqual(mail.outbox[-1].to, [self.newEmail])

        if oldCode != self.sentCode():
            self.assertEqual(self.confirm(token=oldCode).status_code, 200)
        self.confirm()
        self.assertEmail(self.newEmail)

    def testCodeForReplacedAddressRejected(self):
        self.changeEmail('first@user.com')
        firstCode = self.sentCode()
        self.endCooldown()
        self.changeEmail()

        if firstCode != self.sentCode():
            self.assertEqual(self.confirm(token=firstCode).status_code, 200)
            self.assertEmail(self.email)
        self.confirm()
        self.assertEmail(self.newEmail)

    def testRequestExpires(self):
        self.changeEmail()
        code = self.sentCode()
        session = self.client.session
        session[mfa.PENDING_EMAIL_CHANGE_SESSION_KEY]['created'] -= mfa.PENDING_EMAIL_CHANGE_LIFETIME.total_seconds() + 1
        session.save()

        response = self.client.post(reverse('users:confirmEmailChange'), {'token': code}, follow=True)
        self.assertRedirects(response, reverse('users:changeEmail'))
        self.assertContains(response, 'Your request to change your email has expired')
        self.assertEmail(self.email)

        # Can't be continued without entering the password again
        self.assertRedirects(self.confirm(resend=''), reverse('users:details'))
        self.assertEqual(len(mail.outbox), 1)

    def testOtherSessionCannotConfirm(self):
        self.changeEmail()
        otherClient = Client()
        otherClient.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')

        response = otherClient.post(reverse('users:confirmEmailChange'), {'token': self.sentCode()})
        self.assertRedirects(response, reverse('users:details'))
        self.assertEmail(self.email)

    def testAddressTakenWhileSaving(self):
        self.changeEmail()
        with patch.object(User, 'save', side_effect=IntegrityError):
            response = self.confirm()
        self.assertContains(response, 'now used by another account')
        self.assertEmail(self.email)
        self.assertEqual(len(mail.outbox), 1)

    def testNoticeFailureDoesNotBlockChange(self):
        self.changeEmail()
        with patch('users.views.sendBrandedEmail', side_effect=OSError), self.assertLogs('users.views', 'ERROR'):
            response = self.confirm()
        self.assertRedirects(response, reverse('users:details'))
        self.assertEmail(self.newEmail)

    def testWrongPasswordsLockOut(self):
        for _ in range(settings.AXES_FAILURE_LIMIT):
            self.changeEmail(password='wrong')

        self.assertEqual(self.changeEmail().status_code, 429)
        self.assertEmail(self.email)
        self.assertEqual(len(mail.outbox), 0)

    def testLoginRequired(self):
        self.client.logout()
        for name in ['users:changeEmail', 'users:confirmEmailChange']:
            with self.subTest(name=name):
                response = self.client.post(reverse(name), {'email': self.newEmail, 'currentPassword': PASSWORD, 'token': '123456'})
                self.assertRedirects(response, f"{reverse('login')}?next={reverse(name)}", fetch_redirect_response=False)
        self.assertEmail(self.email)
        self.assertEqual(len(mail.outbox), 0)

    def testCaseOnlyChange(self):
        response = self.changeEmail('USER@user.com')
        self.assertRedirects(response, reverse('users:details'))
        self.assertEmail('USER@user.com')
        self.assertTrue(self.user.emailVerified)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(EMAIL_MFA_ENABLED=False)
    def testDisabled(self):
        self.assertRedirects(self.changeEmail(), reverse('users:details'))
        self.assertEmail(self.newEmail)
        self.assertFalse(self.user.emailVerified)
        self.assertEqual(len(mail.outbox), 0)

    def testDisabledWhilePending(self):
        self.changeEmail()
        with self.settings(EMAIL_MFA_ENABLED=False):
            self.assertRedirects(self.confirm(), reverse('users:details'))
        self.assertEmail(self.email)

class Test_ErrorReportScrubbing(Base_Test_EmailMFA, TestCase):
    def testSensitiveValuesScrubbed(self):
        cookieName = mfa._deviceCookieName(self.user)
        event = {'request': {
            'cookies': {cookieName: 'sensitive', 'sessionid': 'sensitive', 'other': 'kept'},
            'data': {'currentPassword': 'sensitive', 'token': 'sensitive', 'email': 'kept'},
        }}
        SensitiveEventScrubber().scrub_event(event)

        for section, names in [('cookies', [cookieName, 'sessionid']), ('data', ['currentPassword', 'token'])]:
            for name in names:
                with self.subTest(name=name):
                    self.assertNotEqual(event['request'][section][name], 'sensitive')
        self.assertEqual(event['request']['cookies']['other'], 'kept')
        self.assertEqual(event['request']['data']['email'], 'kept')
