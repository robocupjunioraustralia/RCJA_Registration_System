from events.models import Year
from django.conf import settings

def yearsContext(request):
    return {
        # TODO: Permissions check: filter years based on user's permissions
        'years': Year.objects.order_by('-year').values_list('year', flat=True).distinct(),
    }

def environmentContext(request):
    """ Add tag to header depending on environment """
    if settings.ENVIRONMENT == 'production':
        environment = None
    else:
        environment = settings.ENVIRONMENT.upper()
    return {"environment": environment}
