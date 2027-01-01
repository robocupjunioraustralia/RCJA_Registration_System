import datetime

from django.db.models import Q
from django.core.exceptions import PermissionDenied, ImproperlyConfigured
from django.contrib.auth import get_permission_codename

from coordination.models import Coordinator, EventCoordinator

# What a model's eventCoordinatorPermissions apply to:
# event - objects belonging to the coordinator's event, model objects must define getEvent
# connected - objects entered in the event, model must define connectedEventLookup
# state - objects in the event's state, and country-wide objects in the event's country if the model sets
#         stateCoordinatorViewCountryWide. Models without getState only have country-wide objects
EVENT_COORDINATOR_SCOPES = ('event', 'connected', 'state')

# **********Event coordinator model declarations**********

def getEventCoordinatorScope(model):
    # Returns None or a valid scope, so misconfigured models fail loudly rather than granting the wrong access
    # Models without eventCoordinatorPermissions grant event coordinators nothing
    if not hasattr(model, 'eventCoordinatorPermissions'):
        return None

    scope = getattr(model, 'eventCoordinatorScope', None)
    if scope not in EVENT_COORDINATOR_SCOPES:
        raise ImproperlyConfigured(f'{model.__name__} must define eventCoordinatorScope as one of {EVENT_COORDINATOR_SCOPES}')

    if scope == 'connected' and not getattr(model, 'connectedEventLookup', None):
        raise ImproperlyConfigured(f'{model.__name__} must define connectedEventLookup to use the connected scope')

    return scope

def getEventCoordinatorPermissions(model, level):
    # The model's declared permissions for the level, limited to what its scope allows
    # Use this rather than calling eventCoordinatorPermissions directly
    scope = getEventCoordinatorScope(model)
    if scope is None:
        return []

    permissions = model.eventCoordinatorPermissions(level)

    # Only objects belonging to the event can be more than viewed
    if scope != 'event':
        return [permission for permission in permissions if permission == 'view']

    return permissions

def getConnectedFilter(connectedEventLookup, **eventConditions):
    """
    Q object matching objects entered in a recent event meeting all of eventConditions.
    Must be used in a single filter() call so the conditions apply to the same registration.
    """
    conditions = {f'{connectedEventLookup}__{key}': value for key, value in eventConditions.items()}
    # Access to connected objects only lasts for events from last year onwards
    conditions[f'{connectedEventLookup}__year__gte'] = datetime.date.today().year - 1
    return Q(**conditions)

def filterByPK(queryset, condition):
    # Filter using a subquery, so joins to multiple registrations or coordinators don't duplicate rows
    return queryset.filter(pk__in=queryset.model._default_manager.filter(condition).values('pk'))

# **********Queryset filtering**********

def getObjectCountry(obj):
    # Fail closed: every object used in coordinator permission checking must define getCountry
    if not hasattr(obj, 'getCountry'):
        raise ImproperlyConfigured(f'{obj.__class__.__name__} must define getCountry to be used in coordinator permission checking')
    return obj.getCountry()

