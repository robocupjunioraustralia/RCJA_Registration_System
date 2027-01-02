from regions.models import Country
from django.test import TestCase
from django.urls import reverse
from django.http import HttpRequest
from django.core.exceptions import ValidationError

from invoices.models import Invoice, InvoicePayment
from users.models import User
from regions.models import State, Region
from schools.models import School, SchoolAdministrator, Campus
from events.models import Event, Year, Division, AvailableDivision
from coordination.models import Coordinator
from teams.models import Team, Student, HardwarePlatform, SoftwarePlatform, PlatformCategory
from eventfiles.models import MentorEventFileType, EventAvailableFileType
from association.models import AssociationMember
from userquestions.models import Question

from teams.forms import TeamForm

import datetime
# Create your tests here.

def commonSetUp(obj): #copied from events, todo refactor
    obj.username = 'user@user.com'
    obj.password = 'password'
    obj.user = user = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=obj.username, password=obj.password)
    obj.newState = State.objects.create(country=Country.objects.get(alphaCode='AUS'),
        typeCompetition=True, typeUserRegistration=True,
        name='Victoria',
        abbreviation='VIC'
    )
    obj.newRegion = Region.objects.create(
        country=Country.objects.get(alphaCode='AUS'),
        name='Test Region',
        description='test desc'
    )
    obj.newSchool = School.objects.create(
        country=Country.objects.get(alphaCode='AUS'),
        name='Melbourne High',
        state=obj.newState,
        region=obj.newRegion
    )
    obj.schoolAdministrator = SchoolAdministrator.objects.create(
        school=obj.newSchool,
        user=obj.user
    )
    obj.year = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2019)
    obj.division = Division.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Division 1 Name')

    obj.oldEvent = Event.objects.create(
        year=obj.year.year,
        state=obj.newState,
        name='test old not reg',
        eventType='competition',
        status='published',
        maxMembersPerTeam=5,
        competition_defaultEntryFee = 4,
        startDate=(datetime.datetime.now() + datetime.timedelta(days=-1)).date(),
        endDate = (datetime.datetime.now() + datetime.timedelta(days=-1)).date(),
        registrationsOpenDate = (datetime.datetime.now() + datetime.timedelta(days=-1)).date(),
        registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=-1)).date(),
        directEnquiriesTo = obj.user     
    )
    obj.oldEvent.divisions.add(obj.division)

    obj.newEvent = Event.objects.create(
        year=obj.year.year,
        state=obj.newState,
        name='test new not reg',
        eventType='competition',
        status='published',
        maxMembersPerTeam=2,
        competition_defaultEntryFee = 4,
        startDate=(datetime.datetime.now() + datetime.timedelta(days=3)).date(),
        endDate = (datetime.datetime.now() + datetime.timedelta(days=4)).date(),
        registrationsOpenDate = (datetime.datetime.now() + datetime.timedelta(days=-2)).date(),
        registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=+2)).date(),
        directEnquiriesTo = obj.user     
    )
    obj.newEventAvailableDivision = AvailableDivision.objects.create(division=obj.division, event=obj.newEvent)

    obj.oldEventWithTeams = Event.objects.create(
        year=obj.year.year,
        state=obj.newState,
        name='test old yes reg',
        eventType='competition',
        status='published',
        maxMembersPerTeam=5,
        competition_defaultEntryFee = 4,
        startDate=(datetime.datetime.now() + datetime.timedelta(days=-3)).date(),
        endDate = (datetime.datetime.now() + datetime.timedelta(days=-4)).date(),
        registrationsOpenDate = (datetime.datetime.now() + datetime.timedelta(days=-6)).date(),
        registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=-5)).date(),
        directEnquiriesTo = obj.user     
    )
    obj.oldEventWithTeams.divisions.add(obj.division)
    obj.oldEventTeam = Team.objects.create(event=obj.oldEventWithTeams, division=obj.division, school=obj.newSchool, mentorUser=obj.user, name='test')
    
    obj.newEventTeam = Team.objects.create(event=obj.newEvent, division=obj.division, school=obj.newSchool, mentorUser=obj.user, name='test new team')

    login = obj.client.login(request=HttpRequest(), username=obj.username, password=obj.password) 

def createMissingVisitingCountryQuestion(user, event):
    user.homeCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
    user.save(update_fields=['homeCountry'])
    Question.objects.create(
        country=event.getCountry(),
        shortTitle='Visiting',
        questionText='Visiting country question',
        required=True,
    )

class TestTeamCreate(TestCase): #TODO more comprehensive tests, check teams actually saved to db properly
    def setUp(self):
        commonSetUp(self)
        self.hardware = HardwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Hardware 1')
        self.software = SoftwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Software 1')

    def testPlatformsFilteredToEventCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        otherHardware = HardwarePlatform.objects.create(country=otherCountry, name='New Zealand hardware')
        otherSoftware = SoftwarePlatform.objects.create(country=otherCountry, name='New Zealand software')

        response = self.client.get(reverse('teams:create', kwargs={'eventID':self.newEvent.id}))

        form = response.context['form']
        hardwareIds = set(form.fields['hardwarePlatform'].queryset.values_list('pk', flat=True))
        softwareIds = set(form.fields['softwarePlatform'].queryset.values_list('pk', flat=True))
        self.assertIn(self.hardware.pk, hardwareIds)
        self.assertNotIn(otherHardware.pk, hardwareIds)
        self.assertIn(self.software.pk, softwareIds)
        self.assertNotIn(otherSoftware.pk, softwareIds)

    def testOpenRegoDoesLoad(self):
        response = self.client.get(reverse('teams:create',kwargs={'eventID':self.newEvent.id}))
        self.assertEqual(200, response.status_code)

    def testMissingVisitingCountryQuestionDenied(self):
        createMissingVisitingCountryQuestion(self.user, self.newEvent)

        response = self.client.get(reverse('teams:create', kwargs={'eventID': self.newEvent.id}))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'has required questions that must be completed before accessing this page.', status_code=403)

    def testCancelButtonCorrectLink(self):
        response = self.client.get(reverse('teams:create',kwargs={'eventID':self.newEvent.id}))
        self.assertContains(response, f'href = "/events/{self.newEvent.id}"')

    def testNotPublished_denied_get(self):
        self.newEvent.status = "draft"
        self.newEvent.save()

        response = self.client.get(reverse('teams:create',kwargs={'eventID':self.newEvent.id}))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Event is not published', status_code=403)

    def testClosedRegoReturnsError_get(self):
        response = self.client.get(reverse('teams:create', kwargs={'eventID':self.oldEvent.id}))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Registration has closed for this event', status_code=403)

    def testWorkshopReturnsError_get(self):
        self.newEvent.eventType = 'workshop'
        self.newEvent.save()

        response = self.client.get(reverse('teams:create', kwargs={'eventID':self.newEvent.id}))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Teams/ attendees cannot be created for this event type', status_code=403)

    # This test needs to be a POST request to properly test max team members submission - see issue #368
    # Test fails due to dynamic formsets
    # def testMaxSubmissionNumber(self):
    #     response = self.client.get(reverse('teams:create',kwargs={'eventID':self.newEvent.id}))
    #     self.assertEqual(response.status_code, 200)
    #     self.assertContains(response,'First name', self.newEvent.maxMembersPerTeam)

    def testWorkingTeamCreate(self):
        numberTeams = Team.objects.count()
        numberStudents = Student.objects.count()
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"test",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:create',kwargs={'eventID':self.newEvent.id}),data=payload,follow=False)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/events/{self.newEvent.id}")
        self.assertEqual(Team.objects.count(), numberTeams+1)
        self.assertEqual(Student.objects.count(), numberStudents+1)

    def testWorkingTeamCreate_addAnother(self):
        numberTeams = Team.objects.count()
        numberStudents = Student.objects.count()
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            'add_text': 'blah',
            "student_set-0-firstName":"test",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.newEvent.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/teams/create/{self.newEvent.id}")
        self.assertEqual(Team.objects.count(), numberTeams+1)
        self.assertEqual(Student.objects.count(), numberStudents+1)

    def testInvalidTeamCreate_badStudent(self):
        numberTeams = Team.objects.count()
        numberStudents = Student.objects.count()
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"test",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"test",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:create',kwargs={'eventID':self.newEvent.id}),data=payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Year level: Enter a whole number.")

        self.assertEqual(Team.objects.count(), numberTeams)
        self.assertEqual(Student.objects.count(), numberStudents)

    def testInvalidTeamCreate_existingName(self):
        Team.objects.create(event=self.newEvent, mentorUser=self.user, name='Test', division=self.division)
        numberTeams = Team.objects.count()
        numberStudents = Student.objects.count()
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"Test",
            "division":self.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"test",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"5",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:create',kwargs={'eventID':self.newEvent.id}),data=payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Team with this name in this event already exists')
        self.assertEqual(Team.objects.count(), numberTeams)
        self.assertEqual(Student.objects.count(), numberStudents)

    def testInvalidTeamCreate_illegalCharacterInName(self):
        numberTeams = Team.objects.count()
        numberStudents = Student.objects.count()
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"illegal%",
            "division":self.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"test",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"5",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:create',kwargs={'eventID':self.newEvent.id}),data=payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Name: Contains character that isn&#x27;t allowed. Allowed characters are a-z, A-Z, 0-9, -_ and space.")
        self.assertEqual(Team.objects.count(), numberTeams)
        self.assertEqual(Student.objects.count(), numberStudents)

    def testInvalidTeamCreate_closed(self):
        numberTeams = Team.objects.count()
        numberStudents = Student.objects.count()
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"Testnew",
            "division":self.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"test",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"5",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:create',kwargs={'eventID':self.oldEvent.id}),data=payload)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Registration has closed for this event', status_code=403)
        self.assertEqual(Team.objects.count(), numberTeams)
        self.assertEqual(Student.objects.count(), numberStudents)

