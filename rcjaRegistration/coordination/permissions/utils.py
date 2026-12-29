from django.db.models import Q
from django.core.exceptions import PermissionDenied, ImproperlyConfigured
from django.contrib.auth import get_permission_codename

from coordination.models import Coordinator

def getObjectCountry(obj):
    # Fail closed: every object used in coordinator permission checking must define getCountry
    if not hasattr(obj, 'getCountry'):
        raise ImproperlyConfigured(f'{obj.__class__.__name__} must define getCountry to be used in coordinator permission checking')
    return obj.getCountry()

def coordinatorFilterQueryset(queryset, user, statePermissionLevels, countryWideCoordinatorPermissionLevels, statePermissionsFilterLookup, countryWidePermissionsFilterLookup, countryFilterLookup):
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
    Country is always required when filtering, so no grant gives access to another country's objects.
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

    return (countryWideCoordinatorQueryset | stateQueryset | countryWideObjectQueryset).distinct()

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
        selectedFilterDict[f'{yearSelectedFilterLookup}__year'] = user.currentlySelectedAdminYear

    return queryset.filter(**selectedFilterDict)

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
    - Allow country-wide coordinators of the object's country (any country-wide coordinator if obj is None)
      using countryWideCoordinatorPermissions, falling back to stateCoordinatorPermissions.
    - Country-wide objects: other coordinators may only view, if the model sets stateCoordinatorViewCountryWide
      and they have a coordinator in the object's country whose level grants view.
    - If obj is None nothing further can be checked, so allow.
    - Otherwise allow state coordinators of the object's state using stateCoordinatorPermissions.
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