def coordinatorFilterQueryset(queryset, user, statePermissionLevels, countryWideCoordinatorPermissionLevels, statePermissionsFilterLookup, countryWidePermissionsFilterLookup, countryFilterLookup, eventPermissionLevels=(), eventPermissionsFilterLookup=False, includeConnected=False):
    """
    Filters a queryset to the objects the user can access through their coordinator grants.

    Flow:
    - Deny unauthenticated, inactive and non-staff users; return everything for superusers.
    - With no lookups (inlines) return the queryset unfiltered, because access is checked against the parent object.
      AdminPermissions requires countryFilterLookup on every model admin.
    - Otherwise return the union of:
        1. All objects in countries where the user is a country-wide coordinator (state=None) with a level in countryWideCoordinatorPermissionLevels.
        2. Objects in states where the user is a state coordinator with a level in statePermissionLevels.
        3. Country-wide objects (no state, or models with no relationship to state) in countries where the user
           is a coordinator with a level in statePermissionLevels. Object level checks restrict these to view only.
        4. If includeConnected, objects entered in events the user coordinates (models with connectedEventLookup).
        5. Objects the user's event coordinator grants with a level in eventPermissionLevels apply to, see EVENT_COORDINATOR_SCOPES.
    Country is always required when filtering. The only access to another country's objects is to those
    entered in an event the user coordinates, so includeConnected must only be used for viewing.
    """

    # Check user and is authenticated
    # Queryset filtering should not be attempted for users not logged in.
    if user is None or not user.is_authenticated:
        raise PermissionDenied

    # Check user is active. Queryset filtering should not be attempted for inactive users.
    if not (user.is_active and user.is_staff):
        raise PermissionDenied

    # Return complete queryset if super user
    if user.is_superuser:
        return queryset

    # If no filtering applied return base queryset
    # Only valid for inlines, where access is checked against the parent object
    if not countryFilterLookup:
        if statePermissionsFilterLookup or countryWidePermissionsFilterLookup:
            raise ImproperlyConfigured('countryFilterLookup must be defined when statePermissionsFilterLookup or countryWidePermissionsFilterLookup is defined')
        return queryset

    coordinators = user.coordinator_set.all()

    # Country-wide coordinator filtering
    # All objects in countries where the user is a country-wide coordinator with permissions to this model
    countryWideCoordinatorQueryset = queryset.filter(**{
        f'{countryFilterLookup}__in': coordinators.filter(state=None, permissionLevel__in=countryWideCoordinatorPermissionLevels).values_list('country', flat=True),
    })

    # State filtering
    stateQueryset = queryset.none()
    if statePermissionsFilterLookup:
        stateQueryset = queryset.filter(**{
            f'{statePermissionsFilterLookup}__in': coordinators.filter(permissionLevel__in=statePermissionLevels),
        })

    # Country-wide object filtering
    # Country-wide objects in countries where the user is a coordinator with permissions to this model
    # Models without a state filter lookup have no relationship to state, so all objects are country-wide
    countryWideObjectQueryset = queryset.none()
    if countryWidePermissionsFilterLookup or not statePermissionsFilterLookup:
        countryWideFilter = {
            f'{countryFilterLookup}__in': coordinators.filter(permissionLevel__in=statePermissionLevels).values_list('country', flat=True),
        }
        if countryWidePermissionsFilterLookup:
            countryWideFilter[countryWidePermissionsFilterLookup] = None
        countryWideObjectQueryset = queryset.filter(**countryWideFilter)

    # Each source of access only ever adds to the results
    filteredQueryset = countryWideCoordinatorQueryset | stateQueryset | countryWideObjectQueryset

    # Connected object filtering, for state and country-wide coordinators
    # Objects entered in an event in the coordinator's state or country, wherever the object itself is from
    connectedEventLookup = getattr(queryset.model, 'connectedEventLookup', None)
    if includeConnected and connectedEventLookup:
        stateCoordinators = coordinators.exclude(state=None).filter(permissionLevel__in=statePermissionLevels)
        countryWideCountries = coordinators.filter(state=None, permissionLevel__in=countryWideCoordinatorPermissionLevels).values_list('country', flat=True)
        filteredQueryset |= filterByPK(queryset,
            getConnectedFilter(connectedEventLookup, state__coordinator__in=stateCoordinators) |
            getConnectedFilter(connectedEventLookup, state__country__in=countryWideCountries)
        )

    # Event coordinator filtering, which depends on the model's scope
    if eventPermissionLevels:
        scope = getEventCoordinatorScope(queryset.model)
        eventCoordinators = user.eventcoordinator_set.filter(permissionLevel__in=eventPermissionLevels)

        # Objects linked to the coordinator's event: entered in it (connected), or matched by the admin's lookup
        if scope == 'connected':
            if includeConnected:
                filteredQueryset |= filterByPK(queryset, getConnectedFilter(connectedEventLookup, eventcoordinator__in=eventCoordinators))

        elif eventPermissionsFilterLookup:
            filteredQueryset |= filterByPK(queryset, Q(**{f'{eventPermissionsFilterLookup}__in': eventCoordinators}))

        # Country-wide objects, following the same rules as for state coordinators above
        if scope == 'state' and getattr(queryset.model, 'stateCoordinatorViewCountryWide', False) and (countryWidePermissionsFilterLookup or not statePermissionsFilterLookup):
            countryWideFilter = {
                f'{countryFilterLookup}__in': eventCoordinators.values_list('event__state__country', flat=True),
            }
            if countryWidePermissionsFilterLookup:
                countryWideFilter[countryWidePermissionsFilterLookup] = None
            filteredQueryset |= queryset.filter(**countryWideFilter)

    return filteredQueryset.distinct()

