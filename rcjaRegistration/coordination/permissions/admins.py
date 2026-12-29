from django.core.exceptions import ObjectDoesNotExist
from django.core.exceptions import ImproperlyConfigured

from .utils import coordinatorFilterQueryset, selectedFilterQueryset, selectedCountryFilterQueryset, getFilteringPermissionLevels, checkCoordinatorPermission

class BaseAdminPermissions:
    @classmethod
    def filterQueryset(cls, queryset, request, statePermissionLevels, countryWideCoordinatorPermissionLevels):
        # Determine which filters to apply
        statePermissionsFilterLookup = getattr(cls, 'statePermissionsFilterLookup', False)
        countryWidePermissionsFilterLookup = getattr(cls, 'countryWidePermissionsFilterLookup', False)
        countryFilterLookup = getattr(cls, 'countryFilterLookup', False)
    
        return coordinatorFilterQueryset(queryset, request.user, statePermissionLevels, countryWideCoordinatorPermissionLevels, statePermissionsFilterLookup, countryWidePermissionsFilterLookup, countryFilterLookup)

    def get_queryset(self, request):
        # Get base queryset
        queryset = super().get_queryset(request)

        queryset = selectedCountryFilterQueryset(self, queryset, request.user)

        if getattr(self, 'filterQuerysetOnSelected', False):
            queryset = selectedFilterQueryset(self, queryset, request.user)

        permissionLevelOverride = getattr(self, 'filteringPermissionLevels', None)
        statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(self.model, ['view', 'change'], permissionLevelOverride)

        return self.filterQueryset(queryset, request, statePermissionLevels, countryWideCoordinatorPermissionLevels)

    # Foreign key filtering

    fkFilterFields = {}

    @classmethod
    def fkObjectFilterFields(cls, request, obj):
        return {}

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        field = super().formfield_for_foreignkey(db_field, request, **kwargs)

        # Filter by object
        objectFiltering = False # Need to track if object filtering applied for this field to use in coordinator permissions filtering
        try:
            # Get filtering parameters for this field. If no filtering is defined for this field KeyError will be caught below.
            filterParams = self.fkObjectFilterFields(request, self.obj)[db_field.name]

            # Filter queryset
            queryset = filterParams['queryset'] # Set variable so it can be used as basis in coordinator permissions filtering below
            field.queryset = queryset
            objectFiltering = True

        except KeyError:
            # Catch cases where field not in fkFilterFields and ignore - no filtering required
            pass

        # Filter by coordinator permissions
        try:
            # Get filtering parameters for this field. If no filtering is defined for this field KeyError will be caught below.
            filterParams = self.fkFilterFields[db_field.name]

            # Get admin and model classes
            objAdmin = filterParams['fieldAdmin']
            objModel = filterParams.get('fieldModel', getattr(objAdmin, 'fieldFilteringModel', None)) # Use fieldModel attribute in filterParams, if not specified use model specified on the target admin

            # Get the base queryset
            # Use the queryset from object filtering if it exists, otherwise start with all objects
            if not objectFiltering:
                queryset = objModel.objects.all()

            # Get permission levels to filter queryset
            # Use defined permissions if present, otherwise default to add and change on current model
            permissionLevelOverride = filterParams.get('permissionLevels', None)
            statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(self.model, ['add', 'change'], permissionLevelOverride)

            # Filter queryset
            queryset = objAdmin.filterQueryset(queryset, request, statePermissionLevels, countryWideCoordinatorPermissionLevels)
            queryset = selectedCountryFilterQueryset(objAdmin, queryset, request.user)
            field.queryset = queryset

            # Set the field to required if specified in parameters
            required = False
            if not request.user.is_superuser: # Never want to set required for superuser - is controlled only by field options on the model
                if request.user.isCountryWideCoordinator(countryWideCoordinatorPermissionLevels): # Different settings for state and country-wide coordinator
                    required = filterParams.get('countryWideCoordinatorRequired', False)
                else:
                    required = filterParams.get('stateCoordinatorRequired', False)

            # Do with an if statement because never want to override to make false
            if required:
                field.required = True

            # Try and set the default to save admins time, if there is only one option and the field is required
            if queryset.count() == 1 and field.required:
                field.initial = queryset.first().id

        except KeyError:
            # Catch cases where field not in fkFilterFields and ignore - no filtering required
            pass

        return field

    # Permissions

    # Add permisison only needed for inline, defined there

    def has_view_permission(self, request, obj=None):
        return super().has_view_permission(request, obj=obj) and checkCoordinatorPermission(request, self.model, obj, 'view')

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj=obj) and checkCoordinatorPermission(request, self.model, obj, 'change')

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj=obj) and checkCoordinatorPermission(request, self.model, obj, 'delete')

