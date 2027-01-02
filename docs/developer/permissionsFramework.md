# Permissions Framework

The coordination app builds on the built-in Django permissions to provide a powerful framework for providing limited admin access to users based on role, country and state. A user can be given permissions by either:
- Granting them superuser status - this is a very powerful role that should be only given to a small number of system administrators. Superusers have unrestricted access across all countries.
- Creating a Coordinator object for the user, which is assigned a country, optionally a state within that country, and a permissions level. Assigning a Coordinator Full permissions is preferred to giving them superuser status, as it provides all of the same business permissions but without some potentially destructive admin powers.

A coordinator can be either a country-wide coordinator (state = None) or a state level coordinator. A country-wide coordinator can manage all states in their country as well as perform some country-wide actions, such as editing some country-wide objects. A coordinator can only view objects in another country where they are users or schools entered in their events (see [Users and schools entered in events](#users-and-schools-entered-in-events)). A user may have multiple coordinator objects, including in different countries, and their access is the union of those grants.

The setting of Django permissions is handled by the Coordinator app and is disabled in the frontend. Django permissions are derived from all of a user's coordinator objects, so they are an additional check and not a substitute for the country and state checks below.

Selected state and year in the admin are presentation filters only and never grant access.

## Event coordinators

An `EventCoordinator` gives a user access to a single event, with a permission level of Full or View all. They are added through the inline on the event admin by superusers and by state and country-wide coordinators with the Full or Event manager level. Only users the person appointing can view in the admin can be selected. A user can be both a coordinator and an event coordinator, and their access is the union of the grants.

Access is defined per model by `eventCoordinatorPermissions`, which takes the event coordinator's permission level. Models without it grant event coordinators nothing. Change the levels by editing these methods; `eventScopeViewPermissions` and `eventScopeEditPermissions` in `common/models.py` cover the usual cases.

Every model that defines `eventCoordinatorPermissions` must also define `eventCoordinatorScope`:

| Scope | Objects granted | Requirements | Maximum permission |
| ------------- | ------------- | ------------- | ------------- |
| `event` | Objects belonging to the event | `getEvent` on the model, `eventPermissionsFilterLookup` on the admin | Any |
| `connected` | Objects entered in the event | `connectedEventLookup` on the model | View |
| `state` | Objects in the event's state, and country-wide objects in the event's country if the model sets `stateCoordinatorViewCountryWide`. Models with no relationship to state only have country-wide objects | `getState` on the model and `eventPermissionsFilterLookup` on the admin if the model has a relationship to state | View |

Permissions other than view are ignored for all scopes except `event`.

- `eventPermissionsFilterLookup` is defined on the admin and is the relationship to the event coordinator using double underscore notation.
- Users who can only change an event as an event coordinator can't change its state or year. This is handled in `EventAdmin.get_readonly_fields`.
- A `filteringPermissionLevels` or `permissionLevels` override refers to coordinator levels, so event coordinators are granted nothing where one is used.

## Users and schools entered in events

A visitor from another state or country can be entered in an event, so all coordinators (state, country-wide and event) can view the users, schools, campuses and question responses of those entered in their events. This is the only access to another country's objects.

- The access is view only.
- It only applies to events from last year onwards.
- It applies to coordinator levels which grant view on the model.
- `connectedEventLookup` on the model is the relationship to the event, for example `baseeventattendance__event`.
- Selecting a country in the admin hides visitors from other countries, the same as other objects from those countries.

Because connected objects are view only, they are not included when filtering foreign key choices or autocompletes. Fields which must be able to keep or select them use `fkFilterAllViewableFields` on the admin, which limits a field's choices to objects the user can view, plus the saved value. An event coordinator can therefore only select mentors and schools already entered in their events.

Bulk actions only check permissions for the model, so actions which change objects must pass the queryset through `filterBulkChangeQueryset`.

## Country scoping

Every model with coordinator permissions belongs to exactly one country:
- Every model that defines `stateCoordinatorPermissions` must define `getCountry`, returning the object's country.
- Every model admin that inherits from `AdminPermissions` must define `countryFilterLookup`, the relationship to country using double underscore notation. It must follow the same path as `getCountry`.

Permission checks fail closed: if `getCountry` is missing an `ImproperlyConfigured` exception is raised, and filtering a queryset without `countryFilterLookup` raises `ImproperlyConfigured` for all users including superusers.

Inlines do not need `countryFilterLookup` because their permissions are checked against the parent object, which must define `getCountry`.

When an object is saved through a model admin that inherits from `AdminPermissions`, the add or change permission is checked again against the object as it will be saved. This prevents a coordinator saving an object into a country or state they don't have access to, including by changing an unfiltered field or leaving state blank.

## Simple state based permissions

The minimum required to implement state based permissions on a model is to:
- define `stateCoordinatorPermissions` on the model
- define `getState` and `getCountry` on the model
- Inherit from `AdminPermissions` for the admin
- Define `statePermissionsFilterLookup` and `countryFilterLookup` on the admin

To filter foreign key fields that link to the model, you must include the foreign key field in `fkFilterFields` on the ModelAdmin for the model with the field.

To filter the autocomplete results for fields that link to the model, you must include the model with the foreign key in `autocompleteFilters`.

## Country-wide objects

Country-wide objects belong to a country but not to a particular state within it. They are either objects of a model with no relationship to state, or objects whose state is None.

To provide state coordinators permissions on a model it is necessary to define `stateCoordinatorPermissions` on the model, even if the model is country-wide. If the admin inherits from `AdminPermissions` you must also define `stateCoordinatorViewCountryWide = True` on the model. Inheriting from `AdminPermissions` is optional where the model is only country-wide, but it is recommended to inherit from `AdminPermissions` so that future changes are enforced.

By default superusers can edit country-wide objects and country-wide coordinator permissions are defined by `stateCoordinatorPermissions`. To provide country-wide coordinators with additional permissions or if `stateCoordinatorPermissions` is not defined you must define `countryWideCoordinatorPermissions`.

Country-wide coordinators can access country-wide objects in their own country only. State coordinators can only view country-wide objects in a country where they have a coordinator object whose permission level grants view.

There are three possible scenarios for country-wide objects:
- Only superusers have access. Don't define `stateCoordinatorPermissions`, `getState`, `getCountry` or any other permissions method. Don't inherit from `AdminPermissions`. Superuser only access is the default.
- Model has no connection to state. Don't define `getState`, don't define `countryWidePermissionsFilterLookup` or `statePermissionsFilterLookup` (is impossible to do so anyway). Must define `getCountry` and `countryFilterLookup`. For state coordinators to view must define `stateCoordinatorPermissions` and if want country-wide coordinators to be able to edit (in addition to superusers) must define `countryWideCoordinatorPermissions`.
- Model has a connection to state, but the state field may be None, resulting in country-wide objects. If you want state coordinators with the appropriate permissions to be able to view country-wide objects (with permissions as defined in `stateCoordinatorPermissions`), must set `stateCoordinatorViewCountryWide = True`. Must also define `getState` and `getCountry`. Must also inherit from `AdminPermissions` on admin. Must define `statePermissionsFilterLookup`, `countryWidePermissionsFilterLookup` and `countryFilterLookup`. If state coordinator should only be able to view objects with a state do not set `stateCoordinatorViewCountryWide = True` and do not define `countryWidePermissionsFilterLookup`, but must define `stateCoordinatorPermissions`, `getState`, `getCountry`, `statePermissionsFilterLookup` and `countryFilterLookup`. In both cases country-wide coordinator permissions will be defined by `countryWideCoordinatorPermissions` if defined or `stateCoordinatorPermissions`.

## Definitions

| Name                        | Defined On      | Type           | Required                                       | Explanation                    |
| ------------- | ------------- | ------------- | ------------- | ------------- |
| `stateCoordinatorPermissions` | Model | Function returns list | Unless only superusers have access. Must be defined if admin inherits from `AdminPermissions`. | Takes permission level and returns the Django permissions. |
| `stateCoordinatorViewCountryWide` | Model | Boolean | On models with country-wide objects if state coordinators can view country-wide objects. |  |
| `countryWideCoordinatorPermissions` | Model | Function returns list | If country-wide coordinators should have different permissions to state coordinators. | Takes permission level and returns the Django permissions, for country-wide coordinators. Based on the coordinator status of the user, not whether the object that this is defined on is a country-wide object. Can be defined on models that are never country-wide to give country-wide coordinators different permissions. |
| `getState` | Model | Function returns state object | If object is filtered through relationship with state. | Returns the state that this object is related to. |
| `getCountry` | Model | Function returns country object | If `stateCoordinatorPermissions` is defined. | Returns the country that this object belongs to. |
| `statePermissionsFilterLookup` | Admin | String | If object is filtered through relationship with state. | Relationship of this model to state coordinator using double underscore notation. |
| `countryWidePermissionsFilterLookup` | Admin | String | If object is filtered through relationship with state and state coordinators should have access to country-wide objects. | Relationship of this model to state using double underscore notation. |
| `countryFilterLookup` | Admin | String | On every model admin that inherits from `AdminPermissions`. | Relationship of this model to country using double underscore notation. |
| `fkFilterFields` | Admin | Dictionary | If model has foreign key fields that need to be filtered based on coordinator permissions. |  |
| `fkObjectFilterFields` | Admin | Function returns dictionary | If model has foreign key fields that require custom filtering logic. |  |
| `autocompleteFilters` | Admin of target field | Dictionary | If autocomplete field references this model and needs to be filtered. | Dictionary of admin url and model defined on the admin of the model that populates the autocomplete dialog. Used to filter the autocomplete results. |
| `filteringPermissionLevels` | Admin | List | If queryset filtering should use fixed permission levels rather than those derived from the model permissions. | |
| `filterQuerysetOnSelected` | Admin | Boolean | If want to filter queryset based on selected state and year. | |
| `stateSelectedFilterLookup` | Admin | String | If want to filter queryset or filters based on selected state. | |
| `yearSelectedFilterLookup` | Admin | String | If want to filter queryset or filters based on selected year. | |

### `AdminPermissions`
The class that provides advanced coordinator permissions for the model admin. Must inherit from this class or only builtin Django permissions will apply. Use `InlineAdminPermissions` for inlines.

### `stateCoordinatorPermissions`
Defined on the model class. Must be defined if admin inherits from `AdminPermissions`.
Defines the permissions for a state level coordinator.

### `stateCoordinatorViewCountryWide`
Defined on the model class.
If True state coordinators can view objects without a state or where the state is None, in countries where they are a coordinator.

### `countryWideCoordinatorPermissions`
Defined on the model class.
Defines the permissions that apply to country-wide coordinators (a coordinator of all states in a country, a coordinator where state=None). If not defined country-wide coordinators will inherit permissions from `stateCoordinatorPermissions`.

### `getState`
Defined on the model class.
Should return the state of the object.

### `getCountry`
Defined on the model class. Must be defined on every model that defines `stateCoordinatorPermissions`.
Should return the country of the object. Must match `countryFilterLookup` on the admin.

### `statePermissionsFilterLookup`
Defined on the admin class.
String using double underscore notation to the coordinator for the model via the state field.

### `countryWidePermissionsFilterLookup`
Defined on the admin class.
String using double underscore notation to the state for the model if state filtering, in which case the objects with no state in the coordinator's countries will be returned.

### `countryFilterLookup`
Defined on the admin class. Must be defined on every model admin that inherits from `AdminPermissions`.
String using double underscore notation to the country for the model. Used to restrict country-wide coordinators and country-wide objects to the coordinator's countries.

### `fkFilterFields`
Defined on the admin class.
A dictionary of dictionaries that defines foreign key fields that should have their queryset filtered using the coordinator permissions. Can also specify whether a field should be required for state and country-wide coordinators (`stateCoordinatorRequired` and `countryWideCoordinatorRequired`).

### `fkObjectFilterFields`
Defined on the admin class.
Returns a dictionary of dictionaries that specifies the filtering of foreign key querysets based only on the current object and the request. Useful where custom field filtering logic is required. Must handle cases where obj=None.

## Testing

`common/baseTests` has base classes for testing admin permissions with each type of user, including `Base_Test_EventFullCoordinator` and `Base_Test_EventViewCoordinator`. Implement both for every model admin, adding `EventCoordinatorNoAccessMixin` where event coordinators have no access. Set `coordinatedEvent`, `country2CoordinatedEvent` and `secondCoordinatedEvent` where the objects under test don't belong to the default events, and `visitorField` on user and school admins. Unit tests for the permission utilities are in `coordination/tests/test_permissionUtilsUnitTests.py`.