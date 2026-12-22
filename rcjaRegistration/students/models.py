from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from common.models import SaveDeleteMixin
from django.conf import settings
import datetime

import re

from schools.models import School
from events.models import (
    BaseEventAttendance,
    eventCoordinatorEditPermissions,
    eventCoordinatorViewPermissions,
)

# **********MODELS**********


class Person(SaveDeleteMixin, models.Model):
    firstName = models.CharField(
        "First name",
        max_length=50,
        validators=[
            RegexValidator(
                regex=r"^[0-9a-zA-Z \-\_]*$",
                message="Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_ and space.",
            )
        ],
    )
    lastName = models.CharField(
        "Last name",
        max_length=50,
        validators=[
            RegexValidator(
                regex=r"^[0-9a-zA-Z \-\_]*$",
                message="Contains character that isn't allowed. Allowed characters are a-z, A-Z, 0-9, -_ and space.",
            )
        ],
    )
    genderOptions = (("male", "Male"), ("female", "Female"), ("other", "Other"))
    gender = models.CharField("Gender", choices=genderOptions, max_length=10)
    studentType = models.BooleanField('Attendee type', help_text="True means a student")

    school = models.ForeignKey(
        "schools.School",
        verbose_name="School",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    campus = models.ForeignKey(
        "schools.Campus",
        verbose_name="Campus",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    archive = models.BooleanField(default=False)

    def clean(self):
        errors = []

        # Raise any errors
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.firstName} {self.lastName}"

    def getType(self):
        if self.studentType:
            return "Student"
        else:
            return "Teacher"


class Student(Person):
    personTypeMapping = 'student'
    mentorUser = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        verbose_name="Mentor",
        on_delete=models.PROTECT,
    )
    graduationYear = models.ForeignKey('events.Year', verbose_name='Graduation Year', on_delete=models.PROTECT)

    # *****Meta and clean*****
    class Meta:
        verbose_name = "Student"
        ordering = ["school", "lastName", "firstName"]

    # *****Permissions*****
    @classmethod
    def stateCoordinatorPermissions(cls, level):
        return eventCoordinatorEditPermissions(level)

    # Used in state coordinator permission checking

    # *****Save & Delete Methods*****
    def preSave(self):
        super().preSave()
        self.studentType = True
        return 

    # *****Methods*****

    # *****Get Methods*****


    def canAccess(self, user) -> bool:
        if user.currentlySelectedSchool:
            # If user is a school administrator can only edit the currently selected school
            if user.currentlySelectedSchool != self.school:
                return False
        else:
            # If not a school administrator allow editing individually entered eventAttendances
            if self.mentorUser != user or self.school:
                return False

        return True

    def yearLevel(self) -> str:
        year = datetime.datetime.now().year - self.graduationYear.year + 12
        if year > 12:
            return "Graduated"
        if year == 0:
            return "Prep"
        if year < 0:
            return "Before school"
        return str(year)
    # *****Email methods*****

class Teacher(Person):
    personTypeMapping = 'teacher'
    yearLevel = models.CharField('Year level', max_length=10, validators=[RegexValidator(regex=r"(^[0-9,-]+$)", message="Year level can contain numbers, comma and hyphen")] )
    email = models.EmailField('Email')
    login = models.ForeignKey( # To allow an independent mentor to make themselves a teacher
            settings.AUTH_USER_MODEL,
            null=True,
            blank=True,
            verbose_name="User Account",
            on_delete=models.PROTECT,
        )

    class Meta:
        verbose_name = 'Teacher'
        ordering = ['school', 'lastName', 'firstName']

    def preSave(self):
        super().preSave()
        self.studentType = False
        return 