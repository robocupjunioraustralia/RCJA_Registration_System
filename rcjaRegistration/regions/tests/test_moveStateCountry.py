from common.baseTests import createStates, createUsers, createSchools, createEvents, createTeams, createWorkshopAttendees, createQuestionsAndResponses, createCountry2

from django.apps import apps
from django.contrib.admin.models import LogEntry
from django.http import HttpRequest
from django.test import TestCase
from django.urls import reverse

import datetime

from association.models import AssociationMember
from coordination.models import Coordinator
from eventfiles.models import EventAvailableFileType, MentorEventFileType
from events.models import AvailableDivision, BaseEventAttendance, Division, DivisionCategory, Event, Year
from invoices.models import Invoice
from regions.models import Country, Region, State
from regions.moveStateCountry import SHARED_OBJECTS, STATE_OBJECTS
from schools.models import School
from teams.models import HardwarePlatform, PlatformCategory, SoftwarePlatform, Team
from userquestions.models import QuestionResponse
from users.models import User

class Base_Test_MoveStateCountry(TestCase):
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        createSchools(cls)
        createEvents(cls)
        createTeams(cls)
        createWorkshopAttendees(cls)
        createQuestionsAndResponses(cls)
        cls.oldCountry = cls.state1.country
        cls.newCountry = Country.objects.create(name='Fiji', alphaCode='FJI')

    def setUp(self):
        self.client.login(request=HttpRequest(), username=self.email_user_state1_super1, password=self.password)

    def url(self):
        return reverse('regions:adminMoveStateCountry', args=[self.state1.id])

    def confirmationText(self):
        return f'Confirm move of State 1 to {self.newCountry.name}'

    def preview(self, country=None):
        return self.client.post(self.url(), {'country': (country or self.newCountry).pk})

    def submit(self, changesHash, **data):
        return self.client.post(self.url(), {
            'country': self.newCountry.pk,
            'changesHash': changesHash,
            'confirmation': self.confirmationText(),
            'move': 'Move',
            **data,
        })

    def move(self):
        """Preview then confirm, returns the sections that were previewed"""
        response = self.preview()
        self.assertEqual(response.context['form'].errors, {})
        self.assertRedirects(self.submit(response.context['changesHash']), reverse('admin:regions_state_changelist'))
        return response.context['sections']

    def assertNotMoved(self):
        self.assertEqual(State.objects.get(pk=self.state1.pk).country, self.oldCountry)
        self.assertFalse(LogEntry.objects.exists())

    def assertCountry(self, obj, country, field='country'):
        self.assertEqual(getattr(type(obj).objects.get(pk=obj.pk), field), country)

    def assertErrorContains(self, response, text):
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('sections', response.context)
        self.assertIn(text, ' '.join(response.context['form'].non_field_errors()))
        self.assertNotMoved()

class Test_MoveStateCountry_permissions(Base_Test_MoveStateCountry):
    def setUp(self):
        super().setUp()
        # Hash from a superuser's preview, so the submissions below are only denied because of the user
        self.changesHash = self.preview().context['changesHash']
        self.client.logout()

    def test_login_required(self):
        loginURL = f"{reverse('login')}?next={self.url()}"
        self.assertRedirects(self.client.get(self.url()), loginURL)
        self.assertRedirects(self.preview(), loginURL)
        self.assertRedirects(self.submit(self.changesHash), loginURL)
        self.assertNotMoved()

    def assertDenied(self, email):
        self.client.login(request=HttpRequest(), username=email, password=self.password)
        for name, response in [
            ('get', self.client.get(self.url())),
            ('preview', self.preview()),
            ('move', self.submit(self.changesHash)),
        ]:
            with self.subTest(request=name):
                self.assertEqual(response.status_code, 403)
        self.assertNotMoved()

    def test_denied_not_staff(self):
        self.assertDenied(self.email_user_notstaff)

    def test_denied_state_coordinator(self):
        self.assertDenied(self.email_user_state1_fullcoordinator)

    def test_denied_country_wide_coordinator(self):
        for country in [self.oldCountry, self.newCountry]:
            Coordinator.objects.create(country=country, user=self.user_state1_fullcoordinator, state=None, permissionLevel='full', position='Text')
        self.assertDenied(self.email_user_state1_fullcoordinator)

    def test_superuser_allowed(self):
        self.client.login(request=HttpRequest(), username=self.email_user_state1_super1, password=self.password)
        self.assertEqual(self.client.get(self.url()).status_code, 200)
        self.assertEqual(self.submit(self.changesHash).status_code, 302)
        self.assertCountry(self.state1, self.newCountry)

