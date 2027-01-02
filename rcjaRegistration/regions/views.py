from django.http import JsonResponse
from django.templatetags.static import static
from django.urls import reverse

from .utils import getCountryForRequest, getSiteDetails

def webManifest(request):
    """Web app manifest, defines the name and icon used when the site is added to a phone home screen"""
    country = getCountryForRequest(request)

    if country and country.squareLogo:
        icons = [
            {'src': country.squareLogo.url, 'sizes': 'any'},
        ]
    else:
        icons = [
            {'src': static('android-chrome-192x192.png'), 'sizes': '192x192', 'type': 'image/png'},
            {'src': static('android-chrome-256x256.png'), 'sizes': '256x256', 'type': 'image/png'},
        ]

    return JsonResponse({
        'name': getSiteDetails(country)['organisationName'],
        'icons': icons,
        'start_url': reverse('events:dashboard'),
        'theme_color': '#ffffff',
        'background_color': '#ffffff',
        'display': 'standalone',
    }, content_type='application/manifest+json')
