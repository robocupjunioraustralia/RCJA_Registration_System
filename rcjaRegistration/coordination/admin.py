from django.contrib import admin
from common.adminMixins import ExportCSVMixin, FKActionsRemove
from coordination.permissions import AdminPermissions

from .models import Coordinator, EventCoordinator
from regions.admin import CountryAdmin, StateAdmin
from events.admin import EventAdmin

# Register your models here.

@admin.register(Coordinator)
class CoordinatorAdmin(FKActionsRemove, AdminPermissions, admin.ModelAdmin, ExportCSVMixin):
    list_display = [
        'userName',
        'userEmail',
        'country',
        'state',
        'permissionLevel',
        'position'
    ]
    fields = [
        'user',
        'country',
        'state',
        'permissionLevel',
        'position'
    ]
    autocomplete_fields = [
        'user',
        'state',
    ]
    list_filter = [
        ('state', admin.RelatedOnlyFieldListFilter),
        'permissionLevel',
    ]
    search_fields = [
        'user__first_name',
        'user__last_name',
        'user__email',
        'state__name',
        'state__abbreviation',
        'permissionLevel',
        'position',
    ]
    actions = [
        'export_as_csv'
    ]
    exportFields = [
        'pk',
        'userName',
        'userEmail',
        'state',
        'permissionLevel',
        'position',
    ]

    def get_queryset(self, request):
        qs = super().get_queryset(request)

        qs = qs.prefetch_related('state')

        return qs

    # State based filtering

    fkFilterFields = {
        'state': {
            'stateCoordinatorRequired': True,
            'countryWideCoordinatorRequired': True,
            'permissionLevels': ['full'],
            'fieldAdmin': StateAdmin,
        },
        'country': {
            'fieldAdmin': CountryAdmin,
        },
    }

    filteringPermissionLevels = ['full']
    statePermissionsFilterLookup = 'state__coordinator'
    countryFilterLookup = 'country'

@admin.register(EventCoordinator)
class EventCoordinatorAdmin(FKActionsRemove, AdminPermissions, admin.ModelAdmin):
    list_display = [
        'userName',
        'userEmail',
        'event',
        'permissionLevel',
        'position',
    ]
    fields = [
        'user',
        'event',
        'permissionLevel',
        'position',
    ]
    autocomplete_fields = [
        'user',
        'event',
    ]
    list_filter = [
        ('event__state', admin.RelatedOnlyFieldListFilter),
        ('event', admin.RelatedOnlyFieldListFilter),
        'permissionLevel',
    ]
    search_fields = [
        'user__first_name',
        'user__last_name',
        'user__email',
        'event__name',
        'event__state__name',
        'event__state__abbreviation',
        'permissionLevel',
        'position',
    ]

    fkFilterFields = {
        'event': {
            'fieldAdmin': EventAdmin,
        },
    }
    fkFilterAllViewableFields = [
        'user',
    ]

    statePermissionsFilterLookup = 'event__state__coordinator'
    countryFilterLookup = 'event__state__country'