class Test_MoveStateCountry_page(Base_Test_MoveStateCountry):
    def test_get(self):
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'regions/adminMoveStateCountry.html')
        self.assertContains(response, 'Moving State 1 from Australia')
        self.assertNotContains(response, 'The following changes will be made')
        self.assertQuerySetEqual(response.context['form'].fields['country'].queryset, [self.newCountry])

    def test_state_does_not_exist(self):
        response = self.client.get(reverse('regions:adminMoveStateCountry', args=[999999]))
        self.assertEqual(response.status_code, 404)

    def test_current_country_invalid(self):
        response = self.preview(self.oldCountry)
        self.assertIn('country', response.context['form'].errors)
        self.assertNotIn('sections', response.context)

    def test_preview_displays_changes_without_saving(self):
        models = [config.model for config in STATE_OBJECTS + SHARED_OBJECTS] + [State, Year, Team, AvailableDivision, BaseEventAttendance]

        def databaseValues():
            return {model: list(model.objects.order_by('pk').values()) for model in models}

        before = databaseValues()
        response = self.preview()

        self.assertContains(response, 'The following changes will be made')
        self.assertContains(response, 'School 1')
        self.assertContains(response, f'To confirm, type: {self.confirmationText()}')
        self.assertEqual(databaseValues(), before)
        self.assertNotMoved()

class Test_MoveStateCountry_confirmation(Base_Test_MoveStateCountry):
    def test_incorrect_confirmation(self):
        changesHash = self.preview().context['changesHash']
        for confirmation in ['', 'Confirm', self.confirmationText().lower(), 'Confirm move of State 2 to Fiji', 'Confirm move of State 1 to Australia']:
            with self.subTest(confirmation=confirmation):
                response = self.submit(changesHash, confirmation=confirmation)
                self.assertIn('confirmation', response.context['form'].errors)
                self.assertContains(response, 'The following changes will be made')
                self.assertNotMoved()

    def test_confirmation_missing(self):
        changesHash = self.preview().context['changesHash']
        response = self.client.post(self.url(), {'country': self.newCountry.pk, 'changesHash': changesHash, 'move': 'Move'})
        self.assertEqual(response.context['form'].errors, {'confirmation': ['Nothing has been moved. Enter "Confirm move of State 1 to Fiji" exactly to confirm.']})
        self.assertNotMoved()

    def test_correct_confirmation(self):
        changesHash = self.preview().context['changesHash']
        response = self.submit(changesHash, confirmation='Confirm move of State 1 to Fiji')
        self.assertRedirects(response, reverse('admin:regions_state_changelist'))
        self.assertCountry(self.state1, self.newCountry)

    def test_not_previewed(self):
        response = self.submit('')
        self.assertContains(response, 'Nothing has been moved')
        self.assertContains(response, 'The following changes will be made')
        self.assertNotMoved()

    def test_changes_different_to_preview(self):
        changesHash = self.preview().context['changesHash']
        School.objects.create(country=self.oldCountry, name='Added after preview', state=self.state1, region=self.region1)

        response = self.submit(changesHash)
        self.assertContains(response, 'Nothing has been moved')
        self.assertContains(response, 'Added after preview')
        self.assertNotMoved()

        self.assertEqual(self.submit(response.context['changesHash']).status_code, 302)
        self.assertCountry(self.state1, self.newCountry)

    def test_country_different_to_preview(self):
        changesHash = self.preview().context['changesHash']
        otherCountry = Country.objects.create(name='Samoa', alphaCode='WSM')

        response = self.submit(changesHash, country=otherCountry.pk, confirmation='Confirm move of State 1 to Samoa')
        self.assertContains(response, 'Nothing has been moved')
        self.assertNotMoved()