class TestTeamDetails(TestCase):
    def setUp(self):
        commonSetUp(self)
        self.hardware = HardwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Hardware 1')
        self.software = SoftwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Software 1')

    def testOpenRegistrationDoesLoad(self):
        response = self.client.get(reverse('teams:details',kwargs={'teamID':self.newEventTeam.id}))
        self.assertEqual(200, response.status_code)
        self.assertContains(response, "Viewing team test new team")

    def testClosedRegistrationDoesLoad(self):
        response = self.client.get(reverse('teams:details', kwargs={'teamID':self.oldEventTeam.id}))
        self.assertEqual(200, response.status_code)
        self.assertContains(response, 'Viewing team test')

    def testOpenRegistration_editButton(self):
        response = self.client.get(reverse('teams:details',kwargs={'teamID':self.newEventTeam.id}))
        self.assertEqual(200, response.status_code)
        self.assertContains(response, f'<a href = "/teams/{self.newEventTeam.id}/edit"')

    def testClosedRegistration_noEditButton(self):
        response = self.client.get(reverse('teams:details', kwargs={'teamID':self.oldEventTeam.id}))
        self.assertEqual(200, response.status_code)
        self.assertNotContains(response, "Edit")

    def testOpenRegistration_backEventButton(self):
        response = self.client.get(reverse('teams:details',kwargs={'teamID':self.newEventTeam.id}))
        self.assertEqual(200, response.status_code)
        self.assertContains(response, f'<a href = "/events/{self.newEvent.id}')

    def testClosedRegistration_backEventButton(self):
        response = self.client.get(reverse('teams:details', kwargs={'teamID':self.oldEventTeam.id}))
        self.assertEqual(200, response.status_code)
        self.assertContains(response, f'<a href = "/events/{self.oldEventWithTeams.id}')

