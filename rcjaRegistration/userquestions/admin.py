from django.contrib import admin
from coordination.permissions import AdminPermissions, InlineAdminPermissions
from common.adminMixins import FKActionsRemove

from regions.admin import CountryAdmin
from .models import Question, QuestionResponse

# Register your models here.

class QuestionResponseInline(InlineAdminPermissions, admin.TabularInline):
    model = QuestionResponse
    extra = 0
    readonly_fields = [
        'updatedDateTime',
    ]

    # Only user can ever change their response
    def has_change_permission(self, request, obj=None):
        return False
    def has_add_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(Question)
class QuestionAdmin(FKActionsRemove, AdminPermissions, admin.ModelAdmin):
    list_display = [
        'shortTitle',
        'country',
        'questionText',
        'required',
    ]

    # Permissions

    fkFilterFields = {
        'country': {
            'fieldAdmin': CountryAdmin,
        },
    }

    countryFilterLookup = 'country'