class Test_MoveStateCountry_move(Base_Test_MoveStateCountry):
    def test_state_objects(self):
        invoice1 = Invoice.objects.get(event=self.state1_openCompetition)
        invoice2 = Invoice.objects.get(event=self.state2_openCompetition)
        self.move()

        for obj in [self.state1, self.region2_state1, self.division1_state1, self.school1_state1, self.school2_state1, self.coord_state1_fullcoordinator, invoice1]:
            self.assertCountry(obj, self.newCountry)
        self.assertCountry(self.user_state1_school1_mentor1, self.newCountry, 'homeCountry')

        for obj in [self.state2, self.region3_state2, self.division2_state2, self.school3_state2, self.coord_state2_fullcoordinator, invoice2]:
            self.assertCountry(obj, self.oldCountry)
        for user in [self.user_state2_school3_mentor4, self.user_notstaff]:
            self.assertCountry(user, self.oldCountry, 'homeCountry')

    def test_logged(self):
        self.move()
        entry = LogEntry.objects.get()
        self.assertEqual(entry.object_id, str(self.state1.pk))
        self.assertEqual(entry.change_message, 'Moved State 1 from Australia to Fiji')

    def test_shared_objects_duplicated(self):
        category = DivisionCategory.objects.create(country=self.oldCountry, name='Category')
        Division.objects.filter(pk=self.division3.pk).update(category=category, description='Description')

        sections = self.move()

        # Originals still used by state 2
        for obj in [self.year, self.region1, self.division3, category, self.hardwarePlatform, self.softwarePlatform]:
            self.assertCountry(obj, self.oldCountry)
        self.assertEqual(School.objects.get(pk=self.school3_state2.pk).region, self.region1)
        state2Team = Team.objects.get(pk=self.state2_event1_team3.pk)
        self.assertEqual(state2Team.division, self.division3)
        self.assertEqual(state2Team.hardwarePlatform, self.hardwarePlatform)
        self.assertEqual(Division.objects.get(pk=self.division3.pk).category, category)

        # State 1 uses the copies
        self.assertTrue(Year.objects.get(country=self.newCountry, year=2021).displayEventsOnWebsite)
        newDivision = Division.objects.get(country=self.newCountry, name='Division 3')
        self.assertEqual(newDivision.description, 'Description')
        self.assertEqual(newDivision.category, DivisionCategory.objects.get(country=self.newCountry, name='Category'))
        self.assertEqual(School.objects.get(pk=self.school1_state1.pk).region, Region.objects.get(country=self.newCountry, name='Region 1'))
        state1Team = Team.objects.get(pk=self.state1_event1_team1.pk)
        self.assertEqual(state1Team.division, newDivision)
        self.assertEqual(state1Team.hardwarePlatform, HardwarePlatform.objects.get(country=self.newCountry))
        self.assertEqual(state1Team.softwarePlatform, SoftwarePlatform.objects.get(country=self.newCountry))
        self.assertFalse(AvailableDivision.objects.filter(event__state=self.state1, division__country=self.oldCountry).exists())

        self.assertIn({'object': 'Division 3', 'action': 'Duplicate', 'details': 'Copy to Fiji, still used in Australia'}, sections['Divisions'])
        self.assertIn({'object': 'Team 1 (State 1 Open Competition 2021)', 'action': 'Update', 'details': 'Hardware platform → HW 1 in Fiji'}, sections['Teams'])

    def test_shared_objects_moved(self):
        year = Year.objects.create(country=self.oldCountry, year=2020)
        Event.objects.filter(pk=self.state1_openCompetition.pk).update(year=2020)
        region = Region.objects.create(country=self.oldCountry, name='Only state 1')
        User.objects.filter(pk=self.user_state1_school1_mentor1.pk).update(homeRegion=region)
        category = PlatformCategory.objects.create(country=self.oldCountry, name='Category')
        platform = HardwarePlatform.objects.create(country=self.oldCountry, name='Only state 1', category=category)
        Team.objects.filter(pk=self.state1_event1_team1.pk).update(hardwarePlatform=platform)
        fileType = MentorEventFileType.objects.create(country=self.oldCountry, name='Only state 1')
        EventAvailableFileType.objects.create(event=self.state1_openCompetition, fileType=fileType, uploadDeadline=datetime.date.today())

        sections = self.move()

        for obj in [year, region, category, platform, fileType]:
            self.assertCountry(obj, self.newCountry)
            self.assertEqual(type(obj).objects.filter(country=self.newCountry, pk=obj.pk).count(), 1)
        self.assertEqual(Team.objects.get(pk=self.state1_event1_team1.pk).hardwarePlatform, platform)
        self.assertIn({'object': '2020', 'action': 'Move', 'details': 'Australia → Fiji'}, sections['Years'])

    def test_unused_shared_objects_unchanged(self):
        region = Region.objects.create(country=self.oldCountry, name='Unused')
        year = Year.objects.create(country=self.oldCountry, year=2030)
        self.move()
        for obj in [region, year, self.division5]:
            self.assertCountry(obj, self.oldCountry)
        self.assertFalse(Region.objects.filter(country=self.newCountry, name='Unused').exists())

    def test_existing_shared_objects_used(self):
        division = Division.objects.create(country=self.newCountry, name='Division 3')
        Year.objects.create(country=self.newCountry, year=2021)
        sections = self.move()

        self.assertEqual(Team.objects.get(pk=self.state1_event1_team1.pk).division, division)
        self.assertEqual(Team.objects.get(pk=self.state2_event1_team3.pk).division, self.division3)
        self.assertEqual(Year.objects.filter(year=2021).count(), 2)
        self.assertEqual(sections['Years'][0]['action'], 'Use existing')

    def test_moved_objects_valid(self):
        self.move()
        for model, filters in [
            (State, {'pk': self.state1.pk}),
            (Region, {'country': self.newCountry}),
            (Division, {'country': self.newCountry}),
            (School, {'state': self.state1}),
            (User, {'homeState': self.state1}),
            (Coordinator, {'state': self.state1}),
            (Event, {'state': self.state1}),
            (Invoice, {'event__state': self.state1}),
            (AvailableDivision, {'event__state': self.state1}),
            (Team, {'event__state': self.state1}),
            (HardwarePlatform, {}),
            (SoftwarePlatform, {}),
        ]:
            objects = model.objects.filter(**filters)
            self.assertTrue(objects.exists())
            for obj in objects:
                with self.subTest(model=model.__name__, obj=str(obj)):
                    obj.clean()

    def test_financial_and_consent_records_unchanged(self):
        Country.objects.filter(pk=self.newCountry.pk).update(taxPercentage=15, currencyCode='FJD', surchargeAmount=5)
        invoiceFields = ['pk', 'invoiceNumber', 'cache_invoiceAmountInclGST_unrounded', 'cache_amountGST_unrounded']
        eventFields = ['pk', 'taxPercentage', 'currencyCode', 'eventSurchargeAmount']

        def values():
            return [
                list(Invoice.objects.order_by('pk').values(*invoiceFields)),
                list(Event.objects.order_by('pk').values(*eventFields)),
                list(AssociationMember.objects.order_by('pk').values()),
                list(QuestionResponse.objects.order_by('pk').values()),
            ]

        before = values()
        self.move()
        self.assertEqual(values(), before)

    def test_invalid_admin_selections_cleared(self):
        # Superuser can view the state but not within the selected country
        User.objects.filter(pk=self.user_state2_super2.pk).update(currentlySelectedAdminCountry=self.oldCountry, currentlySelectedAdminState=self.state1)
        User.objects.filter(pk=self.user_state1_fullcoordinator.pk).update(currentlySelectedAdminCountry=self.oldCountry)
        User.objects.filter(pk=self.user_state2_fullcoordinator.pk).update(currentlySelectedAdminState=self.state2)

        sections = self.move()

        self.assertCountry(self.user_state2_super2, None, 'currentlySelectedAdminState')
        self.assertCountry(self.user_state2_super2, self.oldCountry, 'currentlySelectedAdminCountry')
        self.assertCountry(self.user_state1_fullcoordinator, None, 'currentlySelectedAdminCountry')
        self.assertCountry(self.user_state2_fullcoordinator, self.state2, 'currentlySelectedAdminState')
        self.assertIn({'object': self.email_user_state2_super2, 'action': 'Update', 'details': 'Currently selected admin state cleared (was State 1)'}, sections['Users'])