class TestTeamEdit(TestCase):
    def setUp(self):
        commonSetUp(self)
        self.hardware = HardwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Hardware 1')
        self.software = SoftwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Software 1')

    def testPlatformsFilteredToEventCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        otherHardware = HardwarePlatform.objects.create(country=otherCountry, name='New Zealand hardware')
        otherSoftware = SoftwarePlatform.objects.create(country=otherCountry, name='New Zealand software')

        response = self.client.get(reverse('teams:edit', kwargs={'teamID':self.newEventTeam.id}))

        form = response.context['form']
        hardwareIds = set(form.fields['hardwarePlatform'].queryset.values_list('pk', flat=True))
        softwareIds = set(form.fields['softwarePlatform'].queryset.values_list('pk', flat=True))
        self.assertIn(self.hardware.pk, hardwareIds)
        self.assertNotIn(otherHardware.pk, hardwareIds)
        self.assertIn(self.software.pk, softwareIds)
        self.assertNotIn(otherSoftware.pk, softwareIds)

    def testOpenEditDoesLoad(self):
        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}))
        self.assertEqual(200, response.status_code)

    def testCancelButtonCorrectLink_fromEvent(self):
        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id})+ "?fromEvent")
        self.assertContains(response, f'href = "/events/{self.newEvent.id}"')

    def testCancelButtonCorrectLink_fromDetails(self):
        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}))
        self.assertContains(response, f'href = "/teams/{self.newEventTeam.id}"')

    def testNotPublished_denied_get(self):
        self.newEvent.status = "draft"
        self.newEvent.save()

        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Event is not published', status_code=403)

    def testClosedEditReturnsError_get(self):
        response = self.client.get(reverse('teams:edit', kwargs={'teamID':self.oldEventTeam.id}))
        self.assertEqual(403, response.status_code)
        self.assertContains(response, 'Registration has closed for this event', status_code=403)

    def testLoadsSchoolEventMaximumReached(self):
        self.newEvent.event_maxRegistrationsPerSchool = 1
        self.newEvent.save()

        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}))
        self.assertEqual(200, response.status_code)

    def testLoadsOverallEventMaximumReached(self):
        self.newEvent.event_maxRegistrationsForEvent = 1
        self.newEvent.save()

        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}))
        self.assertEqual(200, response.status_code)

    def testLoadsSchoolDivisionMaximumReached(self):
        self.newEventAvailableDivision.division_maxRegistrationsPerSchool = 1
        self.newEventAvailableDivision.save()

        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}))
        self.assertEqual(200, response.status_code)

    def testLoadsOverallDivisionMaximumReached(self):
        self.newEventAvailableDivision.division_maxRegistrationsForDivision = 1
        self.newEventAvailableDivision.save()

        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}))
        self.assertEqual(200, response.status_code)

    def testDivisionQSValidSchoolDivisionMaximumReached(self):
        self.newEventAvailableDivision.division_maxRegistrationsPerSchool = 1
        self.newEventAvailableDivision.save()

        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}))
        self.assertContains(response, 'Division 1 Name')
        self.assertNotContains(response, 'Division 1 Name: Max teams for school for this event division reached. Contact the organiser if you want to register more teams in this division.')

    def testDivisionQSValidOverallDivisionMaximumReached(self):
        self.newEventAvailableDivision.division_maxRegistrationsForDivision = 1
        self.newEventAvailableDivision.save()

        response = self.client.get(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}))
        self.assertContains(response, 'Division 1 Name')
        self.assertNotContains(response, 'Division 1 Name: Max teams for this event division reached. Contact the organiser if you want to register more teams in this division.')

    def testClosedEditReturnsError_post(self):
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            "school":self.newSchool.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"teststringhere",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:edit', kwargs={'teamID':self.oldEventTeam.id}),data=payload)

        self.assertEqual(403, response.status_code)
        self.assertContains(response, 'Registration has closed for this event', status_code=403)

    def testAddStudentSucceeds(self):
        existingStudents = self.newEventTeam.student_set.count()
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            "school":self.newSchool.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"First 1",
            "student_set-0-lastName":"Last 1",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male",
        }
        response = self.client.post(reverse('teams:edit', kwargs={'teamID':self.newEventTeam.id}),data=payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/teams/{self.newEventTeam.id}")

        self.assertEqual(self.newEventTeam.student_set.count(), existingStudents+1)
        self.assertEqual(Student.objects.get(firstName="First 1").firstName, "First 1")

    def testAdd2StudentsSucceeds(self):
        existingStudents = self.newEventTeam.student_set.count()
        payload = {
            'student_set-TOTAL_FORMS':2,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":0,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            "school":self.newSchool.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"First 1",
            "student_set-0-lastName":"Last 1",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male",
            "student_set-1-firstName":"First 2",
            "student_set-1-lastName":"Last 2",
            "student_set-1-yearLevel":"1",
            "student_set-1-gender":"male",
        }
        response = self.client.post(reverse('teams:edit', kwargs={'teamID':self.newEventTeam.id}),data=payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/teams/{self.newEventTeam.id}")

        self.assertEqual(self.newEventTeam.student_set.count(), existingStudents+2)
        self.assertEqual(Student.objects.get(firstName="First 1").firstName, "First 1")
        self.assertEqual(Student.objects.get(firstName="First 2").firstName, "First 2")

    def testAdd3StudentsFails(self):
        existingStudents = self.newEventTeam.student_set.count()
        payload = {
            'student_set-TOTAL_FORMS':3,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":0,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            "school":self.newSchool.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"First 1",
            "student_set-0-lastName":"Last 1",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male",
            "student_set-1-firstName":"First 2",
            "student_set-1-lastName":"Last 2",
            "student_set-1-yearLevel":"1",
            "student_set-1-gender":"male",
            "student_set-2-firstName":"First 3",
            "student_set-2-lastName":"Last 3",
            "student_set-2-yearLevel":"1",
            "student_set-2-gender":"male",
        }
        response = self.client.post(reverse('teams:edit', kwargs={'teamID':self.newEventTeam.id}),data=payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please submit at most 2 forms.")

        self.assertEqual(self.newEventTeam.student_set.count(), existingStudents)
        self.assertRaises(Student.DoesNotExist, lambda: Student.objects.get(firstName="First 1"))

    def testAddStudentOverLimitIgnored_editedTotal(self):
        self.student1 = Student.objects.create(team=self.newEventTeam, firstName='First 1', lastName='Last 1', yearLevel=1, gender='male')
        self.student2 = Student.objects.create(team=self.newEventTeam, firstName='First 2', lastName='Last 2', yearLevel=1, gender='male')
        existingStudents = self.newEventTeam.student_set.count()
        payload = {
            'student_set-TOTAL_FORMS':2,
            "student_set-INITIAL_FORMS":1,
            "student_set-MIN_NUM_FORMS":0,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            "school":self.newSchool.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-id": self.student1.id,
            "student_set-0-firstName":"New 1",
            "student_set-0-lastName":"Last 1",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male",
            "student_set-2-firstName":"First 3",
            "student_set-2-lastName":"Last 3",
            "student_set-2-yearLevel":"1",
            "student_set-2-gender":"male",
        }
        response = self.client.post(reverse('teams:edit', kwargs={'teamID':self.newEventTeam.id}),data=payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/teams/{self.newEventTeam.id}")

        self.assertEqual(self.newEventTeam.student_set.count(), existingStudents)
        self.assertEqual(Student.objects.get(firstName="New 1").firstName, "New 1")
        self.assertEqual(Student.objects.get(firstName="First 2").firstName, "First 2")
        self.assertRaises(Student.DoesNotExist, lambda: Student.objects.get(firstName="First 1"))
        self.assertRaises(Student.DoesNotExist, lambda: Student.objects.get(firstName="First 3"))

    def testAddStudentOverLimitFails(self):
        self.student1 = Student.objects.create(team=self.newEventTeam, firstName='First 1', lastName='Last 1', yearLevel=1, gender='male')
        self.student2 = Student.objects.create(team=self.newEventTeam, firstName='First 2', lastName='Last 2', yearLevel=1, gender='male')
        existingStudents = self.newEventTeam.student_set.count()
        payload = {
            'student_set-TOTAL_FORMS':3,
            "student_set-INITIAL_FORMS":2,
            "student_set-MIN_NUM_FORMS":0,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            "school":self.newSchool.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-id": self.student1.id,
            "student_set-0-firstName":"New 1",
            "student_set-0-lastName":"Last 1",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male",
            "student_set-2-firstName":"First 3",
            "student_set-2-lastName":"Last 3",
            "student_set-2-yearLevel":"1",
            "student_set-2-gender":"male",
        }
        response = self.client.post(reverse('teams:edit', kwargs={'teamID':self.newEventTeam.id}),data=payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please submit at most 2 forms.")

        self.assertEqual(self.newEventTeam.student_set.count(), existingStudents)
        self.assertEqual(Student.objects.get(firstName="First 1").firstName, "First 1")
        self.assertEqual(Student.objects.get(firstName="First 2").firstName, "First 2")
        self.assertRaises(Student.DoesNotExist, lambda: Student.objects.get(firstName="New 1"))
        self.assertRaises(Student.DoesNotExist, lambda: Student.objects.get(firstName="First 3"))

    def testMissingManagementFormData(self):
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            "school":self.newSchool.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"teststringhere",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:edit', kwargs={'teamID':self.newEventTeam.id}),data=payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'ManagementForm data is missing or has been tampered with')

    def testMissingManagementFormData_invalidForm(self):
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            "school":self.newSchool.id,
            'hardwarePlatform': 'string',
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"teststringhere",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:edit', kwargs={'teamID':self.newEventTeam.id}),data=payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'ManagementForm data is missing or has been tampered with')

    def testEditStudentWithInvalidFails(self):
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.newEvent.maxMembersPerTeam,
            "name":"test team",
            "division":self.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"test2",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"test",
            "student_set-0-gender":"male"
        }
        response = self.client.post(reverse('teams:edit',kwargs={'teamID':self.newEventTeam.id}),data=payload)
        self.assertEqual(200, response.status_code)
        self.assertContains(response, "Year level: Enter a whole number.")

def newCommonSetUp(self):
        self.user1 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email1, password=self.password)

        self.state1 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name='Victoria', abbreviation='VIC')
        self.state2 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name='NSW', abbreviation='NSW')
        self.region1 = Region.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Test Region', description='test desc')
        self.region2 = Region.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Test Region2', description='test desc')

        self.user2 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email2, password=self.password, homeState=self.state1, homeRegion=self.region1)
        self.user3 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email3, password=self.password)
        self.superUser = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email_superUser, password=self.password, is_superuser=True, is_staff=True)

        self.school1 = School.objects.create(country=Country.objects.get(alphaCode='AUS'), name='School 1', state=self.state1, region=self.region1)
        self.school2 = School.objects.create(country=Country.objects.get(alphaCode='AUS'), name='School 2', state=self.state1, region=self.region1)
        self.school3 = School.objects.create(country=Country.objects.get(alphaCode='AUS'), name='School 3', state=self.state2, region=self.region2, postcode="1234")

        self.campus1 = Campus.objects.create(school=self.school1, name='Campus 1')
        self.campus2 = Campus.objects.create(school=self.school1, name='Campus 2')

        self.year = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2020)
        self.event = Event.objects.create(
            year=self.year.year,
            state=self.state1,
            name='Test event 1',
            eventType='competition',
            status='published',
            maxMembersPerTeam=5,
            entryFeeIncludesGST=True,
            competition_billingType='team',
            competition_defaultEntryFee = 50,
            startDate=(datetime.datetime.now() + datetime.timedelta(days=5)).date(),
            endDate = (datetime.datetime.now() + datetime.timedelta(days=5)).date(),
            registrationsOpenDate = (datetime.datetime.now() + datetime.timedelta(days=-10)).date(),
            registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=1)).date(),
            directEnquiriesTo = self.user1,
        )
        self.division1 = Division.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Division 1')
        self.division2 = Division.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Division 2')
        self.division3 = Division.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Division 3')
        self.division4 = Division.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Division 4', state=self.state2)

        self.country = self.state1.country
        self.country.invoiceFromName = 'From Name'
        self.country.invoiceFromDetails = 'Test Details Text'
        self.country.invoiceFooterMessage = 'Test Footer Text'
        self.country.save()

