from django.contrib import admin
from django.db.models import F, Q
from common.adminMixins import ExportCSVMixin, DifferentAddFieldsMixin, FKActionsRemove
from coordination.permissions import AdminPermissions, InlineAdminPermissions, checkCoordinatorPermission, checkStateAndCountryCoordinatorPermission
from coordination.models import Coordinator, EventCoordinator
from django.contrib import messages
from django import forms
from django.forms import TextInput, Textarea
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.fields import BLANK_CHOICE_DASH
from common.filters import FilteredRelatedOnlyFieldListFilter
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .models import DivisionCategory, Division, Venue, Year, Event, AvailableDivision
from regions.models import State
from schools.models import Campus
from eventfiles.adminInlines import EventAvailableFileTypeInline
from teams.models import Team
from workshops.models import WorkshopAttendee
from invoices.models import Invoice

from regions.admin import CountryAdmin, StateAdmin

# Register your models here.

@admin.register(DivisionCategory)
class DivisionCategoryAdmin(AdminPermissions, admin.ModelAdmin):
    list_display = [
        '__str__',
        'country',
    ]

    fkFilterFields = {
        'country': {
            'fieldAdmin': CountryAdmin,
        },
    }

    countryFilterLookup = 'country'

class DivisionActiveFilter(admin.SimpleListFilter):
    title = _('Active')

    parameter_name = 'active'

    def lookups(self, request, model_admin):
        return (
            (None, _('Active')),
            ('inactive', _('Inactive')),
            ('all', _('All'))
        )
    
    def choices(self, changelist):
        for lookup, title in self.lookup_choices:
            yield {
                'selected': self.value() == lookup,
                'query_string': changelist.get_query_string({self.parameter_name: lookup,},[]),
                'display': title,
            }

    def queryset(self, request, queryset):
        if self.value() == 'inactive':
            return queryset.filter(active=False) 
        elif self.value() == 'all':
            return queryset.all()   
        else:
            return queryset.filter(active=True)

