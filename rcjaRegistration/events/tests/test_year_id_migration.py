from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class YearIdMigrationTests(TransactionTestCase):
    migrate_from = [
        ('events', '0033_year_id'),
        ('regions', '0008_participation_deeds'),
        ('users', '0009_alter_user_currentlyselectedadminyear'),
    ]
    migrate_to = [
        ('events', '0034_populate_year_ids'),
        ('regions', '0008_participation_deeds'),
    ]

    def setUp(self):
        super().setUp()
        executor = MigrationExecutor(connection)
        self.latest_migrations = executor.loader.graph.leaf_nodes()
        executor.migrate(self.migrate_from)
        self.old_apps = executor.loader.project_state(self.migrate_from).apps

    def tearDown(self):
        MigrationExecutor(connection).migrate(self.latest_migrations)
        super().tearDown()

    def test_populates_ids_and_remaps_references_in_both_directions(self):
        year_model = self.old_apps.get_model('events', 'Year')
        state_model = self.old_apps.get_model('regions', 'State')
        user_model = self.old_apps.get_model('users', 'User')
        event_model = self.old_apps.get_model('events', 'Event')

        year_model.objects.create(year=2)
        year_model.objects.create(year=2025)
        state = state_model.objects.create(name='Victoria', abbreviation='VIC')
        user = user_model.objects.create(email='migration@example.com', currentlySelectedAdminYear=2025)
        unselected_user = user_model.objects.create(email='unselected@example.com')
        first_event = event_model.objects.create(name='First', eventType='competition', state=state, year=2, directEnquiriesTo_id=user.pk)
        second_event = event_model.objects.create(name='Second', eventType='competition', state=state, year=2025, directEnquiriesTo_id=user.pk)

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new_apps = executor.loader.project_state(self.migrate_to).apps
        new_year = new_apps.get_model('events', 'Year')
        new_user = new_apps.get_model('users', 'User')
        new_event = new_apps.get_model('events', 'Event')

        self.assertEqual(new_year.objects.get(year=2).id, 1)
        self.assertEqual(new_year.objects.get(year=2025).id, 2)
        self.assertEqual(new_event.objects.get(pk=first_event.pk).year, 1)
        self.assertEqual(new_event.objects.get(pk=second_event.pk).year, 2)
        self.assertEqual(new_user.objects.get(pk=user.pk).currentlySelectedAdminYear, 2)
        self.assertIsNone(new_user.objects.get(pk=unselected_user.pk).currentlySelectedAdminYear)

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        self.assertEqual(old_apps.get_model('events', 'Event').objects.get(pk=first_event.pk).year, 2)
        self.assertEqual(old_apps.get_model('events', 'Event').objects.get(pk=second_event.pk).year, 2025)
        self.assertEqual(old_apps.get_model('users', 'User').objects.get(pk=user.pk).currentlySelectedAdminYear, 2025)
        self.assertFalse(old_apps.get_model('events', 'Year').objects.filter(id__isnull=False).exists())

    def test_invalid_reference_does_not_change_data(self):
        year_model = self.old_apps.get_model('events', 'Year')
        user_model = self.old_apps.get_model('users', 'User')
        year_model.objects.create(year=2025)
        user = user_model.objects.create(email='migration@example.com', currentlySelectedAdminYear=999)

        with self.assertRaisesRegex(RuntimeError, 'unknown year reference'):
            MigrationExecutor(connection).migrate(self.migrate_to)

        self.assertIsNone(year_model.objects.get(year=2025).id)
        self.assertEqual(user_model.objects.get(pk=user.pk).currentlySelectedAdminYear, 999)
        user_model.objects.filter(pk=user.pk).update(currentlySelectedAdminYear=None)

    def test_existing_ids_are_not_overwritten(self):
        year_model = self.old_apps.get_model('events', 'Year')
        year_model.objects.create(year=2025, id=42)

        with self.assertRaisesRegex(RuntimeError, 'existing ID values would be overwritten'):
            MigrationExecutor(connection).migrate(self.migrate_to)

        self.assertEqual(year_model.objects.get(year=2025).id, 42)
        year_model.objects.filter(year=2025).update(id=None)