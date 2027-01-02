from django.contrib import admin
from django.db.models import Q
from common.adminMixins import FKActionsRemove
from coordination.permissions import InlineAdminPermissions

from .models import EventAvailableFileType, MentorEventFileType

class EventAvailableFileTypeInline(FKActionsRemove, InlineAdminPermissions, admin.TabularInline):
    model = EventAvailableFileType
    extra = 0

    @classmethod
    def fkObjectFilterFields(cls, request, obj):
        return {
            'fileType': {
                'queryset': MentorEventFileType.objects.filter(country=obj.state.country) if obj is not None else MentorEventFileType.objects.none(), # Inline not displayed on create so user will never see fallback to None
            },
        }