class TestTeamDetailsPermissions(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.team2 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 2', division=self.division1)
        self.team3 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 3', division=self.division1, school=self.school1)

    def testMissingVisitingCountryQuestionDenied(self):
        createMissingVisitingCountryQuestion(self.user1, self.event)
        self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(reverse('teams:details', kwargs={'teamID': self.team1.id}))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'has required questions that must be completed before accessing this page.', status_code=403)

    def testLoginRequired(self):
        url = reverse('teams:details', kwargs={'teamID':self.team1.id})
    
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Login")
    
        response = self.client.get(url)
        self.assertEqual(response.url, f"/accounts/login/?next=/teams/{self.team1.id}")
        self.assertEqual(response.status_code, 302)

    def testLoads_independent(self):
        url = reverse('teams:details', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def testDenied_notPublished(self):
        self.event.status = 'draft'
        self.event.save()

        url = reverse('teams:details', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Event is not published', status_code=403)

    def testDenied_independent(self):
        url = reverse('teams:details', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email2, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)

    def testDenied_independent_teamHasSchool(self):
        url = reverse('teams:details', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)

    def testLoads_school(self):
        url = reverse('teams:details', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email3, password=self.password)
        SchoolAdministrator.objects.create(school=self.school1, user=self.user3)

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def testDenied_school_noSchool(self):
        url = reverse('teams:details', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email3, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)

    def testDenied_school_wrongSchool(self):
        url = reverse('teams:details', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email3, password=self.password)
        SchoolAdministrator.objects.create(school=self.school2, user=self.user3)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)

    def createAvailableFileType(self, daysFromNow):
        fileType = MentorEventFileType.objects.create(country=Country.objects.get(alphaCode='AUS'), name="File Type 1")
        EventAvailableFileType.objects.create(event=self.event, fileType=fileType, uploadDeadline=(datetime.datetime.now() + datetime.timedelta(days=daysFromNow)).date())

    def makeUser1Coordinator(self):
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user1, state=self.state1, permissionLevel='full', position='Coordinator')
        AssociationMember.objects.create(user=self.user1, country=self.user1.homeCountry, birthday=(datetime.datetime.now() + datetime.timedelta(days=-20*365)).date(), rulesAcceptedDate=datetime.datetime.now(), membershipStartDate=datetime.datetime.now())

    def testCoordinatorOnlyFileMessage_notShown_mentor_beforeDeadline(self):
        self.createAvailableFileType(daysFromNow=4)

        url = reverse('teams:details', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "File upload and edit available to coordinators only (closed for mentors).")

    def testCoordinatorOnlyFileMessage_notShown_mentor_afterDeadline(self):
        self.createAvailableFileType(daysFromNow=-5)

        url = reverse('teams:details', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "File upload and edit available to coordinators only (closed for mentors).")

    def testCoordinatorOnlyFileMessage_notShown_coordinatorMentor_beforeDeadline(self):
        self.createAvailableFileType(daysFromNow=4)
        self.makeUser1Coordinator()

        url = reverse('teams:details', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "File upload and edit available to coordinators only (closed for mentors).")

    def testCoordinatorOnlyFileMessage_shown_coordinatorMentor_afterDeadline(self):
        self.createAvailableFileType(daysFromNow=-5)
        self.makeUser1Coordinator()

        url = reverse('teams:details', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "File upload and edit available to coordinators only (closed for mentors).")

class TestTeamEditPermissions(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.team2 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 2', division=self.division1)
        self.team3 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 3', division=self.division1, school=self.school1)

    def testMissingVisitingCountryQuestionDenied(self):
        createMissingVisitingCountryQuestion(self.user1, self.event)
        self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(reverse('teams:edit', kwargs={'teamID': self.team1.id}))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'has required questions that must be completed before accessing this page.', status_code=403)

    def testLoginRequired(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team1.id})
    
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Login")
    
        response = self.client.get(url)
        self.assertEqual(response.url, f"/accounts/login/?next=/teams/{self.team1.id}/edit")
        self.assertEqual(response.status_code, 302)

    def testLoads_independent(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def testDenied_independent(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email2, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)

    def testDenied_independent_teamHasSchool(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)

    def testLoads_school(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email3, password=self.password)
        SchoolAdministrator.objects.create(school=self.school1, user=self.user3)

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def testDenied_school_noSchool(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email3, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)

    def testDenied_school_wrongSchool(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email3, password=self.password)
        SchoolAdministrator.objects.create(school=self.school2, user=self.user3)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)

def createAdditionalEvents(self):
    self.previousYear = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2019)
    self.twoYearsAgo = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2018)
    self.nextYear = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2021)
    self.previousYearEvent = Event.objects.create(
        year=self.previousYear.year,
        state=self.state1,
        name='Test event 1 2019',
        eventType='competition',
        status='published',
        maxMembersPerTeam=5,
        entryFeeIncludesGST=True,
        competition_billingType='team',
        competition_defaultEntryFee = 50,
        startDate=(datetime.datetime.now() + datetime.timedelta(days=-5)).date(),
        endDate = (datetime.datetime.now() + datetime.timedelta(days=-5)).date(),
        registrationsOpenDate = (datetime.datetime.now() + datetime.timedelta(days=-10)).date(),
        registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=-6)).date(),
        directEnquiriesTo = self.user1,
    )
    self.previousYearTeam = Team.objects.create(event=self.previousYearEvent, mentorUser=self.user1, name='Team 1', division=self.division1)
    self.previousYearStudent = Student.objects.create(team=self.previousYearTeam, firstName='First 1', lastName='Last 1', yearLevel=1, gender='other')

    self.newEvent = Event.objects.create(
        year=self.year.year,
        state=self.state1,
        name='Test event 2',
        eventType='competition',
        status='published',
        maxMembersPerTeam=3,
        entryFeeIncludesGST=True,
        competition_billingType='team',
        competition_defaultEntryFee = 50,
        startDate=(datetime.datetime.now() + datetime.timedelta(days=6)).date(),
        endDate = (datetime.datetime.now() + datetime.timedelta(days=6)).date(),
        registrationsOpenDate = (datetime.datetime.now() + datetime.timedelta(days=-10)).date(),
        registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=1)).date(),
        directEnquiriesTo = self.user1,
    )
    self.newEventTeam = Team.objects.create(event=self.newEvent, mentorUser=self.user1, name='Team 2', division=self.division1)

