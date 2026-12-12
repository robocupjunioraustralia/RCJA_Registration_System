from django.shortcuts import render, get_object_or_404, redirect
from django.core.exceptions import ValidationError, PermissionDenied
from django.contrib.auth.decorators import login_required
from django.forms import modelformset_factory, formset_factory
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseBadRequest
from django.urls import reverse

from .forms import TeamForm

import datetime

from .models import Team, TeamParticipation
from .forms import StudentRemoveForm, BaseStudentFormSet
from students.models import Student
from events.models import Event, AvailableDivision

from events.views import (
    CreateEditBaseEventAttendance,
    mentorEventAttendanceAccessPermissions,
    getDivisionsMaxReachedWarnings,
    getAvailableToCopyTeams,
)
from students.views import mentorPermission

# Create your views here.


@login_required  # TODO
def details(request, teamID):
    pass
    team = get_object_or_404(Team, pk=teamID)

    # Check event is published
    if not team.event.published():
        raise PermissionDenied("Event is not published")

    # Check administrator of this team
    if not mentorEventAttendanceAccessPermissions(request, team):
        raise PermissionDenied("You are not an administrator of this team/ attendee")

    context = {
        "team": team,
        "students": team.teamparticipation_set.all(),
        "uploadedFiles": team.mentoreventfileupload_set.all(),
    }

    return render(request, "teams/details.html", context)


class CreateEditTeam(CreateEditBaseEventAttendance):
    eventType = "competition"

    def common(self, request, event, team, sourceTeam=None):
        super().common(request, event, team)

        if sourceTeam:
            # Check source team permissions
            if not mentorEventAttendanceAccessPermissions(request, sourceTeam):
                raise PermissionDenied("You are not an administrator of this team.")

            # Check not already copied
            if Team.objects.filter(event=event, copiedFrom=sourceTeam):
                raise PermissionDenied("Team already copied to this event.")

            # Check not from the current event
            if sourceTeam.event == event:
                raise PermissionDenied("Team source event can not be same as destination event.")
            
            # Check source team event is published
            if not sourceTeam.event.published():
                raise PermissionDenied("Team source event is not published.")

            #  Check source team event year is current or previous year
            if sourceTeam.event.year.year < event.year.year - 1 or sourceTeam.event.year.year > event.year.year:
                raise PermissionDenied("Team source event year must be current or previous year.")


        self.StudentInLineFormSetFactory = formset_factory(
            formset=BaseStudentFormSet,
            form=StudentRemoveForm,
            min_num=0,
            extra=sourceTeam.teamparticipation_set.count() - 1 if sourceTeam else 0,
            max_num=event.maxMembersPerTeam,
            can_delete=team is not None,
            validate_max=True,
            validate_min=True,
        )

    def createFormset(self, request, team, initialStudents: list[TeamParticipation]|None = None, ):
        teamParticipations = []
        if initialStudents:
            for oldParticipation in initialStudents:
                teamParticipations.append({
                                                "remove": False,
                                                "id": oldParticipation.student.pk,
                                            })
        for registration in TeamParticipation.objects.filter(team=team):
            teamParticipations.append({
                                "remove": False,
                                "id": registration.student.pk,
                            })
        self.StudentInLineFormSet = self.StudentInLineFormSetFactory(
            initial=teamParticipations,
            form_kwargs={"user": request.user},
        )

    def get(self, request, eventID=None, teamID=None, sourceTeamID=None):
        sourceTeam = None
        event = None
        team = None
        if sourceTeamID is not None:
            sourceTeam = get_object_or_404(Team, pk=sourceTeamID)
            event = get_object_or_404(Event, pk=eventID)
        elif teamID is not None:
            team = get_object_or_404(Team, pk=teamID)
            event = team.event
        else:
            event = get_object_or_404(Event, pk=eventID)
        self.common(request, event, team, sourceTeam=sourceTeam)
        self.createFormset(request, team, sourceTeam.teamparticipation_set.all() if sourceTeam else None)

        formInitial = {}

        if sourceTeam:
            formInitial = {
                'name': sourceTeam.name,
                'division': sourceTeam.division,
                'campus': sourceTeam.campus,
                'hardwarePlatform': sourceTeam.hardwarePlatform,
                'softwarePlatform': sourceTeam.softwarePlatform,
            }

        # Get form
        form = TeamForm(
            instance=team, user=request.user, event=event, initial=formInitial
        )

        return render(
            request,
            "teams/createEditTeam.html",
            {
                "form": form,
                "formset": self.StudentInLineFormSet,
                "event": event,
                "team": team,
                "sourceTeam": sourceTeam,
                "divisionsMaxReachedWarnings": getDivisionsMaxReachedWarnings(
                    event, request.user
                ),
            },
        )

    def post(self, request, eventID=None, teamID=None, sourceTeamID=None):
        sourceTeam = None
        event = None
        team = None
        if sourceTeamID is not None:
            sourceTeam = get_object_or_404(Team, pk=sourceTeamID)
            event = get_object_or_404(Event, pk=eventID)
        elif teamID is not None:
            team = get_object_or_404(Team, pk=teamID)
            event = team.event
        else:
            event = get_object_or_404(Event, pk=eventID)
        self.common(request, event, team, sourceTeam=sourceTeam)
        self.createFormset(request, team)

        newTeam = team is None
        form = TeamForm(request.POST, instance=team, user=request.user, event=event)

        formset = self.StudentInLineFormSetFactory(
            request.POST,
            initial=[
                {
                    "remove": False,
                    "id": registration.student.pk,
                }
                for registration in TeamParticipation.objects.filter(team=team)
            ],
            error_messages={
                "missing_management_form": "ManagementForm data is missing or has been tampered with"
            },
            form_kwargs={"user": request.user},
        )

        if all([x.is_valid() for x in (form, formset)]):
            # Create team object but don't save so can set foreign keys
            team = form.save(commit=False)
            team.mentorUser = request.user

            if newTeam and sourceTeam:
                team.copiedFrom = sourceTeam

            # Save team
            team.save()
            for data in formset.cleaned_data:
                # See if new or repeated
                if "id" not in data:
                    print("Error: " + str(data))  # TODO
                    continue
                student = Student.objects.get(pk=data["id"])
                if not TeamParticipation.objects.filter(team=team, student=student):
                    link = TeamParticipation(team=team, student=student)
                    link.save()

            for form in formset.deleted_forms:
                student = Student.objects.get(pk=form.cleaned_data["id"])
                TeamParticipation.objects.filter(team=team, student=student).delete()

            # Redirect if add another in response
            if (
                "add_text" in request.POST
                and newTeam
                and not (
                    event.maxEventRegistrationsForSchoolReached(request.user)
                    or event.maxEventRegistrationsTotalReached()
                )
            ):
                return redirect(reverse("teams:create", kwargs={"eventID": event.id}))

            if sourceTeam:
                return redirect(
                    reverse("teams:copyTeamsList", kwargs={"eventID": event.id})
                )

            elif not newTeam:
                return redirect(reverse("teams:details", kwargs={"teamID": team.id}))

            return redirect(reverse("events:details", kwargs={"eventID": event.id}))

        return render(
            request,
            "teams/createEditTeam.html",
            {
                "form": form,
                "formset": formset,
                "students": self.StudentInLineFormSet,
                "event": event,
                "team": team,
                "sourceTeam": sourceTeam,
                "divisionsMaxReachedWarnings": getDivisionsMaxReachedWarnings(
                    event, request.user
                ),
            },
        )