@admin.register(Division)
class DivisionAdmin(FKActionsRemove, AdminPermissions, admin.ModelAdmin, ExportCSVMixin):
    list_display = [
        'name',
        'country',
        'state',
        'category',
        'description',
        'active'
    ]
    search_fields = [
        'name',
        'state__name',
        'state__abbreviation',
        'category__name'
    ]
    list_filter = [
        'category',
        ('state', admin.RelatedOnlyFieldListFilter),
        DivisionActiveFilter,
    ]
    actions = [
        'export_as_csv',
    ]
    exportFields = [
        'pk',
        'name',
        'state',
        'category',
        'description',
        'active'
    ]
    autocomplete_fields = [
        'state',
    ]
    fields = [
        'name',
        'country',
        'category',
        'state',
        'description',
        'active'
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
    eventPermissionsFilterLookup = 'state__event__eventcoordinator'
    countryFilterLookup = 'country'
    countryWidePermissionsFilterLookup = 'state'

@admin.register(Venue)
class VenueAdmin(FKActionsRemove, AdminPermissions, admin.ModelAdmin, ExportCSVMixin):
    list_display = [
        'name',
        'state',
        'address',
    ]
    fields = [
        'state',
        'name',
        'address',
        ('venueImage', 'venueImageOriginalFilename', 'venueImageFilesize', 'venueImageTag'),
    ]
    readonly_fields = [
        'venueImageOriginalFilename',
        'venueImageFilesize',
        'venueImageTag',
    ]
    search_fields = [
        'name',
        'state__name',
        'state__abbreviation',
        'address',
    ]
    list_filter = [
        ('state', admin.RelatedOnlyFieldListFilter),
    ]
    actions = [
        'export_as_csv',
    ]
    exportFields = [
        'pk',
        'name',
        'state',
        'address',
    ]
    autocomplete_fields = [
        'state',
    ]

    # State based filtering

    fkFilterFields = {
        'state': {
            'fieldAdmin': StateAdmin,
        },
    }

    statePermissionsFilterLookup = 'state__coordinator'
    eventPermissionsFilterLookup = 'state__event__eventcoordinator'
    countryFilterLookup = 'state__country'

@admin.register(Year)
class YearAdmin(FKActionsRemove, AdminPermissions, admin.ModelAdmin):
    list_display = [
        '__str__',
        'country',
        'displayEventsOnWebsite',
    ]

    fkFilterFields = {
        'country': {
            'fieldAdmin': CountryAdmin,
        },
    }

    countryFilterLookup = 'country'

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if obj and Event.objects.filter(state__country=obj.country, year=obj.year).exists():
            form.base_fields['country'].disabled = True
            form.base_fields['year'].disabled = True
        return form

class AvailableDivisionInline(FKActionsRemove, InlineAdminPermissions, admin.TabularInline):
    model = AvailableDivision
    extra = 0

    def get_exclude(self, request, obj=None):
        if obj:
            if obj.eventType == 'workshop':
                return [
                    'division_billingType',
                    'division_entryFee',
                ]
        return super().get_exclude(request, obj)

    @classmethod
    def fkObjectFilterFields(cls, request, obj):
        return {
            'division': {
                'queryset': Division.objects.filter(Q(state=obj.state) | Q(state=None), country=obj.state.country) if obj is not None else Division.objects.none(), # Inline not displayed on create so user will never see fallback to None
            },
        }

class EventCoordinatorInline(FKActionsRemove, InlineAdminPermissions, admin.TabularInline):
    model = EventCoordinator
    extra = 0
    verbose_name = "Event coordinator"
    verbose_name_plural = "Event coordinators"
    autocomplete_fields = [
        'user',
    ]
    # Selecting a user gives them access to the event, so limit to users the coordinator can view
    fkFilterAllViewableFields = [
        'user',
    ]

@admin.register(Event)
class EventAdmin(FKActionsRemove, DifferentAddFieldsMixin, AdminPermissions, admin.ModelAdmin, ExportCSVMixin):
    empty_value_display = "TBC"
    list_display = [
        '__str__',
        'eventType',
        'status',
        'year',
        'state',
        'countryWide',
        'startDate',
        'registrationsCloseDate',
        'directEnquiriesToName',
        'venue',
        'registrationsLink',
        'cmsLink',
    ]
    competition_fieldsets = [
        (None, {
            'description': "You do not need to place the year or state name in the event name as these are automatically added.",
            'fields': ('year', ('state', 'countryWide'), 'name', 'eventType', 'status', 'registrationsLink', 'electronicParticipationDeedsEnabled', 'participationDeedsLink')
        }),
        ('Display image', {
            'description': "This is the image that is displayed for this event. Will use the first of event image, venue image, state image, default image.",
            'fields': (('eventBannerImage', 'eventBannerImageOriginalFilename', 'bannerImageFilesize', 'effectiveBannerImageTag'),)
        }),
        ('Dates', {
            'fields': ('startDate', 'endDate', 'registrationsOpenDate', 'registrationsCloseDate')
        }),
        ('Team settings', {
            'fields': ('maxMembersPerTeam', 'event_maxRegistrationsPerSchool', 'event_maxRegistrationsForEvent',)
        }),
        ('Billing settings', {
            'fields': ('entryFeeIncludesGST', 'competition_billingType', 'competition_defaultEntryFee', ('competition_specialRateNumber', 'competition_specialRateFee'), 'paymentDueDate', 'eventSurchargeAmount', ('currencyCode', 'currencySymbol', 'taxPercentage', 'taxName'))
        }),
        ('Details', {
            'fields': ('directEnquiriesTo', 'venue', 'eventDetails', 'additionalInvoiceMessage')
        }),
    ]
    # CMS fieldset is added in the get_fieldsets method if the event has a cmsEventId or if the user can create an event
    competition_cms_fieldset = ('CMS', {
        'fields': ('cmsLink',)
    })
    workshop_fieldsets = [
        (None, {
            'description': "You do not need to place the year or state name in the event name as these are automatically added.",
            'fields': ('year', ('state', 'countryWide'), 'name', 'eventType', 'status', 'registrationsLink', 'electronicParticipationDeedsEnabled', 'participationDeedsLink')
        }),
        ('Display image', {
            'description': "This is the image that is displayed for this event. Will use the first of event image, venue image, state image, default image.",
            'fields': (('eventBannerImage', 'eventBannerImageOriginalFilename', 'bannerImageFilesize', 'effectiveBannerImageTag'),)
        }),
        ('Dates', {
            'fields': ('startDate', 'endDate', 'registrationsOpenDate', 'registrationsCloseDate')
        }),
        ('Capacity limits', {
            'fields': ('event_maxRegistrationsPerSchool', 'event_maxRegistrationsForEvent',)
        }),
        ('Billing settings', {
            'fields': ('entryFeeIncludesGST', 'workshopTeacherEntryFee', 'workshopStudentEntryFee', 'paymentDueDate', 'eventSurchargeAmount', ('currencyCode', 'currencySymbol', 'taxPercentage', 'taxName'))
        }),
        ('Details', {
            'fields': ('directEnquiriesTo', 'venue', 'eventDetails', 'additionalInvoiceMessage')
        }),
    ]
    add_fieldsets = [
        (None, {
            'description': "You do not need to place the year or state name in the event name as these are automatically added.",
            'fields': ('year', ('state', 'countryWide'), 'name')
        }),
        ('Event type', {
            'description': "Please choose carefully, this can't be changed after the event is created",
            'fields': ('eventType',)
        }),
        ('Dates', {
            'fields': ('startDate', 'endDate', 'registrationsOpenDate', 'registrationsCloseDate')
        }),
        ('Billing settings', {
            'description': "More options will be available after you click save",
            'fields': ('entryFeeIncludesGST', 'competition_defaultEntryFee', 'paymentDueDate')
        }),
        ('Details', {
            'description': "More options will be available after you click save",
            'fields': ('directEnquiriesTo',)
        }),
    ]

    readonly_fields = [
        'eventType', # Can't change event type after creation, because would make team and workshop fk validation very difficult and messy
        'eventBannerImageOriginalFilename',
        'bannerImageFilesize',
        'effectiveBannerImageTag',
        'registrationsLink',
        'participationDeedsLink',
        'eventSurchargeAmount',
        'currencyCode',
        'currencySymbol',
        'taxPercentage',
        'taxName',
        'cmsLink'
    ]
    add_readonly_fields = [
    ]

    def get_readonly_fields(self, request, obj):
        readonly_fields = super().get_readonly_fields(request, obj)

        if obj is None:
            return readonly_fields

        # Make status read only if can't unpublish
        if obj.status == 'published' and (obj.baseeventattendance_set.exists() or obj.invoice_set.exists()):
            readonly_fields = readonly_fields + ['status']

        # Users who can only change the event as an event coordinator can't move it to another state or year
        if not (request.user.is_superuser or checkStateAndCountryCoordinatorPermission(request, Event, obj, 'change')):
            readonly_fields = list(readonly_fields) + ['state', 'year']

        return readonly_fields

    def registrationsLink(self, obj):
        return format_html('<a href="{}" class="viewlink">View</a>', obj.registrationsAdminURL())
    registrationsLink.short_description = 'View registrations'

    def participationDeedsLink(self, obj):
        if not obj.electronicParticipationDeedsEnabled:
            return 'Disabled'
        return format_html('<a href="{}" class="viewlink">View</a>', obj.participationDeedsSummaryURL())
    participationDeedsLink.short_description = 'View participation deeds'

    def cmsLink(self, obj):
        if obj.cmsEventId:
            return format_html('<a href="{}" target="_blank" class="viewlink">View</a>', obj.get_cms_url())

        if obj.eventType == 'competition':
            return format_html('<a href="{}" target="_blank" class="addlink">Create</a>', obj.get_cms_url())

        return "CMS Unavailable"
    cmsLink.short_description = 'View CMS'

    autocomplete_fields = [
        'state',
        'directEnquiriesTo',
    ]
    competition_inlines = [
        AvailableDivisionInline,
        EventAvailableFileTypeInline,
        EventCoordinatorInline,
    ]
    workshop_inlines = [
        AvailableDivisionInline,
        EventCoordinatorInline,
    ]
    add_inlines = [ # Don't include available divisions here so the divisions will be filtered when shown
    ]
    list_filter = [
        'status',
        'eventType',
        ('state', admin.RelatedOnlyFieldListFilter),
        'countryWide',
    ]
    search_fields = [
        'name',
        'state__name',
        'state__abbreviation',
        'directEnquiriesTo__first_name',
        'directEnquiriesTo__last_name',
        'directEnquiriesTo__email',
        'venue__name',
        'venue__address',
    ]
    actions = [
        'export_as_csv'
    ]
    exportFields = [
        'pk',
        'name',
        'year',
        'state',
        'countryWide',
        'eventType',
        'startDate',
        'endDate',
        'registrationsOpenDate',
        'registrationsCloseDate',
        'venue',
        'directEnquiriesToName',
        'directEnquiriesToEmail',
        'maxMembersPerTeam',
        'event_maxRegistrationsPerSchool',
        'event_maxRegistrationsForEvent',
        'entryFeeIncludesGST',
        'competition_billingType',
        'competition_defaultEntryFee',
        'competition_specialRateNumber',
        'competition_specialRateFee',
        'workshopTeacherEntryFee',
        'workshopStudentEntryFee',
        'eventSurchargeAmount',
        'currencyCode',
        'currencySymbol',
        'taxPercentage',
        'taxName',
        'paymentDueDate',
        'eventDetails',
        'additionalInvoiceMessage',
    ]

    formfield_overrides = {
        models.TextField: {'widget': Textarea(attrs={'rows':4, 'cols':130})},
    }
    fkAddEditButtons = [
        'venue',
    ]

    # Django calls this for each model field to create the form field
    # Replace the default positive integer field input, with a dropdown of distinct integer years
    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == 'year':
            years = [(year, year) for year in request.user.adminViewableYears()]
            return forms.TypedChoiceField(label=db_field.verbose_name, choices=BLANK_CHOICE_DASH + years, coerce=int)

        return super().formfield_for_dbfield(db_field, request, **kwargs)

    autocompleteFilters = {
        'teams/team/': Team,
        'workshops/workshopattendee/': WorkshopAttendee,
    }

    def get_fieldsets(self, request, obj=None):
        if not obj:
            return self.add_fieldsets

        if obj.eventType == 'workshop':
            return self.workshop_fieldsets

        if obj.eventType == 'competition':
            comp_fieldsets = self.competition_fieldsets.copy() # Copy so we don't modify the class variable and add a new copy of the CMS fieldset on every page load

            if obj.cmsEventId or checkCoordinatorPermission(request, Event, obj, 'change'):
                comp_fieldsets.insert(1, self.competition_cms_fieldset)

            return comp_fieldsets

        return super().get_fieldsets(request, obj)

    def get_inlines(self, request, obj=None):
        if not obj:
            return self.add_inlines

        if obj.eventType == 'workshop':
            return self.workshop_inlines

        if obj.eventType == 'competition':
            return self.competition_inlines

        return super().get_inlines(request, obj)

    # Message user during save
    def save_model(self, request, obj, form, change):
        if obj.pk:
            if obj.venue is None:
                self.message_user(request, f"{obj}: You haven't added a venue yet, we recommend adding a venue.", messages.WARNING)

            if not obj.published():
                self.message_user(request, f"{obj}: Event is not published, publish event to make visible.", messages.WARNING)
            
            if not obj.hasAllDetails():
                self.message_user(request, f"{obj}: You haven't filled in all details yet, people won't be able to register.", messages.WARNING)

        super().save_model(request, obj, form, change)

    # Message user regarding divisions during inline save
    def save_formset(self, request, form, formset, change):
        # Don't want to display error on add page because inlines not shown so impossible to add divisions
        if change and str(formset.form) == "<class 'django.forms.widgets.AvailableDivisionForm'>": # This is a really hacky way of checking the formset
            if len(formset.cleaned_data) == 0:
                self.message_user(request, f"{form.instance}: You haven't added any divisions yet, people won't be able to register.", messages.WARNING)

        super().save_formset(request, form, formset, change)

    # Filter in team and workshop autocompletes
    def get_search_results(self, request, queryset, search_term):
        if 'autocomplete' in request.path_info:
            if 'teams/team/' in request.META.get('HTTP_REFERER', ''):
                queryset = queryset.filter(eventType='competition', status='published', registrationsOpenDate__isnull=False)

            if 'workshops/workshopattendee/' in request.META.get('HTTP_REFERER', ''):
                queryset = queryset.filter(eventType='workshop', status='published', registrationsOpenDate__isnull=False)

        return super().get_search_results(request, queryset, search_term)

    # State based filtering

    fkFilterFields = {
        'state': {
            'fieldAdmin': StateAdmin,
        },
    }

    statePermissionsFilterLookup = 'state__coordinator'
    eventPermissionsFilterLookup = 'eventcoordinator'
    countryFilterLookup = 'state__country'
    fieldFilteringModel = Event
    filterQuerysetOnSelected = True
    stateSelectedFilterLookup = 'state'
    yearSelectedFilterLookup = 'year'

    @classmethod
    def fkObjectFilterFields(cls, request, obj):
        return {
            'venue': {
                'queryset': Venue.objects.filter(state=obj.state) if obj is not None else Venue.objects.none(), # Field not displayed on create so user will never see fallback to None
            },
        }

class BaseWorkshopAttendanceForm(forms.ModelForm):
    def clean(self):
        cleaned_data = super().clean()
        errors = []

        mentorUser = cleaned_data.get('mentorUser', None)
        school = cleaned_data.get('school', None)

        # Check school is selected if mentor is admin of more than one school
        if mentorUser and mentorUser.schooladministrator_set.count() > 1 and school is None:
            errors.append(ValidationError(f'School must not be blank because {mentorUser.fullname_or_email()} is an administrator of multiple schools. Please select a school.'))

        # Check school is set if previously set and mentor still an admin of school
        if self.instance and self.instance.school and not school:
            errors.append(ValidationError(f"Can't remove {self.instance.school} from this team while {self.instance.mentorUser.fullname_or_email()} is still an admin of this school."))

        # Raise any errors
        if errors:
            raise ValidationError(errors)

        return cleaned_data

class BaseWorkshopAttendanceAdmin(FKActionsRemove, AdminPermissions, DifferentAddFieldsMixin, admin.ModelAdmin, ExportCSVMixin):
    list_display = [
        'event',
        'division',
        'mentorUserName',
        'school',
        'campus',
        'homeState',
    ]
    autocomplete_fields = [
        'event',
        'division',
        'mentorUser',
        'school',
    ]
    list_filter = [
        ('event', FilteredRelatedOnlyFieldListFilter),
        ('division', FilteredRelatedOnlyFieldListFilter),
    ]
    search_fields = [
        'school__state__name',
        'school__state__abbreviation',
        'school__region__name',
        'school__name',
        'campus__name',
        'mentorUser__first_name',
        'mentorUser__last_name',
        'mentorUser__email',
        'event__name',
        'division__name',
    ]
    actions = [
        'export_as_csv'
    ]
    exportFields = [
        'pk',
        'event',
        'division',
        'mentorUserName',
        'mentorUserEmail',
        'school',
        'campus',
        'homeState',
        'homeRegion',
        'schoolPostcode',
    ]

    form = BaseWorkshopAttendanceForm

    def get_queryset(self, request):
        qs = super().get_queryset(request)

        qs = qs.prefetch_related('event', 'division', 'mentorUser__homeState', 'school__state', 'campus')

        return qs

    # Set school and campus to that of mentor if only one option
    def save_model(self, request, obj, form, change):
        if not obj.pk and obj.school is None and obj.mentorUser.schooladministrator_set.count() == 1:
            obj.school = obj.mentorUser.schooladministrator_set.first().school
            self.message_user(request, f"{obj.mentorUser.fullname_or_email()}'s school ({obj.school}) automatically added to {obj}", messages.SUCCESS)
        
        super().save_model(request, obj, form, change)

    # State based filtering

    fkFilterFields = {
        'event': {
            'fieldAdmin': EventAdmin,
        },
    }

    # Selecting a mentor or school gives the coordinator view access to it
    fkFilterAllViewableFields = [
        'mentorUser',
        'school',
    ]


    @classmethod
    def fkObjectFilterFields(cls, request, obj):
        return {
            'campus': {
                'queryset': Campus.objects.filter(school=obj.school) if obj is not None else Campus.objects.none(), # Field not displayed on create so user will never see fallback to None
            },
            'event': {
                'queryset': Event.objects.filter(
                    eventType=cls.eventTypeMapping,
                    registrationsOpenDate__isnull=False,
                ),
            },
            'invoiceOverride': {
                'queryset': Invoice.objects.filter(event=obj.event) if obj is not None else Invoice.objects.none() # Field not displayed on create so user will never see fallback to None
            },
        }

    statePermissionsFilterLookup = 'event__state__coordinator'
    eventPermissionsFilterLookup = 'event__eventcoordinator'
    countryFilterLookup = 'event__state__country'
    filterQuerysetOnSelected = True
    stateSelectedFilterLookup = 'event__state'
    yearSelectedFilterLookup = 'event__year'
