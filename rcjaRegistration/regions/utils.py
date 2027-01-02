from django.db.models import Q
from django.http.request import split_domain_port

from regions.models import Country, State, Region, splitCountryDomains

# Used if no country matches the domain or the field is blank on the country
SITE_DETAILS_DEFAULTS = {
    'organisationName': 'RoboCup Junior Australia',
    'organisationShortTitle': 'RCJA',
    'supportEmail': 'entersupport@robocupjunior.org.au',
    'supportEmailSubject': 'RCJA Registration System',
}

def getCountryForRequest(request):
    """
    Returns the country whose domain list matches the request host, ignoring the port, or None if no country matches.
    """
    domain, _ = split_domain_port(request.get_host())
    matches = [
        country for country in Country.objects.filter(domain__contains=domain)
        if domain in splitCountryDomains(country.domain)
    ]
    if len(matches) > 1:
        raise Country.MultipleObjectsReturned('The request domain is assigned to multiple countries.')
    return matches[0] if matches else None

def getSiteDetails(country):
    """
    Returns a dictionary of the organisation details to display for a country, which can be None, using the defaults for any that aren't set.
    """
    return {field: getattr(country, field, None) or default for field, default in SITE_DETAILS_DEFAULTS.items()}

class RegionLookupObj:
    def __init__(self, stateID, regions):
        self.id = stateID
        self.regions = regions

def getRegionsLookup(country):
    """
    Creates a list of objects with state id and a list of regions that are available for that state, for the states and regions in the country.
    """

    regionsLookup = []

    # Add blank state id with country-wide regions for when no state selected
    regionsLookup.append(RegionLookupObj('', Region.objects.filter(country=country, state=None)))

    # Add regions for each state
    for state in State.objects.filter(country=country, typeUserRegistration=True):
        regionsLookup.append(RegionLookupObj(state.id, Region.objects.filter(Q(state=None) | Q(state=state), country=country)))

    return regionsLookup
