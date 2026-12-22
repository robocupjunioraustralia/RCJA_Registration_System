from django.shortcuts import render, get_object_or_404, redirect
from django.core.exceptions import ValidationError, PermissionDenied
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.forms import formset_factory
from django.urls import reverse
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin

from .forms import AttendeeRemoveForm, WorkshopAttendeeFormSet, WorkshopAttendeesForm, WorkshopAttendeeForm

from .models import WorkshopAttendee
from events.models import Event, Division
from students.models import Person
from students.views import getAllStudents, getAllTeachers
from schools.models import School

from events.views import CreateEditBaseEventAttendance, getDivisionsMaxReachedWarnings


import datetime

# Create your views here.

def autocomplete(request):
    query = request.GET.get("q", "")
    students = getAllStudents(request.user).filter(name__startswith=query)
    results = [{"id": student.pk, "name": str(student)} for student in students]
    teachers = getAllTeachers(request.user).filter(name__startswith=query)
    results.extend([{"id": teacher.pk, "name": str(teacher)} for teacher in teachers])
    return JsonResponse(results, safe=False)

class CreateEditWorkshopAttendees(CreateEditBaseEventAttendance):
    eventType = 'workshop'
    def common(self, request, event, team, sourceTeam=None):
        super().common(request, event, team)
        self.AttendeeInLineFormSetFactory = formset_factory(
            formset=WorkshopAttendeeFormSet,
            form=AttendeeRemoveForm,
            min_num=0,
            extra=sourceTeam.teamparticipation_set.count() - 1 if sourceTeam else 0,
            max_num=event.event_maxRegistrationsPerSchool,
            can_delete=team is not None,
            validate_max=True,
            validate_min=True,
        )

    def createFormset(self, request):
        self.AttendeeInLineFormSet = self.AttendeeInLineFormSetFactory(
            initial=[],
            form_kwargs={"user": request.user},
        )

    def get(self, request, eventID=None, attendeeID=None):
        if attendeeID is not None:
            attendance = get_object_or_404(WorkshopAttendee, pk=attendeeID)
            event = attendance.event
        else:
            event = get_object_or_404(Event, pk=eventID)
            attendance = None
        self.common(request, event, attendance)
        self.createFormset(request)

        # Get form
        form = WorkshopAttendeesForm(
            user=request.user, event=event,
        )

        return render(request, 'workshops/createEditAttendees.html', {'form': form, "formset": self.AttendeeInLineFormSet, 'event':event, 'attendance':attendance, 'divisionsMaxReachedWarnings': getDivisionsMaxReachedWarnings(event, request.user)})

    def post(self, request, eventID=None, attendeeID=None):
        print("START POST")
        if attendeeID is not None:
            attendance = get_object_or_404(WorkshopAttendee, pk=attendeeID)
            event = attendance.event
        else:
            event = get_object_or_404(Event, pk=eventID)
            attendance = None
        self.common(request, event, attendance)
        self.createFormset(request)

        newattendance = attendance is None

        form = WorkshopAttendeesForm(request.POST, user=request.user, event=event)

        formset = self.AttendeeInLineFormSetFactory(
            request.POST,
            initial=[],
            error_messages={
                "missing_management_form": "ManagementForm data is missing or has been tampered with"
            },
            form_kwargs={"user": request.user},
        )

        if all([x.is_valid() for x in (form, formset)]):
            print("VALID")
            division = Division.objects.get(pk = form.cleaned_data['division'])
            print("DIVISION", division)
            if request.user.currentlySelectedSchool:
                school = School.objects.get(pk=request.user.currentlySelectedSchool.id)
            else:
                school = None
            for data in formset.cleaned_data:
                print("DATA", data)
                if "id" not in data:
                    continue
                attendee = Person.objects.get(pk=data["id"])
                if not WorkshopAttendee.objects.filter(event=event, attendee=attendee):
                    WorkshopAttendee.objects.create(event=event, attendee=attendee, division = division, school = school, mentorUser=request.user)

            # Redirect if add another in response
            if 'add_text' in request.POST and newattendance and not (event.maxEventRegistrationsForSchoolReached(request.user) or event.maxEventRegistrationsTotalReached()):
                return redirect(reverse('workshops:create', kwargs = {"eventID":event.id}))

            return redirect(reverse('events:details', kwargs = {'eventID':event.id}))
        else:
            print("ERRORS")
            print(form.errors)
            print(formset.errors)

        # Default to displaying the form again if form not valid
        return render(request, 'workshops/createEditAttendees.html', {'form': form, 'formset':formset, 'event':event, 'attendance':attendance, 'divisionsMaxReachedWarnings': getDivisionsMaxReachedWarnings(event, request.user)})

class CreateEditWorkshopAttendee(CreateEditBaseEventAttendance):
    eventType = 'workshop'
    def common(self, request, event, team, sourceTeam=None):
        super().common(request, event, team)

    def get(self, request, eventID=None, attendeeID=None):
        attendance = get_object_or_404(WorkshopAttendee, pk=attendeeID)
        event = attendance.event
        self.common(request, event, attendance)

        # Get form
        form = WorkshopAttendeeForm(user = request.user, event = event, instance = attendance)

        return render(request, 'workshops/createEditAttendee.html', {'form': form, 'event':event, 'attendance':attendance, 'divisionsMaxReachedWarnings': getDivisionsMaxReachedWarnings(event, request.user)})

    def post(self, request, eventID=None, attendeeID=None):
        attendance = get_object_or_404(WorkshopAttendee, pk=attendeeID)
        event = attendance.event
        self.common(request, event, attendance)

        newattendance = attendance is None

        form = WorkshopAttendeeForm(request.POST, user = request.user, event = event, instance = attendance)

        if form.is_valid():
            form.save()
            return redirect(reverse('events:details', kwargs = {'eventID':event.id}))


        # Default to displaying the form again if form not valid
        return render(request, 'workshops/createEditAttendee.html', {'form': form, 'event':event, 'attendance':attendance, 'divisionsMaxReachedWarnings': getDivisionsMaxReachedWarnings(event, request.user)})