def teamCreatePermissionForEvent(event):
    # Check event is published
    if not event.published():
        raise PermissionDenied("Event is not published")

    # Check registrations open
    if not event.registrationsOpen():
        raise PermissionDenied("Registration has closed for this event")

    if event.eventType != "competition":
        raise PermissionDenied("Can only copy teams for competitions")


def checkEventLimitsReached(request, event):
    if event.maxEventRegistrationsForSchoolReached(request.user):
        raise PermissionDenied(
            f"Max {event.registrationName()}s for school for this event reached. Contact the organiser if you want to register more {event.registrationName()}s for this event."
        )

    if event.maxEventRegistrationsTotalReached():
        raise PermissionDenied(
            f"Max {event.registrationName()}s for this event reached. Contact the organiser if you want to register more {event.registrationName()}s for this event."
        )


@login_required
def copyTeamsList(request, eventID):
    event = get_object_or_404(Event, pk=eventID)

    teamCreatePermissionForEvent(event)

    try:
        checkEventLimitsReached(request, event)
    except PermissionDenied:
        return redirect(reverse("events:details", kwargs={"eventID": event.id}))

    teams, copiedTeamsList, availableToCopyTeams = getAvailableToCopyTeams(
        request, event
    )
    availableToCopyTeams = availableToCopyTeams.prefetch_related(
        "teamparticipation_set", "division", "campus", "event"
    )

    copiedTeams = teams.filter(pk__in=copiedTeamsList)
    copiedTeams = copiedTeams.prefetch_related(
        "teamparticipation_set", "division", "campus", "event"
    )

    context = {
        "event": event,
        "availableToCopyTeams": availableToCopyTeams,
        "copiedTeams": copiedTeams,
        "showCampusColumn": teams.exclude(campus=None).exists(),
    }

    return render(request, "teams/copyTeamsList.html", context)