class TestCopyTeamsList(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.team2 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 2', division=self.division1)
        self.team3 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 3', division=self.division1, school=self.school1)
        self.availableDivision1 = AvailableDivision.objects.create(event=self.event, division=self.division1)
        createAdditionalEvents(self)
        self.newEventAvailableDivision1 = AvailableDivision.objects.create(event=self.newEvent, division=self.division1)

    def testLoginRequired(self):
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.event.id})

        response = self.client.get(url, follow=True)
        self.assertContains(response, "Login")
    
        response = self.client.get(url)
        self.assertEqual(response.url, f"/accounts/login/?next=/teams/copyExisting/{self.event.id}")
        self.assertEqual(response.status_code, 302)

    def testLoadsSuccess(self):
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.event.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def testMissingVisitingCountryQuestionDenied(self):
        createMissingVisitingCountryQuestion(self.user1, self.event)
        self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(reverse('teams:copyTeamsList', kwargs={'eventID': self.event.id}))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'has required questions that must be completed before accessing this page.', status_code=403)

    def testDenied_notPublished(self):
        self.event.status = 'draft'
        self.event.save()
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.event.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Event is not published', status_code=403)

    def testDenied_registrationsClosed(self):
        self.event.registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=-1)).date()
        self.event.save()
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.event.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Registration has closed for this event', status_code=403)

    def testDenied_workshop(self):
        self.event.eventType = 'workshop'
        self.event.save()
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.event.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Teams/ attendees cannot be created for this event type', status_code=403)

    def testRedirect_eventSchoolMaxReached(self):
        self.newEvent.event_maxRegistrationsPerSchool = 1
        self.newEvent.save()
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/events/{self.newEvent.id}")

    def testRedirect_eventOverallMaxReached(self):
        self.newEvent.event_maxRegistrationsForEvent = 1
        self.newEvent.save()
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/events/{self.newEvent.id}")

    def testContext_availableToCopyTeams_containsCorrectPreviousTeams_noSchoolSelected(self):
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertIn(self.team1, response.context['availableToCopyTeams'])
        self.assertIn(self.team2, response.context['availableToCopyTeams'])
        self.assertNotIn(self.team3, response.context['availableToCopyTeams'])

    def testContext_availableToCopyTeams_containsCorrectPreviousTeams_schoolSelected(self):
        self.user1.currentlySelectedSchool = self.school1
        self.user1.save()
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertNotIn(self.team1, response.context['availableToCopyTeams'])
        self.assertNotIn(self.team2, response.context['availableToCopyTeams'])
        self.assertIn(self.team3, response.context['availableToCopyTeams'])

    def testContext_availableToCopyTeams_containsCorrectPreviousTeams_wrongSchool(self):
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email2, password=self.password)

        response = self.client.get(url)
        self.assertNotIn(self.team1, response.context['availableToCopyTeams'])
        self.assertNotIn(self.team2, response.context['availableToCopyTeams'])
        self.assertNotIn(self.team3, response.context['availableToCopyTeams'])

    def testContext_availableToCopyTeams_currentEventTeamNotIn(self):
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertNotIn(self.newEventTeam, response.context['availableToCopyTeams'])

    def testContext_availableToCopyTeams_previousYearEventTeamIn(self):
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertIn(self.previousYearTeam, response.context['availableToCopyTeams'])

    def testContext_availableToCopyTeams_twoYearsAgoEventTeamNotIn(self):
        self.previousYearEvent.year = self.twoYearsAgo.year
        self.previousYearEvent.save()
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertNotIn(self.previousYearTeam, response.context['availableToCopyTeams'])

    def testContext_availableToCopyTeams_nextYearEventTeamNotIn(self):
        self.previousYearEvent.year = self.nextYear.year
        self.previousYearEvent.save()
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertNotIn(self.previousYearTeam, response.context['availableToCopyTeams'])

    def testContext_availableToCopyTeams_copiedTeamNotIn(self):
        self.newEventTeam1Copy = Team.objects.create(event=self.newEvent, mentorUser=self.user1, name='Team 1', division=self.division1, copiedFrom=self.team1)
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertNotIn(self.team1, response.context['availableToCopyTeams'])

    def testContext_copiedTeams_uncopiedTeamNotIn(self):
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertNotIn(self.team1, response.context['copiedTeams'])

    def testContext_copiedTeams_copiedTeamIn(self):
        self.newEventTeam1Copy = Team.objects.create(event=self.newEvent, mentorUser=self.user1, name='Team 1', division=self.division1, copiedFrom=self.team1)
        url = reverse('teams:copyTeamsList', kwargs={'eventID': self.newEvent.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(url)
        self.assertIn(self.team1, response.context['copiedTeams'])

class TestCopyTeam(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.student1 = Student.objects.create(team=self.team1, firstName='First 1', lastName='Last 1', yearLevel=1, gender='other')
        self.student2 = Student.objects.create(team=self.team1, firstName='First 2', lastName='Last 2', yearLevel=2, gender='other')
        self.team2 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 2', division=self.division1)
        self.team3 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 3', division=self.division1, school=self.school1)
        createAdditionalEvents(self)
        self.hardware = HardwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Hardware 1')
        self.software = SoftwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Software 1')

    def testGetLoads(self):
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def testMissingVisitingCountryQuestionDenied(self):
        createMissingVisitingCountryQuestion(self.user1, self.newEvent)
        self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        response = self.client.get(reverse(
            'teams:copyTeam',
            kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id},
        ))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'has required questions that must be completed before accessing this page.', status_code=403)

    def testContext_formInitialFilled(self):
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.context['form']['name'].value(), self.team1.name)
        self.assertEqual(response.context['form']['division'].value(), self.team1.division.pk)
        self.assertEqual(response.context['form']['campus'].value(), None)

    def testContext_studentInitialFilled(self):
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        # Check student 1
        self.assertEqual(response.context['formset'][0]['firstName'].value(), self.student1.firstName)
        self.assertEqual(response.context['formset'][0]['lastName'].value(), self.student1.lastName)
        self.assertEqual(response.context['formset'][0]['yearLevel'].value(), self.student1.yearLevel)
        # Check student 2
        self.assertEqual(response.context['formset'][1]['firstName'].value(), self.student2.firstName)
        self.assertEqual(response.context['formset'][1]['lastName'].value(), self.student2.lastName)
        self.assertEqual(response.context['formset'][1]['yearLevel'].value(), self.student2.yearLevel)

    def testContext_studentYearIncremented(self):
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.previousYearTeam.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.context['formset'][0]['yearLevel'].value(), self.previousYearTeam.student_set.first().yearLevel + 1)

    def testDenied_notPublished(self):
        self.newEvent.status = 'draft'
        self.newEvent.save()
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Event is not published', status_code=403)

    def testDenied_registrationsClosed(self):
        self.newEvent.registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=-1)).date()
        self.newEvent.save()
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Registration has closed for this event', status_code=403)

    def testDenied_workshop(self):
        self.newEvent.eventType = 'workshop'
        self.newEvent.save()
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Teams/ attendees cannot be created for this event type', status_code=403)

    def testDenied_teamEventNotPublished(self):
        self.event.status = 'draft'
        self.event.save()
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Team source event is not published.', status_code=403)

    def testDenied_noTeamPermission(self):
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email2, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team.', status_code=403)

    def testDenied_alreadyCopied(self):
        self.newEventTeam1Copy = Team.objects.create(event=self.newEvent, mentorUser=self.user1, name='Team 1', division=self.division1, copiedFrom=self.team1)
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Team already copied to this event.', status_code=403)

    def testDenied_teamInEvent(self):
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.newEventTeam.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Team source event can not be same as destination event.', status_code=403)

    def testSuccess_teamPreviousYear(self):
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.previousYearTeam.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def testDenied_teamTwoYearsAgo(self):
        self.previousYearEvent.year = self.twoYearsAgo.year
        self.previousYearEvent.save()
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.previousYearTeam.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Team source event year must be current or previous year.', status_code=403)

    def testDenied_teamNextYear(self):
        self.previousYearEvent.year = self.nextYear.year
        self.previousYearEvent.save()
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.previousYearTeam.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Team source event year must be current or previous year.', status_code=403)

    def testSuccess_post(self):
        self.newEventAvailableDivision1 = AvailableDivision.objects.create(event=self.newEvent, division=self.team1.division)
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":1,
            "name":self.team1.name,
            "division":self.team1.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"test",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male"
        }
        response = self.client.post(url, data=payload)
        self.assertEqual(response.status_code, 302)

    def testSuccess_copiedFromSet(self):
        self.newEventAvailableDivision1 = AvailableDivision.objects.create(event=self.newEvent, division=self.team1.division)
        self.assertEqual(Team.objects.filter(copiedFrom=self.team1).count(), 0)

        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":1,
            "name":self.team1.name,
            "division":self.team1.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"test",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male"
        }
        response = self.client.post(url, data=payload)
        self.assertEqual(Team.objects.filter(copiedFrom=self.team1).count(), 1)

    def testSuccess_correctRedirect(self):
        self.newEventAvailableDivision1 = AvailableDivision.objects.create(event=self.newEvent, division=self.team1.division)
        url = reverse('teams:copyTeam', kwargs={'eventID': self.newEvent.id, 'sourceTeamID': self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":1,
            "name":self.team1.name,
            "division":self.team1.division.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            "student_set-0-firstName":"test",
            "student_set-0-lastName":"test",
            "student_set-0-yearLevel":"1",
            "student_set-0-gender":"male"
        }
        response = self.client.post(url, data=payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/teams/copyExisting/{self.newEvent.id}")

class TestTeamDelete(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.team2 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 2', division=self.division1)
        self.team3 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 3', division=self.division1, school=self.school1)

    def testLoginRequired(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team1.id})
    
        response = self.client.delete(url, follow=True)
        self.assertContains(response, "Login")

        response = self.client.delete(url)
        self.assertEqual(response.url, f"/accounts/login/?next=/teams/{self.team1.id}/edit")
        self.assertEqual(response.status_code, 302)

    def testDenied_independent(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team1.id})
        login = self.client.login(request=HttpRequest(), username=self.email2, password=self.password)
    
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)
        Team.objects.get(pk=self.team1.pk)

    def testDenied_independent_teamHasSchool(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
    
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)
        Team.objects.get(pk=self.team3.pk)

    def testDenied_school_noSchool(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email3, password=self.password)
    
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)
        Team.objects.get(pk=self.team3.pk)

    def testDenied_school_wrongSchool(self):
        url = reverse('teams:edit', kwargs={'teamID':self.team3.id})
        login = self.client.login(request=HttpRequest(), username=self.email3, password=self.password)
        SchoolAdministrator.objects.create(school=self.school2, user=self.user3)
    
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team', status_code=403)
        Team.objects.get(pk=self.team3.pk)

    def testSuccess(self):
        Team.objects.get(pk=self.team1.pk)
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        url = reverse('teams:edit', kwargs={'teamID':self.team1.id})
        
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 204)
        self.assertRaises(Team.DoesNotExist, lambda: Team.objects.get(pk=self.team1.pk))

    def testWrongEndpointDenied_eventID(self):
        Team.objects.get(pk=self.team1.pk)
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        url = reverse('teams:create', kwargs={'eventID': self.team1.event.id})

        response = self.client.delete(url)
        self.assertEqual(response.status_code, 403)
        Team.objects.get(pk=self.team1.pk)

    def testWrongEndpointDenied_sourceTeamID(self):
        Team.objects.get(pk=self.team1.pk)
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        url = reverse('teams:copyTeam', kwargs={'eventID': self.team1.event.id, 'sourceTeamID':self.team1.id})

        response = self.client.delete(url)
        self.assertEqual(response.status_code, 403)
        Team.objects.get(pk=self.team1.pk)

    def testDenied_closed(self):
        self.event.registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=-1)).date()
        self.event.save()
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        url = reverse('teams:edit', kwargs={'teamID':self.team1.id})
        
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Registration has closed for this event', status_code=403)
        Team.objects.get(pk=self.team1.pk)