def selectedCountryFilterQueryset(cls, queryset, user):
    countryFilterLookup = getattr(cls, 'countryFilterLookup', None)
    if countryFilterLookup and user.currentlySelectedAdminCountry:
        queryset = queryset.filter(**{
            countryFilterLookup: user.currentlySelectedAdminCountry.id,
        })
    return queryset

def selectedFilterQueryset(cls, queryset, user):
    selectedFilterDict = {}

    stateSelectedFilterLookup = getattr(cls, 'stateSelectedFilterLookup', None)
    if stateSelectedFilterLookup and user.currentlySelectedAdminState:
        selectedFilterDict[stateSelectedFilterLookup] = user.currentlySelectedAdminState

    yearSelectedFilterLookup = getattr(cls, 'yearSelectedFilterLookup', None)
    if yearSelectedFilterLookup and user.currentlySelectedAdminYear:
        selectedFilterDict[yearSelectedFilterLookup] = user.currentlySelectedAdminYear

    return queryset.filter(**selectedFilterDict)

# **********Object level permission checks**********

def isCountryWideObject(model, obj):
    # Country-wide objects belong to a country but not to a state within it
    # Non super users won't have access unless stateCoordinatorPermissions() is defined

    # Models without getState have no relationship to state, so all objects are country-wide
    # Use model (rather than obj) in case obj is none, checking if getState is defined on the class
    if not hasattr(model, 'getState'):
        return True

    # Models with getState() but with a blank state are country-wide
    if hasattr(obj, 'getState') and obj.getState() is None:
        return True

    return False

def checkCoordinatorPermission(request, model, obj, permission):
    """
    Object level check of whether the user has a permission ('add', 'view', 'change', 'delete') for obj.
    obj may be None (model level check, e.g. changelist or add page) or, for an inline, the parent object.

    Flow:
    - Deny unauthenticated, inactive and non-staff users; allow superusers.
    - Require the Django model permission, which is derived from all of the user's coordinator grants.
    - Allow if any one of the user's grants gives the permission for this object:
      a state or country-wide coordinator, view of an object entered in their events, or an event coordinator.
    """
    # Check user exists and is authenticated
    # Should probably never be passed request.user = None but better to check
    if request.user is None or not request.user.is_authenticated:
        return False

    # Check user is active. Should be covered by Django checks, but additional safety.
    if not (request.user.is_active and request.user.is_staff):
        return False

    # Return true if super user
    if request.user.is_superuser:
        return True

    # Check has Django permission
    codename = get_permission_codename(permission, model._meta)
    if not request.user.has_perm(f'{model._meta.app_label}.{codename}'):
        return False

    return (
        checkStateAndCountryCoordinatorPermission(request, model, obj, permission)
        or checkStateAndCountryConnectedViewPermission(request, model, obj, permission)
        or checkEventCoordinatorPermission(request, model, obj, permission)
    )

def isConnected(obj, **eventConditions):
    # Whether obj is entered in a recent event meeting eventConditions
    connectedEventLookup = getattr(obj, 'connectedEventLookup', None)
    if not connectedEventLookup or obj.pk is None:
        return False

    return type(obj)._default_manager.filter(getConnectedFilter(connectedEventLookup, **eventConditions), pk=obj.pk).exists()

