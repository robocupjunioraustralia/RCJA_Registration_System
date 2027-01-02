"""
Email multi factor authentication.

A user who needs to enter a code is not logged in until the code is verified, in the meantime the login is
held in the session as a pending login. This means nothing else in the site needs to know about MFA.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login, logout
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import constant_time_compare, get_random_string, salted_hmac
from django.views.decorators.debug import sensitive_variables

from .emails import sendBrandedEmail
from .models import User, EmailVerificationCode

logger = logging.getLogger(__name__)

CODE_LENGTH = 6
PENDING_LOGIN_SESSION_KEY = 'emailMFAPendingLogin'
PENDING_LOGIN_LIFETIME = timedelta(minutes=30)
PENDING_EMAIL_CHANGE_SESSION_KEY = 'emailMFAPendingEmailChange'
PENDING_EMAIL_CHANGE_LIFETIME = timedelta(minutes=30)
DEVICE_COOKIE_SALT = 'users.mfa.trustedDeviceCookie'
DEVICE_COOKIE_PREFIX = 'trustedDevice_' # Scrubbed from error reports by rcjaRegistration/sentryScrubber.py

# sendCode results
SENT = 'sent'
COOLDOWN = 'cooldown'
LIMIT_REACHED = 'limitReached'
FAILED = 'failed'

def _hash(purpose, value):
    return salted_hmac(f'users.mfa.{purpose}', value, algorithm='sha256').hexdigest()

# *****Codes*****

@sensitive_variables('token', 'value')
def _hashCode(user, purpose, email, token):
    value = f'{user.pk}:{purpose}:{email}:{token}'
    return _hash('code', value)

@sensitive_variables('token')
def sendCode(user, purpose, email):
    """
    Emails a new code to the address, replacing any previous code for the purpose, subject to the send limits.
    """
    now = timezone.now()

    with transaction.atomic():
        record, _ = EmailVerificationCode.objects.select_for_update().get_or_create(
            user=user,
            purpose=purpose,
            defaults={'email': email, 'expires': now, 'windowStart': now},
        )

        if now - record.windowStart >= timedelta(days=1):
            record.windowStart = now
            record.sendCount = 0

        # Applies to any address and to cancelled requests, so that neither can be used to send codes faster
        cooldown = timedelta(seconds=settings.EMAIL_MFA_RESEND_COOLDOWN)
        if record.sentAt and now - record.sentAt < cooldown:
            return COOLDOWN

        if record.sendCount >= settings.EMAIL_MFA_MAX_CODES_PER_DAY:
            return LIMIT_REACHED

        token = get_random_string(CODE_LENGTH, allowed_chars='0123456789')
        record.email = email
        record.codeHash = _hashCode(user, purpose, email, token)
        record.expires = now + timedelta(seconds=settings.EMAIL_MFA_CODE_LIFETIME)
        record.attempts = 0
        record.sentAt = now
        record.sendCount += 1
        record.save()

    try:
        sendBrandedEmail(user, email, 'verification code', 'verificationCode', {
            'token': token,
            'isEmailChange': purpose == EmailVerificationCode.EMAIL_CHANGE,
            'lifetimeMinutes': settings.EMAIL_MFA_CODE_LIFETIME // 60,
        })
    except Exception:
        logger.exception('Failed to send verification code email to user %s', user.pk)
        # Expire the code as error reports may contain it. Allow an immediate retry that doesn't count towards the limit
        EmailVerificationCode.objects.filter(pk=record.pk).update(expires=timezone.now(), sentAt=None, sendCount=F('sendCount') - 1)
        return FAILED

    return SENT

@sensitive_variables('token')
def checkCode(user, purpose, email, token):
    """
    Returns True if the code is correct. A code can only be used once and allows a limited number of attempts.
    """
    codes = EmailVerificationCode.objects.filter(user=user, purpose=purpose, email=email)

    # Count the attempt before checking so that concurrent requests can't exceed the limit
    if not codes.filter(
        expires__gt=timezone.now(),
        attempts__lt=settings.EMAIL_MFA_CODE_ATTEMPTS,
    ).exclude(codeHash='').update(attempts=F('attempts') + 1):
        return False

    record = codes.first()
    if record is None or not constant_time_compare(record.codeHash, _hashCode(user, purpose, email, token)):
        return False

    # The record is kept so that using a code doesn't reset the send limit. Clearing sentAt ends the cooldown
    used = codes.filter(codeHash=record.codeHash).update(codeHash='', sentAt=None)
    return bool(used)

def hasOutstandingCode(user, purpose, email):
    """
    Returns True if a code has been sent to the address that hasn't been used or cancelled. It may have expired.
    """
    return EmailVerificationCode.objects.filter(user=user, purpose=purpose, email=email).exclude(codeHash='').exists()

# *****Pending login*****

def startPendingLogin(request, user, nextURL):
    """
    Records that the user has passed the password check and emails them a code. Does not log the user in.
    """
    if request.user.is_authenticated:
        logout(request)

    request.session.cycle_key()
    request.session[PENDING_LOGIN_SESSION_KEY] = {
        'userPK': user.pk,
        'backend': user.backend,
        'authHash': user.get_session_auth_hash(),
        'next': nextURL,
        'created': timezone.now().timestamp(),
    }

    return sendCode(user, EmailVerificationCode.LOGIN, user.email)

def getPendingLogin(request):
    """
    Returns the user and pending login details, or (None, None) if there is no valid pending login.
    """
    pending = request.session.get(PENDING_LOGIN_SESSION_KEY)
    if pending is None:
        return None, None

    user = User.objects.filter(pk=pending['userPK'], is_active=True).first()
    expired = timezone.now().timestamp() - pending['created'] > PENDING_LOGIN_LIFETIME.total_seconds()

    # The auth hash changes if the password is changed
    if user is None or expired or not constant_time_compare(pending['authHash'], user.get_session_auth_hash()):
        cancelPendingLogin(request)
        return None, None

    return user, pending

def cancelPendingLogin(request):
    request.session.pop(PENDING_LOGIN_SESSION_KEY, None)

def completeLogin(request, user, pending):
    cancelPendingLogin(request)
    user.emailVerified = True
    user.save(update_fields=['emailVerified'])
    login(request, user, backend=pending['backend'])

# *****Pending email change*****

def startPendingEmailChange(request, email):
    """
    Records that the user has passed the password check to change their email to the address.
    Held in the session so that only the session that entered the password can confirm the change.
    """
    request.session[PENDING_EMAIL_CHANGE_SESSION_KEY] = {
        'email': email,
        'created': timezone.now().timestamp(),
    }

def getPendingEmailChange(request):
    """
    Returns the address the user is changing their email to, or None if there is no valid pending change.
    """
    pending = request.session.get(PENDING_EMAIL_CHANGE_SESSION_KEY)
    if pending is None:
        return None

    expired = timezone.now().timestamp() - pending['created'] > PENDING_EMAIL_CHANGE_LIFETIME.total_seconds()

    # The code is no longer outstanding if the change was cancelled or replaced by a request for another address
    if expired or not hasOutstandingCode(request.user, EmailVerificationCode.EMAIL_CHANGE, pending['email']):
        cancelPendingEmailChange(request)
        return None

    return pending['email']

def cancelPendingEmailChange(request):
    request.session.pop(PENDING_EMAIL_CHANGE_SESSION_KEY, None)

# *****Trusted devices*****

def _deviceCookieName(user):
    # A cookie per user so that more than one user can trust a shared computer
    return f"{DEVICE_COOKIE_PREFIX}{_hash('trustedDeviceName', str(user.pk))[:16]}"

def _deviceValue(user):
    # Includes the password hash and email so that changing either revokes trust
    return _hash('trustedDevice', f'{user.pk}:{user.password}:{user.email.lower()}')

def isTrustedDevice(request, user):
    value = request.get_signed_cookie(
        _deviceCookieName(user),
        default=None,
        salt=DEVICE_COOKIE_SALT,
        max_age=settings.EMAIL_MFA_TRUSTED_DEVICE_AGE,
    )
    return value is not None and constant_time_compare(value, _deviceValue(user))

def setTrustedDevice(request, response, user):
    response.set_signed_cookie(
        _deviceCookieName(user),
        _deviceValue(user),
        salt=DEVICE_COOKIE_SALT,
        max_age=settings.EMAIL_MFA_TRUSTED_DEVICE_AGE,
        httponly=True,
        # is_secure is False behind a proxy that terminates HTTPS unless USE_PROXY is set
        secure=settings.SESSION_COOKIE_SECURE or request.is_secure(),
        samesite='Lax',
    )