class TestPlatformClean(TestCase):
    def setUp(self):
        commonSetUp(self)

    def testPlatformCategoryCountryCannotChangeWithPlatform(self):
        category = PlatformCategory.objects.create(country=self.newState.country, name='Existing category')
        HardwarePlatform.objects.create(country=self.newState.country, name='Existing hardware', category=category)
        SoftwarePlatform.objects.create(country=self.newState.country, name='Existing software', category=category)
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        category.country = otherCountry
        self.assertRaises(ValidationError, category.full_clean)

    def testPlatformCategoryCountryCanChangeWithoutPlatform(self):
        category = PlatformCategory.objects.create(country=self.newState.country, name='Category without platforms')
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        category.country = otherCountry
        try:
            category.full_clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testHardwareAndSoftwareCategoriesMustMatchCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        category = PlatformCategory.objects.create(country=otherCountry, name='NZ category')
        hardware = HardwarePlatform(country=self.newState.country, name='Invalid hardware', category=category)
        software = SoftwarePlatform(country=self.newState.country, name='Invalid software', category=category)
        self.assertRaises(ValidationError, hardware.full_clean)
        self.assertRaises(ValidationError, software.full_clean)

    def testHardwareAndSoftwareCategoriesCanMatchCountry(self):
        category = PlatformCategory.objects.create(country=self.newState.country, name='Matching category')
        hardware = HardwarePlatform(country=self.newState.country, name='Valid hardware', category=category)
        software = SoftwarePlatform(country=self.newState.country, name='Valid software', category=category)
        try:
            hardware.full_clean()
            software.full_clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

class TestPlatformCategoryMethods(TestCase):
    def setUp(self):
        commonSetUp(self)
        self.category = PlatformCategory.objects.create(country=self.newState.country, name='Test category')

    def testGetCountry(self):
        self.assertEqual(self.category.getCountry(), self.newState.country)

class TestHardwarePlatformMethods(TestCase):
    def setUp(self):
        commonSetUp(self)
        self.hardware = HardwarePlatform.objects.create(country=self.newState.country, name='Test hardware')

    def testGetCountry(self):
        self.assertEqual(self.hardware.getCountry(), self.newState.country)

class TestSoftwarePlatformMethods(TestCase):
    def setUp(self):
        commonSetUp(self)
        self.software = SoftwarePlatform.objects.create(country=self.newState.country, name='Test software')

    def testGetCountry(self):
        self.assertEqual(self.software.getCountry(), self.newState.country)

class TestTeamClean(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.team1 = Team(event=self.event, mentorUser=self.user1, school=self.school1, name='Team 1', division=self.division1)
        self.team2 = Team(event=self.event, mentorUser=self.user1, school=self.school2, name='Team 2', division=self.division1)
        self.schoolAdmin1 = SchoolAdministrator.objects.create(school=self.school1, user=self.user1)
        self.schoolAdmin2 = SchoolAdministrator.objects.create(school=self.school2, user=self.user1)

    def testWrongEventType(self):
        self.event.eventType = 'workshop'
        self.event.save()

        self.assertRaises(ValidationError, self.team1.clean)

    def testNoCampus(self):
        try:
            self.team1.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testCampusValid(self):
        self.team1.campus = self.campus1
        try:
            self.team1.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testCampusWrongSchool(self):
        self.team2.campus = self.campus1
        self.assertRaises(ValidationError, self.team2.clean)

    def testDivisionWrongState(self):
        self.team1.division = self.division4
        self.assertRaises(ValidationError, self.team1.clean)     

    def testDivisionWrongCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        otherDivision = Division.objects.create(country=otherCountry, name='New Zealand division')
        self.team1.division = otherDivision

        self.assertRaises(ValidationError, self.team1.clean)

    def testHardwarePlatformWrongCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.team1.hardwarePlatform = HardwarePlatform.objects.create(country=otherCountry, name='New Zealand hardware')

        with self.assertRaises(ValidationError) as context:
            self.team1.clean()

        self.assertEqual(
            context.exception.message_dict['hardwarePlatform'],
            ['Hardware platform country does not match the event country.'],
        )

    def testSoftwarePlatformWrongCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.team1.softwarePlatform = SoftwarePlatform.objects.create(country=otherCountry, name='New Zealand software')

        with self.assertRaises(ValidationError) as context:
            self.team1.clean()

        self.assertEqual(
            context.exception.message_dict['softwarePlatform'],
            ['Software platform country does not match the event country.'],
        )

    def testHardwareAndSoftwarePlatformsMatchEventCountry(self):
        self.team1.hardwarePlatform = HardwarePlatform.objects.create(country=self.country, name='Australian hardware')
        self.team1.softwarePlatform = SoftwarePlatform.objects.create(country=self.country, name='Australian software')

        try:
            self.team1.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testHardwareAndSoftwarePlatformsBlank(self):
        self.team1.hardwarePlatform = None
        self.team1.softwarePlatform = None

        try:
            self.team1.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testCheckMentorIsAdminOfSchool_noSchool(self):
        self.team3 = Team(event=self.event, mentorUser=self.user1, name='Team 3', division=self.division1)
        try:
            self.team3.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testCheckMentorIsAdminOfSchool(self):
        self.team3 = Team(event=self.event, mentorUser=self.user1, school=self.school1, name='Team 3', division=self.division1)
        try:
            self.team3.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testCheckMentorIsAdminOfSchool_existing(self):
        self.schoolAdmin1.delete()
        self.team3 = Team.objects.create(event=self.event, mentorUser=self.user1, school=self.school1, name='Team 3', division=self.division1)
        try:
            self.team3.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testCheckMentorIsAdminOfSchool_notAdmin(self):
        self.schoolAdmin1.delete()
        self.team3 = Team(event=self.event, mentorUser=self.user1, school=self.school1, name='Team 3', division=self.division1)
        self.assertRaises(ValidationError, self.team3.clean)

class TestInvoiceMethods(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)

    def testCampusInvoicingDisabled_noSchool(self):
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.assertEqual(self.team1.campusInvoicingEnabled(), False)

    def testCampusInvoicingDisabled(self):
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, school=self.school1, name='Team 1', division=self.division1)
        self.assertEqual(self.team1.campusInvoicingEnabled(), False)

    def testCampusInvoicingEnabled(self):
        self.invoice1 = Invoice.objects.create(country=Country.objects.get(alphaCode='AUS'), event=self.event, invoiceToUser=self.user1, school=self.school1, campus=self.campus1)
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, school=self.school1, name='Team 1', division=self.division1)
        self.assertEqual(self.team1.campusInvoicingEnabled(), True)

    def testSave_NoSchool_NoExistingInvoice(self):
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=None).count(), 0)

        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=None).count(), 1)

    def testSave_NoSchool_NoExistingInvoice_freeEvent(self):
        self.event.competition_defaultEntryFee = 0
        self.event.save()
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=None).count(), 0)

        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=None).count(), 0)

    def testSave_NoSchool_ExistingInvoice(self):
        self.invoice1 = Invoice.objects.create(country=Country.objects.get(alphaCode='AUS'), event=self.event, invoiceToUser=self.user1, school=None)
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=None).count(), 1)

        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=None).count(), 1)

    def testSave_CampusInvoicingDisabled_NoExistingInvoice(self):
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=self.school1).count(), 0)

        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, school=self.school1, name='Team 1', division=self.division1)
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=self.school1).count(), 1)

    def testSave_CampusInvoicingDisabled_ExistingInvoice(self):
        self.invoice1 = Invoice.objects.create(country=Country.objects.get(alphaCode='AUS'), event=self.event, invoiceToUser=self.user1, school=self.school1)
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=self.school1).count(), 1)

        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, school=self.school1, name='Team 1', division=self.division1)
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=self.school1).count(), 1)

    def testSave_CampusInvoicingEnabled_NoExistingInvoice(self):
        self.invoice1 = Invoice.objects.create(country=Country.objects.get(alphaCode='AUS'), event=self.event, invoiceToUser=self.user1, school=self.school1, campus=self.campus1)

        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=self.school1, campus=self.campus2).count(), 0)

        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, school=self.school1, campus=self.campus2, name='Team 1', division=self.division1)
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=self.school1, campus=self.campus2).count(), 1)

    def testSave_CampusInvoicingEnabled_ExistingInvoice(self):
        self.invoice1 = Invoice.objects.create(country=Country.objects.get(alphaCode='AUS'), event=self.event, invoiceToUser=self.user1, school=self.school1, campus=self.campus1)
        self.invoice2 = Invoice.objects.create(country=Country.objects.get(alphaCode='AUS'), event=self.event, invoiceToUser=self.user1, school=self.school1, campus=self.campus2)

        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=self.school1, campus=self.campus2).count(), 1)

        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, school=self.school1, campus=self.campus2, name='Team 1', division=self.division1)
        self.assertEqual(Invoice.objects.filter(event=self.event, invoiceToUser=self.user1, school=self.school1, campus=self.campus2).count(), 1)

