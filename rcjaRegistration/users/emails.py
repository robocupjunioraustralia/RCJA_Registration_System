"""
Account emails, branded for the user's home country.

The branding never depends on the domain of the request, so that an email triggered by someone else from another
domain looks the same as the user normally receives.
"""
from email.utils import formataddr, parseaddr

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from regions.utils import getSiteDetails

def sendBrandedEmail(user, toEmail, subject, templateName, context):
    """
    Sends the templates/emails/<templateName> txt and html templates. The organisation name is prefixed to the subject.
    """
    country = user.homeCountry
    siteDetails = getSiteDetails(country)
    subject = f"{siteDetails['organisationName']} {subject}"
    context = {
        **context,
        'user': user,
        'subject': subject,
        'siteDetails': siteDetails,
        'logoURL': country.logo.url if country.logo else None,
    }

    message = EmailMultiAlternatives(
        subject=subject,
        body=render_to_string(f'emails/{templateName}.txt', context),
        from_email=formataddr((siteDetails['organisationName'], parseaddr(settings.DEFAULT_FROM_EMAIL)[1])),
        to=[toEmail],
        reply_to=[siteDetails['supportEmail']],
    )
    message.attach_alternative(render_to_string(f'emails/{templateName}.html', context), 'text/html')
    message.send()