class Test_MoveStateCountry_conflicts(Base_Test_MoveStateCountry):
    def test_all_conflicts_displayed(self):
        State.objects.create(country=self.newCountry, name='state 1', abbreviation='XXX')
        School.objects.create(country=self.newCountry, name='SCHOOL 1')
        Region.objects.create(country=self.newCountry, name='Region 2')
        response = self.preview()
        self.assertErrorContains(response, 'School "School 1" already exists in Fiji')
        self.assertErrorContains(response, 'Region "Region 2" already exists in Fiji')
        self.assertEqual(len(response.context['form'].non_field_errors()), 3)

    def test_country_wide_state(self):
        State.objects.filter(pk=self.state1.pk).update(typeCountryWide=True)
        State.objects.create(country=self.newCountry, name='Other', abbreviation='OTH', typeCountryWide=True)
        self.assertErrorContains(self.preview(), 'A country-wide state already exists for this country.')

    def test_shared_object_belongs_to_other_state(self):
        otherState = State.objects.create(country=self.newCountry, name='Other', abbreviation='OTH')
        Division.objects.create(country=self.newCountry, name='Division 3', state=otherState)
        self.assertErrorContains(self.preview(), 'Division "Division 3" is needed in Fiji but already exists there for Other only')

    def test_invoice_numbers(self):
        createCountry2(self)
        self.newCountry = self.country2
        number = Invoice.objects.filter(event__state=self.state1).first().invoiceNumber
        Invoice.objects.filter(pk=self.country2_state1_event1_invoice1.pk).update(invoiceNumber=number)
        Invoice.objects.filter(pk=self.country2_state1_workshopEvent1_invoice1.pk).update(invoiceNumber=9999)

        self.assertErrorContains(self.preview(), f'Invoice numbers already used in New Zealand: {number}')
        self.assertErrorContains(self.submit(''), 'Invoice numbers already used')

        Invoice.objects.filter(pk=self.country2_state1_event1_invoice1.pk).update(invoiceNumber=9998)
        self.move()
        self.assertCountry(self.state1, self.country2)

class Test_MoveStateCountry_configuration(TestCase):
    """Fail when a new relationship is added to the models but not considered in the state move"""
    def test_all_country_foreign_keys_handled(self):
        notMoved = {'userquestions.Question', 'association.AssociationMember'}
        handled = {config.model._meta.label for config in STATE_OBJECTS + SHARED_OBJECTS} | {'regions.State', 'events.Year'}
        withCountry = {
            relation.related_model._meta.label for relation in Country._meta.get_fields(include_hidden=True)
            if relation.is_relation and relation.auto_created and relation.field.name != 'currentlySelectedAdminCountry'
        }
        self.assertEqual(withCountry, handled | notMoved)

    def test_all_shared_object_references_handled(self):
        for sharedObjects in SHARED_OBJECTS:
            with self.subTest(model=sharedObjects.model.__name__):
                relations = {
                    (relation.related_model, relation.field.name) for relation in sharedObjects.model._meta.get_fields(include_hidden=True)
                    if relation.is_relation and relation.auto_created and not relation.many_to_many and not relation.related_model._meta.auto_created
                }
                self.assertEqual(relations, {(reference.model, reference.field) for reference in sharedObjects.references})
