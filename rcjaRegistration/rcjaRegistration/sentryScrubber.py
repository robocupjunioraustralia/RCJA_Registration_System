from sentry_sdk.scrubber import EventScrubber
from sentry_sdk.utils import AnnotatedValue

# Lower case. Must include the prefix of the trusted device cookie, users.mfa.DEVICE_COOKIE_PREFIX
SENSITIVE_NAME_PREFIXES = ('trusteddevice_',)
SENSITIVE_NAME_PARTS = ('password',)

class SensitiveEventScrubber(EventScrubber):
    """
    The default scrubber only removes values with an exact name, which misses the trusted device cookie
    (named per user) and password fields such as currentPassword.
    """
    def scrub_dict(self, d):
        super().scrub_dict(d)
        if not isinstance(d, dict):
            return

        for key in d:
            if not isinstance(key, str):
                continue
            name = key.lower()
            if name.startswith(SENSITIVE_NAME_PREFIXES) or any(part in name for part in SENSITIVE_NAME_PARTS):
                d[key] = AnnotatedValue.substituted_because_contains_sensitive_data()