class AdminPermissions(BaseAdminPermissions):
    @classmethod
    def filterQueryset(cls, queryset, request, statePermissionLevels, countryWideCoordinatorPermissionLevels):
        # Every model admin must be scoped to country, even if it has no state based filtering
        # Checked before any filtering so a missing lookup fails for all users, including superusers
        if not getattr(cls, 'countryFilterLookup', None):
            raise ImproperlyConfigured(f'{cls.__name__} must define countryFilterLookup')

        return super().filterQueryset(queryset, request, statePermissionLevels, countryWideCoordinatorPermissionLevels)

    def get_form(self, request, obj=None, **kwargs):
        # Store the object so fkObjectFilterFields can filter choices based on it
        self.obj = obj
        form = super().get_form(request, obj, **kwargs)

        # has_add_permission and has_change_permission only check the object as it was loaded (or not at all on add)
        # Re-check the coordinator permission against the instance as it will be saved, after the submitted values are applied
        # This prevents saving an object into a country or state the coordinator doesn't have access to,
        # Mainly by a state coordinator leaving a state field blank to create a country-wide object that they don't have permission to.
        # This would only occur for a user with state level permissiosn in one country and country wide permissiosn in another,
        # Otherwise the existing filtering would already make the state field mandatory.
        model = self.model
        permission = 'add' if obj is None else 'change'

        class CoordinatorPermissionForm(form):
            def _post_clean(self):
                super()._post_clean()

                # Don't check if the form already has errors, the instance may be incomplete
                if self._errors:
                    return

                # A missing required relationship (such as an unset parent) means the country can't be determined, so deny
                try:
                    hasPermission = checkCoordinatorPermission(request, model, self.instance, permission)
                except ObjectDoesNotExist:
                    hasPermission = False

                if not hasPermission:
                    self.add_error(None, "You do not have permission to save this object with the selected country or state.")

        CoordinatorPermissionForm.__name__ = form.__name__
        return CoordinatorPermissionForm

    # Country field

    def multipleCountriesAvailable(self, request):
        return request.user.currentlySelectedAdminCountry is None and request.user.adminViewableCountries().count() > 1

    # Remove the country field from list_display unless objects from multiple countries can be listed
    def get_list_display(self, request):
        listDisplay = super().get_list_display(request)
        if self.multipleCountriesAvailable(request):
            return listDisplay
        return [field for field in listDisplay if field != self.countryFilterLookup]

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        field = super().formfield_for_foreignkey(db_field, request, **kwargs)

        if field is not None and db_field.name == self.countryFilterLookup:
            selectedCountry = request.user.currentlySelectedAdminCountry
            if selectedCountry:
                field.queryset = field.queryset.filter(pk=selectedCountry.pk)

            # Make read only if only one country is available, and default to it for new objects
            # Disabled rather than readonly_fields so the country is still set on the instance before model validation
            if field.queryset.count() == 1:
                field.disabled = True
                # Existing objects keep their own country, overriding any default from fkFilterFields
                field.initial = field.queryset.first().pk if self.obj is None else None

        return field

    autocompleteFilters = {}

    # Filter autocompletes to valid options
    def get_search_results(self, request, queryset, search_term):
        # Check if url in the http referer to determine if these search results are for an autocomplete
        if 'autocomplete' in request.path_info:
            for url in self.autocompleteFilters:
                if url in request.META.get('HTTP_REFERER', ''):

                    # Get permission levels that assign add or change permisisons for the target object, then get filter queryset of this admin to those permission levels
                    statePermissionLevels, countryWideCoordinatorPermissionLevels = getFilteringPermissionLevels(self.autocompleteFilters[url], ['add', 'change'])
                    queryset = self.filterQueryset(queryset, request, statePermissionLevels, countryWideCoordinatorPermissionLevels)

        return super().get_search_results(request, queryset, search_term)

    # Add whether state and year filtering applied to admin change list context
    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        if getattr(self, 'filterQuerysetOnSelected', False):
            extra_context['filterQuerysetOnSelected'] = True
        return super().changelist_view(request, extra_context=extra_context)

class InlineAdminPermissions(BaseAdminPermissions):
    # Set parent obj on class so available to inline
    def get_formset(self, request, obj=None, **kwargs):
        self.obj = obj
        return super().get_formset(request, obj, **kwargs)

    def has_add_permission(self, request, obj):
        return super().has_add_permission(request, obj) and checkCoordinatorPermission(request, self.model, obj, 'add')