def checkStateAndCountryConnectedViewPermission(request, model, obj, permission):
    # State and country-wide coordinators can view objects entered in their events, wherever the object is from
    if permission != 'view' or obj is None or not getattr(model, 'connectedEventLookup', None):
        return False

    # Find which of the user's coordinator grants have a level that can view this model
    stateCoordinators = []
    countryWideCountries = []
    for coordinator in request.user.coordinator_set.all():
        permissions = model.stateCoordinatorPermissions
        if coordinator.state_id is None:
            permissions = getattr(model, 'countryWideCoordinatorPermissions', permissions)

        if permission not in permissions(coordinator.permissionLevel):
            continue

        if coordinator.state_id is None:
            countryWideCountries.append(coordinator.country_id)
        else:
            stateCoordinators.append(coordinator.pk)

    # Then check whether the object is entered in an event covered by one of those grants
    return (
        (bool(stateCoordinators) and isConnected(obj, state__coordinator__in=stateCoordinators))
        or (bool(countryWideCountries) and isConnected(obj, state__country__in=countryWideCountries))
    )

def checkEventCoordinatorPermission(request, model, obj, permission):
    """
    Whether one of the user's EventCoordinator grants gives the permission for obj. Callers must check the user first.
    Object level equivalent of the event coordinator filtering in coordinatorFilterQueryset.
    """
    scope = getEventCoordinatorScope(model)
    if scope is None:
        return False

    # Only grants with a level giving this permission are considered further
    eventCoordinators = [
        coordinator for coordinator in request.user.eventcoordinator_set.select_related('event__state__country')
        if permission in getEventCoordinatorPermissions(model, coordinator.permissionLevel)
    ]
    if not eventCoordinators:
        return False

    if obj is None:
        return True

    if scope == 'event':
        # obj may be an inline parent, which must itself belong to the event
        event = obj.getEvent() if hasattr(obj, 'getEvent') else None
        return event is not None and any(coordinator.event_id == event.pk for coordinator in eventCoordinators)

    if scope == 'connected':
        return isConnected(obj, eventcoordinator__in=[coordinator.pk for coordinator in eventCoordinators])

    # State scope: the event must be in the object's country, and in its state unless the object is country-wide
    objCountry = getObjectCountry(obj)
    eventCoordinators = [coordinator for coordinator in eventCoordinators if coordinator.event.state.country == objCountry]

    if isCountryWideObject(model, obj):
        return bool(eventCoordinators) and getattr(model, 'stateCoordinatorViewCountryWide', False)

    return any(coordinator.event.state == obj.getState() for coordinator in eventCoordinators)

