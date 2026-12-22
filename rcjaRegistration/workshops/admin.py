from django.contrib import admin
from coordination.permissions import AdminPermissions
from django.contrib import messages

from .models import WorkshopAttendee

from events.admin import BaseWorkshopAttendanceAdmin

# Register your models here.

@admin.register(WorkshopAttendee)
class WorkshopAttendeeAdmin(BaseWorkshopAttendanceAdmin):
    list_display = [
        'attendeeFullName',
        'event',
        'division',
        'creationDateTime',
        'mentorUserName',
        'school',
        'campus',
        'homeState',
    ]
    fieldsets = (
        ('Event', {
            'fields': ('event', 'division')
        }),
        ('School', {
            'fields': ('mentorUser', 'school', 'campus',)
        }),
        ('Attendee', {
            'fields': ('attendee',)
        }),
        ('Advanced billing settings', {
            'description': "By default an invoice will be created for paid events. Selecting an invoice override will remove this attendee from that invoice and add it to a different invoice, which can be for a different school or mentor.",
            'fields': ('invoiceOverride', )
        }),
    )
    add_fieldsets = (
        ('Event', {
            'fields': ('event', 'division')
        }),
        ('School', {
            'description': "Select this team's mentor.<br>If they are a mentor for one school that school will be autofilled. If they are mentor of more than one school you will need to select the school. Leave school blank if independent.<br>You can select campus after you have clicked save.",
            'fields': ('mentorUser', 'school',)
        }),
        ('Attendee', {
                    'fields': ('attendee',)
                }),
    )

    search_fields = BaseWorkshopAttendanceAdmin.search_fields + [
        'attendee__firstName',
        'attendee__lastName',
        'attendee__email',
    ]

    actions = [
        'export_as_csv'
    ]
    exportFields = [
        'pk',
        'attendee__firstName',
        'attendee__lastName',
        'attendee__email',
        'attendee__studentType',
        'attendee__yearLevel',
        'attendee__graduationYear',
        'attendee__gender',
        'event',
        'division',
        'creationDateTime',
        'homeState',
        'homeRegion',
        'invoiceOverride',
    ]
    exportFieldsManyRelations = [
        'mentor_questionresponse_set',
    ]

    eventTypeMapping = 'workshop'