class TestTeamMethods(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user2, name='Team 1', division=self.division1)
        self.team2 = Team.objects.create(event=self.event, mentorUser=self.user2, name='Team 2', school=self.school2, division=self.division1)
        self.team3 = Team.objects.create(event=self.event, mentorUser=self.user2, name='Team 3', school=self.school3, division=self.division1)
        self.user2.first_name = 'First'
        self.user2.last_name = 'Last'
        self.user2.save()

    def testGetState(self):
        self.assertEqual(self.team1.getState(), self.state1)

    def testGetCountry(self):
        self.assertEqual(self.team1.getCountry(), self.team1.event.state.country)

    def testHomeState_school(self):
        self.assertEqual(self.team3.homeState(), self.state2)

    def testHomeState_noSchool(self):
        self.assertEqual(self.team1.homeState(), self.state1)

    def testHomeRegion_school(self):
        self.assertEqual(self.team3.homeRegion(), self.region2)

    def testHomeRegion_noSchool(self):
        self.assertEqual(self.team1.homeRegion(), self.region1)

    def testSchoolPostcode_school(self):
        self.assertEqual(self.team3.schoolPostcode(), "1234")

    def testSchoolPostcode_noSchool(self):
        self.assertEqual(self.team1.schoolPostcode(), None)

    def testEventAttendanceType(self):
        self.assertEqual(self.team1.eventAttendanceType(), 'team')

    def testChildObject(self):
        self.assertEqual(self.team1.childObject(), self.team1)

    def test_strNameAndSchool_no_school(self):
        self.assertEqual(self.team1.strNameAndSchool(), "Team 1 (First Last)")

    def test_strNameAndSchool_school(self):
        self.assertEqual(self.team2.strNameAndSchool(), "Team 2 (School 2)")

    def testMentorUserName(self):
        self.assertEqual(self.team1.mentorUserName(), 'First Last')

    def testMentorUserEmail(self):
        self.assertEqual(self.team1.mentorUserEmail(), self.email2)

    def test_deedSummary_no_students(self):
        self.assertEqual(self.team1.deedSummary(), '0/0')

    def test_deedSummary_incomplete(self):
        Student.objects.create(team=self.team1, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        self.assertEqual(self.team1.deedSummary(), '0/1')

    def test_deedSummary_complete_and_incomplete(self):
        from participationdeeds.models import ParticipationDeed
        student1 = Student.objects.create(team=self.team1, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        Student.objects.create(team=self.team1, firstName='Bob', lastName='Jones', yearLevel=8, gender='male')
        deed = ParticipationDeed.objects.create(
            parentName='Parent Name',
            submittedFirstName='Alice',
            submittedLastName='Smith',
            submittedYearLevel=7,
            originalEvent=self.event,
        )
        student1.participationDeed = deed
        student1.save()
        self.assertEqual(self.team1.deedSummary(), '1/2')

    def test_student_teamPK(self):
        student = Student.objects.create(team=self.team1, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        self.assertEqual(student.teamPK(), self.team1.pk)

    def test_student_participationDeedComplete_incomplete(self):
        student = Student.objects.create(team=self.team1, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        self.assertEqual(student.participationDeedComplete(), False)

    def test_student_participationDeedComplete_complete(self):
        from participationdeeds.models import ParticipationDeed
        student = Student.objects.create(team=self.team1, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        deed = ParticipationDeed.objects.create(
            parentName='Parent Name',
            submittedFirstName='Alice',
            submittedLastName='Smith',
            submittedYearLevel=7,
            originalEvent=self.event,
        )
        student.participationDeed = deed
        student.save()
        self.assertEqual(student.participationDeedComplete(), True)

    def test_student_participationDeedParentName_incomplete(self):
        student = Student.objects.create(team=self.team1, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        self.assertEqual(student.participationDeedParentName(), '')

    def test_student_participationDeedParentName_complete(self):
        from participationdeeds.models import ParticipationDeed
        student = Student.objects.create(team=self.team1, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        deed = ParticipationDeed.objects.create(
            parentName='Parent Name',
            submittedFirstName='Alice',
            submittedLastName='Smith',
            submittedYearLevel=7,
            originalEvent=self.event,
        )
        student.participationDeed = deed
        student.save()
        self.assertEqual(student.participationDeedParentName(), 'Parent Name')

    def test_student_participationDeedSignedDateTime_incomplete(self):
        student = Student.objects.create(team=self.team1, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        self.assertEqual(student.participationDeedSignedDateTime(), '')

    def test_student_participationDeedSignedDateTime_complete(self):
        from participationdeeds.models import ParticipationDeed
        student = Student.objects.create(team=self.team1, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        deed = ParticipationDeed.objects.create(
            parentName='Parent Name',
            submittedFirstName='Alice',
            submittedLastName='Smith',
            submittedYearLevel=7,
            originalEvent=self.event,
        )
        student.participationDeed = deed
        student.save()
        self.assertEqual(student.participationDeedSignedDateTime(), deed.signedDateTime)

class TestStudentMethods(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.team = Team.objects.create(
            event=self.event,
            mentorUser=self.user1,
            name='Student methods team',
            division=self.division1,
        )
        self.student = Student(
            team=self.team,
            firstName='Test',
            lastName='Student',
            yearLevel=7,
            gender='other',
        )

    def testGetState(self):
        self.assertEqual(self.student.getState(), self.state1)

    def testGetCountry(self):
        self.assertEqual(self.student.getCountry(), self.country)

class TestTeamAdminMethods(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        from django.contrib.admin.sites import site
        from teams.admin import StudentInline
        newCommonSetUp(self)
        self.team = Team.objects.create(event=self.event, mentorUser=self.user2, name='Team Admin', division=self.division1)
        self.inline = StudentInline(Team, site)

    def test_participationDeedStatus_unsaved(self):
        student = Student(team=self.team, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        self.assertEqual(self.inline.participationDeedStatus(student), '')

    def test_participationDeedStatus_incomplete(self):
        student = Student.objects.create(team=self.team, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        self.assertEqual(self.inline.participationDeedStatus(student), 'Incomplete')

    def test_participationDeedStatus_complete(self):
        from participationdeeds.models import ParticipationDeed
        student = Student.objects.create(team=self.team, firstName='Alice', lastName='Smith', yearLevel=7, gender='female')
        deed = ParticipationDeed.objects.create(
            parentName='Parent Name',
            submittedFirstName='Alice',
            submittedLastName='Smith',
            submittedYearLevel=7,
            originalEvent=self.event,
        )
        student.participationDeed = deed
        student.save()
        self.assertEqual(self.inline.participationDeedStatus(student), 'Complete (Parent Name)')

class TestTeamCreationFormValidation_School(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.availableDivision = AvailableDivision.objects.create(division=self.division1, event=self.event)
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, school=self.school1, name='Team 1', division=self.division1)
        self.team2 = Team.objects.create(event=self.event, mentorUser=self.user2, school=self.school2, name='Team 2', division=self.division1)
        self.admin1 = SchoolAdministrator.objects.create(school=self.school1, user=self.user1)
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        self.schoolAssertValue = self.school1

        self.hardware = HardwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Hardware 1')
        self.software = SoftwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Software 1')

    def testValidCreate(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "student_set-0-firstName": "First",
            "student_set-0-lastName": "Last",
            "student_set-0-yearLevel": 7,
            "student_set-0-gender": "male",
            "name":"Team 8",
            "division":self.division1.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Team.objects.filter(school=self.schoolAssertValue).count(), 2)

    def testInValidCreate_noStudents(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        payload = {
            'student_set-TOTAL_FORMS':0,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "name":"Team 8",
            "division":self.division1.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please submit at least 1 form.")
        self.assertEqual(Team.objects.filter(school=self.schoolAssertValue).count(), 1)

    def testInValidCreate_schoolEventMax(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        self.event.event_maxRegistrationsPerSchool = 1
        self.event.save()

        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "student_set-0-firstName": "First",
            "student_set-0-lastName": "Last",
            "student_set-0-yearLevel": 7,
            "student_set-0-gender": "male",
            "name":"Team 3",
            "division":self.division1.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Max teams for school for this event reached. Contact the organiser if you want to register more teams for this event.", status_code=403)
        self.assertEqual(Team.objects.filter(school=self.schoolAssertValue).count(), 1)
        self.assertEqual(Team.objects.filter(event=self.event).count(), 2)

    def testValidCreate_schoolEventMaxReached_redirectAddAnotherIgnored(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        self.event.event_maxRegistrationsPerSchool = 2
        self.event.save()

        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "student_set-0-firstName": "First",
            "student_set-0-lastName": "Last",
            "student_set-0-yearLevel": 7,
            "student_set-0-gender": "male",
            "name":"Team 3",
            "division":self.division1.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            'add_text': 'blah',
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/events/{self.event.id}")

    def testValidCreate_overallEventMaxReached_redirectAddAnotherIgnored(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        self.event.event_maxRegistrationsForEvent = 3
        self.event.save()

        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "student_set-0-firstName": "First",
            "student_set-0-lastName": "Last",
            "student_set-0-yearLevel": 7,
            "student_set-0-gender": "male",
            "name":"Team 3",
            "division":self.division1.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
            'add_text': 'blah',
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/events/{self.event.id}")

    def testInValidCreate_overallEventMax(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        self.event.event_maxRegistrationsForEvent = 2
        self.event.save()

        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "student_set-0-firstName": "First",
            "student_set-0-lastName": "Last",
            "student_set-0-yearLevel": 7,
            "student_set-0-gender": "male",
            "name":"Team 3",
            "division":self.division1.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Max teams for this event reached. Contact the organiser if you want to register more teams for this event.", status_code=403)
        self.assertEqual(Team.objects.filter(school=self.schoolAssertValue).count(), 1)
        self.assertEqual(Team.objects.filter(event=self.event).count(), 2)

    def testInValidCreate_schoolDivisionMax(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        self.availableDivision.division_maxRegistrationsPerSchool = 1
        self.availableDivision.save()

        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "student_set-0-firstName": "First",
            "student_set-0-lastName": "Last",
            "student_set-0-yearLevel": 7,
            "student_set-0-gender": "male",
            "name":"Team 3",
            "division":self.division1.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Division: Select a valid choice. That choice is not one of the available choices.")
        self.assertContains(response, "Division 1: Max teams for school for this event division reached. Contact the organiser if you want to register more teams in this division.")
        self.assertEqual(Team.objects.filter(school=self.schoolAssertValue).count(), 1)
        self.assertEqual(Team.objects.filter(event=self.event).count(), 2)

    def testGet_schoolDivisionMax(self):
        self.availableDivision.division_maxRegistrationsPerSchool = 1
        self.availableDivision.save()

        response = self.client.get(reverse('teams:create', kwargs={'eventID':self.event.id}), follow=False)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Division 1: Max teams for school for this event division reached. Contact the organiser if you want to register more teams in this division.")

    def testInValidCreate_overallDivisionMax(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        self.availableDivision.division_maxRegistrationsForDivision = 2
        self.availableDivision.save()

        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "student_set-0-firstName": "First",
            "student_set-0-lastName": "Last",
            "student_set-0-yearLevel": 7,
            "student_set-0-gender": "male",
            "name":"Team 3",
            "division":self.division1.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Division: Select a valid choice. That choice is not one of the available choices.")
        self.assertContains(response, "Division 1: Max teams for this event division reached. Contact the organiser if you want to register more teams in this division.")
        self.assertEqual(Team.objects.filter(school=self.schoolAssertValue).count(), 1)
        self.assertEqual(Team.objects.filter(event=self.event).count(), 2)

    def testGet_overallDivisionMax(self):
        self.availableDivision.division_maxRegistrationsForDivision = 2
        self.availableDivision.save()

        response = self.client.get(reverse('teams:create', kwargs={'eventID':self.event.id}), follow=False)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Division 1: Max teams for this event division reached. Contact the organiser if you want to register more teams in this division.")

    def testInValidCreate_division(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "student_set-0-firstName": "First",
            "student_set-0-lastName": "Last",
            "student_set-0-yearLevel": 7,
            "student_set-0-gender": "male",
            "name":"Team 3",
            "division":self.division2.id,
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Division: Select a valid choice. That choice is not one of the available choices.")
        self.assertEqual(Team.objects.filter(school=self.schoolAssertValue).count(), 1)

    def testInValidCreate_divisionMissing(self):
        self.assertEqual(self.user1.currentlySelectedSchool, self.schoolAssertValue)
        payload = {
            'student_set-TOTAL_FORMS':1,
            "student_set-INITIAL_FORMS":0,
            "student_set-MIN_NUM_FORMS":1,
            "student_set-MAX_NUM_FORMS":self.event.maxMembersPerTeam,
            "student_set-0-firstName": "First",
            "student_set-0-lastName": "Last",
            "student_set-0-yearLevel": 7,
            "student_set-0-gender": "male",
            "name":"Team 3",
            'hardwarePlatform': self.hardware.id,
            'softwarePlatform': self.software.id,
        }
        response = self.client.post(reverse('teams:create', kwargs={'eventID':self.event.id}), data=payload, follow=False)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required.")
        self.assertEqual(Team.objects.filter(school=self.schoolAssertValue).count(), 1)

class TestTeamCreationFormValidation_Independent(TestTeamCreationFormValidation_School):
    def setUp(self):
        newCommonSetUp(self)
        self.availableDivision = AvailableDivision.objects.create(division=self.division1, event=self.event)
        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.team2 = Team.objects.create(event=self.event, mentorUser=self.user2, school=self.school2, name='Team 2', division=self.division1)
        login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        self.schoolAssertValue = None

        self.hardware = HardwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Hardware 1')
        self.software = SoftwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Software 1')

# Unit tests

# Forms

class TestTeamForm(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.availableDivision = AvailableDivision.objects.create(division=self.division1, event=self.event)
        self.hardwarePlatform = HardwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='H1')
        self.softwarePlatform = SoftwarePlatform.objects.create(country=Country.objects.get(alphaCode='AUS'), name='H1')

    def createForm(self, data):
        return TeamForm(data=data, event=self.event, user=self.user1)

    def testFieldsRequired(self):
        form = self.createForm({})

        self.assertEqual(form.is_valid(), False)
        self.assertEqual(form.errors["division"], ["This field is required."])
        self.assertEqual(form.errors["name"], ["This field is required."])
        self.assertEqual(form.errors["hardwarePlatform"], ["This field is required."])
        self.assertEqual(form.errors["softwarePlatform"], ["This field is required."])

    def testValidForm(self):
        form = self.createForm({
            'division': self.division1.id,
            'name': 'A team name',
            'hardwarePlatform': self.hardwarePlatform.id,
            'softwarePlatform': self.softwarePlatform.id,
        })

        self.assertTrue(form.is_valid())

    def testInvalidForm_division(self):
        form = self.createForm({
            'division': self.division2.id,
            'name': 'A team name',
            'hardwarePlatform': self.hardwarePlatform.id,
            'softwarePlatform': self.softwarePlatform.id,
        })

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["division"], ["Select a valid choice. That choice is not one of the available choices."])

    def testInvalidForm_divisionMaxReached(self):
        self.availableDivision.division_maxRegistrationsForDivision = 0
        self.availableDivision.save()

        form = self.createForm({
            'division': self.division1.id,
            'name': 'A team name',
            'hardwarePlatform': self.hardwarePlatform.id,
            'softwarePlatform': self.softwarePlatform.id,
        })

        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors["division"], ["Select a valid choice. That choice is not one of the available choices."])