def checkStateAndCountryCoordinatorPermission(request, model, obj, permission):
    """
    Whether one of the user's Coordinator grants gives the permission for obj. Callers must check the user first.

    Flow:
    - Allow country-wide coordinators of the object's country (any country-wide coordinator if obj is None)
      using countryWideCoordinatorPermissions, falling back to stateCoordinatorPermissions.
    - Country-wide objects: other coordinators may only view, if the model sets stateCoordinatorViewCountryWide
      and they have a coordinator in the object's country whose level grants view.
    - If obj is None nothing further can be checked, so allow.
    - Otherwise allow state coordinators of the object's state using stateCoordinatorPermissions.
    """
    # For an admin inline, obj is the parent so country and state are checked against the parent
    objCountry = getObjectCountry(obj) if obj is not None else None

    # Check country-wide coordinator permissions
    # If obj is None any country-wide coordinator with the permission passes, querysets are filtered to the coordinator's countries
    countryWideCoordinators = request.user.coordinator_set.filter(state=None)
    if obj is not None:
        countryWideCoordinators = countryWideCoordinators.filter(country=objCountry)
    for coordinator in countryWideCoordinators:
        statePermissions = model.stateCoordinatorPermissions # Default to state permissions if countryWideCoordinatorPermissions not defined
        if permission in getattr(model, 'countryWideCoordinatorPermissions', statePermissions)(coordinator.permissionLevel):
            return True

    # Check for country-wide objects
    # Country-wide coordinator editing country-wide objects is handled above. This is only for state coordinators, who can only view country-wide objects
    # They can only view country-wide objects in a country where they have a coordinator with the view permission in stateCoordinatorPermissions
    if isCountryWideObject(model, obj):
        if not (permission == 'view' and getattr(model, 'stateCoordinatorViewCountryWide', False)):
            return False

        # Already tested that has the Django permission and can't do any further checks
        if obj is None:
            return True

        for coordinator in request.user.coordinator_set.filter(country=objCountry):
            if permission in model.stateCoordinatorPermissions(coordinator.permissionLevel):
                return True
        return False

    # Return True if object is None
    # Already tested that has the Django permission and can't do any further checks
    if obj is None:
        return True

    # State coordinator check
    # Check state coordinator permissions
    for coordinator in request.user.coordinator_set.filter(state=obj.getState()):
        if permission in model.stateCoordinatorPermissions(coordinator.permissionLevel):
            return True

    # If nothing granting access, return False
    return False

def checkCoordinatorPermissionLevel(request, obj, permisisonLevels):
    """
    Returns True if:
    - user is super user
    - user is country-wide coordinator of specified permission level for the country of specified object
    - user has a permission level in the supplied permissionLevels for the state of specified object
    """
    # Check user exists and is authenticated
    # Should probably never be passed request.user = None but better to check
    if request.user is None or not request.user.is_authenticated:
        return False

    # Check user is active. Should be covered by Django checks, but additional safety.
    if not (request.user.is_active and request.user.is_staff):
        return False

    # Return true if super user
    if request.user.is_superuser:
        return True

    # Strict check = obj must not be None
    if obj is None:
        return False

    # Strict check = obj must have a State
    if not hasattr(obj, 'getState'):
        return False

    # Check coordinator object
    # Check for both country-wide coordinator (state=None) and state coordinator (state=obj.getState())
    return request.user.coordinator_set.filter(Q(state=None) | Q(state=obj.getState()), country=getObjectCountry(obj), permissionLevel__in=permisisonLevels).exists()

# **********Permission level lookup**********

def getFilteringPermissionLevels(objectModel, permissions, permissionLevelOverride=None):
    def reversePermissionsBase(permissionModel, objectModel, permissionsLookupName, permissions):
        levels = []
        for level in permissionModel.permissionLevelOptions:
            for permission in permissions:
                if permission in getattr(objectModel, permissionsLookupName)(level[0]):
                    levels.append(level[0])
        return levels

    def reverseStatePermisisons(objectModel, permissions):
        return reversePermissionsBase(Coordinator, objectModel, 'stateCoordinatorPermissions', permissions)

    def reverseCountryWidePermissions(objectModel, permissions):
        if not hasattr(objectModel, 'countryWideCoordinatorPermissions'):
            return reverseStatePermisisons(objectModel, permissions)
        
        return reversePermissionsBase(Coordinator, objectModel, 'countryWideCoordinatorPermissions', permissions)

    # Need to use ternary to check for None and not just anything that evaluates to false, such as an empty list
    statePermissionLevels = permissionLevelOverride if permissionLevelOverride is not None else reverseStatePermisisons(objectModel, permissions)
    countryWideCoordinatorPermissionLevels = permissionLevelOverride if permissionLevelOverride is not None else reverseCountryWidePermissions(objectModel, permissions)

    return statePermissionLevels, countryWideCoordinatorPermissionLevels

def getEventFilteringPermissionLevels(model, permissions):
    return [
        level for level, _ in EventCoordinator.permissionLevelOptions
        if set(permissions) & set(getEventCoordinatorPermissions(model, level))
    ]
