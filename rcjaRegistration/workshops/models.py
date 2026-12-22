from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

from events.models import BaseEventAttendance
from students.models import Person

import re

# **********MODELS**********

class WorkshopAttendee(BaseEventAttendance):
    # Foreign keys

    # Fields
    attendee = models.ForeignKey(Person, null = True, verbose_name="Attendee", on_delete=models.PROTECT)

    # *****Meta and clean*****
    class Meta:
        verbose_name = 'Workshop attendee'
        ordering = ['event', 'school', 'division', 'attendee__lastName', 'attendee__firstName']

    eventTypeMapping = 'workshop'


    # *****Permissions*****

    # *****Save & Delete Methods*****


    # *****Methods*****

    # *****Get Methods*****

    def attendeeFullName(self):
        return f'{self.attendee.firstName} {self.attendee.lastName}'
    attendeeFullName.short_description = 'Name'
    attendeeFullName.admin_order_field = 'lastName'

    def strNameAndSchool(self):
        if self.attendee.school:
            return f"{self.attendeeFullName()} ({self.attendee.school})"

        return f"{self.attendeeFullName()} ({self.mentorUser.fullname_or_email()})"

    def __str__(self):
        return f"{self.attendeeFullName()} ({self.event.name} {self.event.year})"

    # *****CSV export methods*****

    # *****Email methods*****