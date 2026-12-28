from events.models import Year
from django.conf import settings
from django.utils.functional import SimpleLazyObject

from regions.utils import getCountryForRequest, getSiteDetails

def environmentContext(request):
    """ Add tag to header depending on environment """
    if settings.ENVIRONMENT == 'production':
        environment = None
    else:
        environment = settings.ENVIRONMENT.upper()
    return {"environment": environment}

def domainCountryContext(request):
    """ Add the country matching the request domain and its site details, lazy so only queried on pages that use them """
    domainCountry = SimpleLazyObject(lambda: getCountryForRequest(request))
    return {
        "domainCountry": domainCountry,
        "siteDetails": SimpleLazyObject(lambda: getSiteDetails(domainCountry)),
    }
