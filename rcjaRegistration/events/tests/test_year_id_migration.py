from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class YearIdMigrationTests(TransactionTestCase):
    migrate_from = [
        ('events', '0031_participation_deeds'),
        ('regions', '0008_participation_deeds'),
        ('users', '0008_user_associationpageshown'),
    ]
    intermediate = [
        ('events', '0034_populate_year_ids'),
        ('regions', '0008_participation_deeds'),
        ('users', '0009_alter_user_currentlyselectedadminyear'),
    ]
    migrate_to = [
        ('events', '0035_alter_event_year_alter_year_id_alter_year_year'),
        ('regions', '0008_participation_deeds'),
        ('users', '0009_alter_user_currentlyselectedadminyear'),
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

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def test_calendar_years_survive_primary_key_transition_and_reverse(self):
        year_model = self.old_apps.get_model('events', 'Year')
        year_model.objects.create(year=2)
        year_model.objects.create(year=2025)
        state = self.old_apps.get_model('regions', 'State').objects.create(name='Victoria', abbreviation='VIC')
        user = self.old_apps.get_model('users', 'User').objects.create(
            email='migration@example.com', currentlySelectedAdminYear_id=2025,
        )
        event_model = self.old_apps.get_model('events', 'Event')
        first = event_model.objects.create(name='First', eventType='competition', state=state, year_id=2, directEnquiriesTo_id=user.pk)
        second = event_model.objects.create(name='Second', eventType='competition', state=state, year_id=2025, directEnquiriesTo_id=user.pk)

        apps = self.migrate(self.migrate_to)
        new_year = apps.get_model('events', 'Year')
        new_event = apps.get_model('events', 'Event')
        self.assertEqual(new_year.objects.get(year=2).pk, 1)
        self.assertEqual(new_year.objects.get(year=2025).pk, 2)
        self.assertEqual(new_event.objects.get(pk=first.pk).year, 2)
        self.assertEqual(new_event.objects.get(pk=second.pk).year, 2025)
        self.assertEqual(apps.get_model('users', 'User').objects.get(pk=user.pk).currentlySelectedAdminYear, 2025)
        self.assertGreater(new_year.objects.create(year=2027).pk, 2)

        apps = self.migrate(self.migrate_from)
        self.assertEqual(apps.get_model('events', 'Event').objects.get(pk=first.pk).year_id, 2)
        self.assertEqual(apps.get_model('events', 'Event').objects.get(pk=second.pk).year_id, 2025)
        self.assertEqual(apps.get_model('users', 'User').objects.get(pk=user.pk).currentlySelectedAdminYear_id, 2025)

        apps = self.migrate(self.migrate_to)
        self.assertEqual(apps.get_model('events', 'Event').objects.get(pk=second.pk).year, 2025)
        self.assertGreater(apps.get_model('events', 'Year').objects.create(year=2028).pk, 3)

    def test_already_applied_empty_population_migration_and_existing_ids(self):
        self.old_apps.get_model('events', 'Year').objects.create(year=2025)
        self.old_apps.get_model('events', 'Year').objects.create(year=2026)
        apps = self.migrate(self.intermediate)
        year_model = apps.get_model('events', 'Year')
        year_model.objects.filter(year=2025).update(id=42)
        self.assertIsNone(year_model.objects.get(year=2026).id)

        apps = self.migrate(self.migrate_to)
        year_model = apps.get_model('events', 'Year')
        self.assertEqual(year_model.objects.get(year=2025).pk, 42)
        self.assertEqual(year_model.objects.get(year=2026).pk, 43)
        self.assertGreater(year_model.objects.create(year=2027).pk, 43)
