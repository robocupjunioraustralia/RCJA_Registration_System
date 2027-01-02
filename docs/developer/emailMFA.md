# Email MFA

A password login also needs a 6 digit code emailed to the user when:

- the account is new,
- `User.emailVerified` is False (all accounts that existed before this feature, and after an admin changes an email), or
- the browser isn't a trusted device.

`User.mobileNumberVerified` is not used.

## How it works

The user is **not logged in** until the code is verified. The login is held in the session as a pending login
(`users/mfa.py`), so `@login_required`, the admin and API session authentication need nothing extra.

Any new way of logging a user in must go through `mfa.startPendingLogin` rather than calling `login()`.

| Path | Behaviour |
| --- | --- |
| `/accounts/login/` | Trusted device logs in, otherwise `/accounts/verify` |
| `/accounts/signup` | Goes to `/accounts/verify`, then My Details |
| Password reset link | Logs in and sets `emailVerified`, without trusting the device |
| `/admin/login/` | Does not accept credentials, sends the user to the main login |
| API tokens | Not affected |

Codes are stored only as a keyed hash in `EmailVerificationCode`, can be used once, and are limited by the settings below.

A trusted device is a signed cookie, separate for each user and domain. It stops being accepted after 30 days or when
the user's password or email changes. To revoke someone's devices, set a new password for them.
"Force password change" alone does not revoke them until the user changes the password.

The email address is read only on My Details. It is changed on a separate page (`/accounts/email/change`) which needs
the current password. The email only changes once a code sent to the new address is entered, and the old address is
then notified. With MFA disabled the password is still needed but the email changes immediately.

Account emails (code, email changed, password reset) are branded for the user's **home country**, whichever domain
triggered them. The password reset link also uses the home country's domain. Templates are in `templates/emails`.
Each country domain must be in `ALLOWED_HOSTS`.

## Settings

| Setting | Default |
| --- | --- |
| `EMAIL_MFA_ENABLED` (environment variable) | True |
| `EMAIL_MFA_CODE_LIFETIME` | 10 minutes |
| `EMAIL_MFA_CODE_ATTEMPTS` | 5 per code |
| `EMAIL_MFA_RESEND_COOLDOWN` | 60 seconds |
| `EMAIL_MFA_MAX_CODES_PER_DAY` | 10 per user, separately for login and email change |
| `EMAIL_MFA_TRUSTED_DEVICE_AGE` | 30 days |

With `DEV_SETTINGS` on, emails including codes are printed to the console.

## Problems

- **Email delivery is down and no one can log in:** set `EMAIL_MFA_ENABLED=False` and restart. Logging in then only
  needs the password. Turn it back on once email works.
- **A user has hit the daily code limit:** a password reset logs them in without a code.
