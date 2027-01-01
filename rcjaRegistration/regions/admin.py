from django.contrib import admin
from common.adminMixins import ExportCSVMixin, FKActionsRemove
from coordination.permissions import AdminPermissions, InlineAdminPermissions, checkCoordinatorPermissionLevel

from .models import Country, State, Region
from events.models import Event, Division, Venue
from schools.models import School

# Register your models here.

class CoordinatorInline(FKActionsRemove, InlineAdminPermissions, admin.TabularInline):
    from coordination.models import Coordinator
    model = Coordinator
    extra = 0
    verbose_name = "Coordinator"
    verbose_name_plural = "Coordinators"
    show_change_link = True
    autocomplete_fields = [
        'user',
    ]

@admin.register(Country)
class CountryAdmin(AdminPermissions, admin.ModelAdmin, ExportCSVMixin):
    list_display = [
        '__str__',
        'alphaCode',
        'domain',
    ]
    fieldsets = (
        (None, {
            'fields': ('name', 'alphaCode', 'domain', 'associationMembershipEnabled')
        }),
        ('Organisation details', {
            'fields': ('organisationName', 'adminSiteTitle', 'supportEmail', 'supportEmailSubject', 'termsAndConditions')
        }),
        ('Images', {
            'fields': (
                ('logo', 'logoOriginalFilename', 'logoFilesize', 'logoTag'),
                ('squareLogo', 'squareLogoOriginalFilename', 'squareLogoFilesize', 'squareLogoTag'),
                ('loginSplashImage', 'loginSplashImageOriginalFilename', 'loginSplashImageFilesize', 'loginSplashImageTag'),
            )
        }),
        ('Invoices', {
            'fields': ('invoiceFromName', 'invoiceFromDetails', 'invoiceFooterMessage', 'firstInvoiceNumber')
        }),
        ('Tax and currency', {
            'fields': ('currencyCode', 'currencySymbol', 'taxPercentage', 'taxName')
        }),
        ('PayPal', {
            'fields': ('paypalCountryCode', 'paypalFeeMultiplier', 'paypalFeeConstant')
        }),
        ('Surcharge', {
            'fields': ('surchargeAmount', 'surchargeName', 'surchargeInvoiceDescription', 'surchargeEventDescription')
        }),
    )
    search_fields = [
        'name',
        'alphaCode',
        'domain',
    ]
    actions = [
        'export_as_csv'
    ]
    exportFields = [
        'pk',
        'name',
        'alphaCode',
        'domain',
        'organisationName',
        'adminSiteTitle',
        'supportEmail',
        'supportEmailSubject',
    ]
    readonly_fields = [
        'logoOriginalFilename',
        'logoFilesize',
        'logoTag',
        'squareLogoOriginalFilename',
        'squareLogoFilesize',
        'squareLogoTag',
        'loginSplashImageOriginalFilename',
        'loginSplashImageFilesize',
        'loginSplashImageTag',
    ]

    countryFilterLookup = 'pk'
    fieldFilteringModel = Country

    # Name, country code and domain are only editable by superusers
    def get_readonly_fields(self, request, obj):
        readonly_fields = super().get_readonly_fields(request, obj)

        if not request.user.is_superuser:
            readonly_fields = readonly_fields + ['name', 'alphaCode', 'domain']

        return readonly_fields

@admin.register(State)
class StateAdmin(AdminPermissions, admin.ModelAdmin, ExportCSVMixin):
    list_display = [
        '__str__',
        'abbreviation',
        'country',
        'typeCompetition',
        'typeUserRegistration',
        'typeCountryWide',
        'typeWebsite',
        'paypalEmail'
    ]
    fieldsets = (
        (None, {
            'fields': ('name', 'abbreviation', 'country')
        }),
        ('Type', {
            'fields': ('typeCompetition', 'typeUserRegistration', 'typeCountryWide', 'typeWebsite')
        }),
        ('Bank details', {
            'fields': ('bankDetails', 'paypalEmail')
        }),
        ('Event details', {
            'fields': (
                ('defaultEventDetails', 'invoiceMessage'),
                'participationDeedText',
                ('defaultEventImage', 'defaultEventImageOriginalFilename', 'defaultEventImageFilesize', 'defaultEventImageTag')
            )
        }),
    )
    readonly_fields = [
        'defaultEventImageOriginalFilename',
        'defaultEventImageFilesize',
        'defaultEventImageTag',
    ]
    search_fields = [
        'name',
        'abbreviation'
    ]
    autocomplete_fields = [
    ]
    actions = [
        'export_as_csv'
    ]
    exportFields = [
        'pk',
        'name',
        'abbreviation',
        'typeCompetition',
        'typeUserRegistration',
        'typeCountryWide',
        'typeWebsite',
        'bankDetails',
        'paypalEmail',
        'defaultEventDetails',
        'invoiceMessage'
    ]
    inlines = [
    ]
    autocompleteFilters = {
        'events/event/': Event,
        'events/division/': Division,
        'events/venue/': Venue,
        'schools/school/': School,
    }

    def get_readonly_fields(self, request, obj):
        readonly_fields = super().get_readonly_fields(request, obj)

        # Don't allow creating new country-wide state if one already exists
        try:
            if State.objects.filter(typeCountryWide=True, country=obj.country).exclude(id=obj.id).exists():
                readonly_fields = readonly_fields + ['typeCountryWide']
        except AttributeError:
            readonly_fields = readonly_fields + ['typeCountryWide']

        if obj is None:
            return readonly_fields

        # Restrict changing of type fields
        if not request.user.is_superuser:
            readonly_fields = readonly_fields + ['typeCompetition', 'typeUserRegistration', 'typeCountryWide', 'typeWebsite']
        if obj.typeCompetition:
            readonly_fields = readonly_fields + ['typeCompetition']
        if obj.typeUserRegistration:
            readonly_fields = readonly_fields + ['typeUserRegistration']

        return readonly_fields

    def get_inlines(self, request, obj):
        if obj is None:
            return []

        # User must have full permissions to view coordinators
        if checkCoordinatorPermissionLevel(request, obj, ['full']):
            return self.inlines + [
                CoordinatorInline,
            ]

        return self.inlines

    # Filter autocompletes to valid options
    def get_search_results(self, request, queryset, search_term):
        if 'autocomplete' in request.path_info:
            # Filter by state for objects that should have full permission level only
            for url in ['users/user/', 'coordination/coordinator/', 'regions/region/']:
                if url in request.META.get('HTTP_REFERER', ''):
                    queryset = self.filterQueryset(queryset, request, ['full'], ['full'])

        return super().get_search_results(request, queryset, search_term)

    # State based filtering

    fkFilterFields = {
        'country': {
            'fieldAdmin': CountryAdmin,
        },
    }

    statePermissionsFilterLookup = 'coordinator'
    countryFilterLookup = 'country'
    eventPermissionsFilterLookup = 'state__event__eventcoordinator'
    fieldFilteringModel = State

@admin.register(Region)
class RegionAdmin(AdminPermissions, admin.ModelAdmin):
    list_display = [
        'name',
        'country',
        'state',
        'description',
    ]
    autocomplete_fields = [
        'state',
    ]

    # State based filtering

    fkFilterFields = {
        'state': {
            'stateCoordinatorRequired': True,
            'fieldAdmin': StateAdmin,
        },
        'country': {
            'fieldAdmin': CountryAdmin,
        },
    }

    statePermissionsFilterLookup = 'state__coordinator'
    countryFilterLookup = 'country'
    countryWidePermissionsFilterLookup = 'state'
    fieldFilteringModel = Region
