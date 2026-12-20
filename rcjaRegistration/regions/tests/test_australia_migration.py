from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class AustraliaMigrationTests(TransactionTestCase):
    migrate_from = [
        ('regions', '0010_rename_typeglobal_state_typecountrywide'),
        ('events', '0037_rename_globalevent_event_countrywide'),
        ('coordination', '0009_coordinator_country'),
        ('eventfiles', '0002_mentoreventfiletype_country'),
        ('invoices', '0012_invoice_country_invoiceglobalsettings_country'),
        ('schools', '0010_school_country'),
        ('teams', '0013_hardwareplatform_country_platformcategory_country_and_more'),
        ('userquestions', '0006_question_country'),
        ('users', '0010_user_currentlyselectedadmincountry_user_homecountry'),
    ]
    migrate_to = [('regions', '0011_backfill_australia')]

    def setUp(self):
        super().setUp()
        executor = MigrationExecutor(connection)
        self.latest_migrations = executor.loader.graph.leaf_nodes()
        executor.migrate(self.migrate_from)
        self.old_apps = executor.loader.project_state(self.migrate_from).apps
        self.old_apps.get_model('regions', 'Country').objects.filter(alphaCode='AUS').delete()

    def tearDown(self):
        MigrationExecutor(connection).migrate(self.latest_migrations)
        super().tearDown()

    def migrate_forward(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        return executor.loader.project_state(self.migrate_to).apps

    def test_creates_australia_on_empty_database(self):
        apps = self.migrate_forward()
        country = apps.get_model('regions', 'Country').objects.get()
        self.assertEqual(country.name, 'Australia')
        self.assertEqual(country.alphaCode, 'AUS')
        self.assertTrue(country.associationMembershipEnabled)

    def test_reapplying_preserves_existing_countries_and_settings(self):
        apps = self.migrate_forward()
        country_model = apps.get_model('regions', 'Country')
        state_model = apps.get_model('regions', 'State')
        australia = country_model.objects.get(alphaCode='AUS')
        country_model.objects.filter(pk=australia.pk).update(associationMembershipEnabled=False)
        new_zealand = country_model.objects.create(name='New Zealand', alphaCode='NZL')
        state = state_model.objects.create(name='Other state', abbreviation='OTH', country=new_zealand)
        unassigned_state = state_model.objects.create(name='Unassigned state', abbreviation='UNA')

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        reapplied_apps = self.migrate_forward()

        self.assertFalse(reapplied_apps.get_model('regions', 'Country').objects.get(pk=australia.pk).associationMembershipEnabled)
        self.assertEqual(reapplied_apps.get_model('regions', 'State').objects.get(pk=state.pk).country_id, new_zealand.pk)
        self.assertEqual(reapplied_apps.get_model('regions', 'State').objects.get(pk=unassigned_state.pk).country_id, australia.pk)

    def test_backfills_all_existing_ownership_fields(self):
        apps = self.old_apps
        state = apps.get_model('regions', 'State').objects.create(name='Victoria', abbreviation='VIC')
        region = apps.get_model('regions', 'Region').objects.create(name='Melbourne', state=state)
        year = apps.get_model('events', 'Year').objects.create(year=2025)
        category = apps.get_model('events', 'DivisionCategory').objects.create(name='Division category')
        division = apps.get_model('events', 'Division').objects.create(name='Division', category=category, state=state)
        user = apps.get_model('users', 'User').objects.create(email='migration@example.com', currentlySelectedAdminYear=2025)
        school = apps.get_model('schools', 'School').objects.create(name='School', state=state, region=region)
        coordinator = apps.get_model('coordination', 'Coordinator').objects.create(user=user, state=state, permissionLevel='full', position='Coordinator')
        question = apps.get_model('userquestions', 'Question').objects.create(shortTitle='Question', questionText='Question?')
        settings = apps.get_model('invoices', 'InvoiceGlobalSettings').objects.create(invoiceFromName='Organisation', invoiceFromDetails='Details', firstInvoiceNumber=123)
        event = apps.get_model('events', 'Event').objects.create(year=year, state=state, name='Event', eventType='competition', directEnquiriesTo=user)
        invoice = apps.get_model('invoices', 'Invoice').objects.create(event=event, invoiceToUser=user, school=school, invoiceNumber=456)
        platform_category = apps.get_model('teams', 'PlatformCategory').objects.create(name='Platform category')
        hardware = apps.get_model('teams', 'HardwarePlatform').objects.create(name='Hardware', category=platform_category)
        software = apps.get_model('teams', 'SoftwarePlatform').objects.create(name='Software', category=platform_category)
        file_type = apps.get_model('eventfiles', 'MentorEventFileType').objects.create(name='File type')

        self.migrate_forward()
        executor = MigrationExecutor(connection)
        executor.migrate(self.latest_migrations)
        new_apps = executor.loader.project_state(self.latest_migrations).apps
        australia = new_apps.get_model('regions', 'Country').objects.get(alphaCode='AUS')
        instances = [
            ('regions', 'State', state.pk, 'country_id'),
            ('regions', 'Region', region.pk, 'country_id'),
            ('events', 'Year', year.pk, 'country_id'),
            ('events', 'DivisionCategory', category.pk, 'country_id'),
            ('events', 'Division', division.pk, 'country_id'),
            ('coordination', 'Coordinator', coordinator.pk, 'country_id'),
            ('users', 'User', user.pk, 'homeCountry_id'),
            ('userquestions', 'Question', question.pk, 'country_id'),
            ('invoices', 'InvoiceGlobalSettings', settings.pk, 'country_id'),
            ('invoices', 'Invoice', invoice.pk, 'country_id'),
            ('schools', 'School', school.pk, 'country_id'),
            ('teams', 'PlatformCategory', platform_category.pk, 'country_id'),
            ('teams', 'HardwarePlatform', hardware.pk, 'country_id'),
            ('teams', 'SoftwarePlatform', software.pk, 'country_id'),
            ('eventfiles', 'MentorEventFileType', file_type.pk, 'country_id'),
        ]
        for app_label, model_name, primary_key, country_field in instances:
            with self.subTest(model=model_name):
                obj = new_apps.get_model(app_label, model_name).objects.get(pk=primary_key)
                self.assertEqual(getattr(obj, country_field), australia.pk)

        migrated_user = new_apps.get_model('users', 'User').objects.get(pk=user.pk)
        migrated_invoice = new_apps.get_model('invoices', 'Invoice').objects.get(pk=invoice.pk)
        self.assertIsNone(migrated_user.currentlySelectedAdminCountry_id)
        self.assertEqual(migrated_user.currentlySelectedAdminYear, 2025)
        self.assertEqual(migrated_invoice.invoiceNumber, 456)
        self.assertEqual(migrated_invoice.event.year_id, year.pk)
        self.assertEqual(new_apps.get_model('invoices', 'InvoiceGlobalSettings').objects.get(pk=settings.pk).firstInvoiceNumber, 123)