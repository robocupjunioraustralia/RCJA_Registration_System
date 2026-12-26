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
        unmatched_user = user_model.objects.create(email='unmatched@example.com', currentlySelectedAdminYear=999)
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
        self.assertEqual(new_user.objects.get(pk=user.pk).currentlySelectedAdminYear, 2025)
        self.assertIsNone(new_user.objects.get(pk=unselected_user.pk).currentlySelectedAdminYear)
        self.assertEqual(new_user.objects.get(pk=unmatched_user.pk).currentlySelectedAdminYear, 999)

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        self.assertEqual(old_apps.get_model('events', 'Event').objects.get(pk=first_event.pk).year, 2)
        self.assertEqual(old_apps.get_model('events', 'Event').objects.get(pk=second_event.pk).year, 2025)
        self.assertEqual(old_apps.get_model('users', 'User').objects.get(pk=user.pk).currentlySelectedAdminYear, 2025)
        self.assertFalse(old_apps.get_model('events', 'Year').objects.filter(id__isnull=False).exists())

    def test_invalid_reference_does_not_change_data(self):
        year_model = self.old_apps.get_model('events', 'Year')
        state_model = self.old_apps.get_model('regions', 'State')
        user_model = self.old_apps.get_model('users', 'User')
        event_model = self.old_apps.get_model('events', 'Event')
        year_model.objects.create(year=2025)
        state = state_model.objects.create(name='Victoria', abbreviation='VIC')
        user = user_model.objects.create(email='migration@example.com', currentlySelectedAdminYear=2025)
        event = event_model.objects.create(name='Invalid', eventType='competition', state=state, year=999, directEnquiriesTo_id=user.pk)

        with self.assertRaisesRegex(RuntimeError, 'unknown year reference'):
            MigrationExecutor(connection).migrate(self.migrate_to)

        self.assertIsNone(year_model.objects.get(year=2025).id)
        self.assertEqual(event_model.objects.get(pk=event.pk).year, 999)
        self.assertEqual(user_model.objects.get(pk=user.pk).currentlySelectedAdminYear, 2025)
        event_model.objects.filter(pk=event.pk).update(year=2025)

    def test_existing_foreign_key_selection_remains_a_calendar_year(self):
        original_migrations = [
            ('events', '0031_participation_deeds'),
            ('regions', '0008_participation_deeds'),
            ('users', '0008_user_associationpageshown'),
        ]
        executor = MigrationExecutor(connection)
        executor.migrate(original_migrations)
        original_apps = executor.loader.project_state(original_migrations).apps
        year_model = original_apps.get_model('events', 'Year')
        user_model = original_apps.get_model('users', 'User')
        year_model.objects.create(year=2025)
        user = user_model.objects.create(email='migration@example.com', currentlySelectedAdminYear_id=2025)
        unselected_user = user_model.objects.create(email='unselected@example.com')

        executor = MigrationExecutor(connection)
        executor.migrate(self.latest_migrations)
        new_apps = executor.loader.project_state(self.latest_migrations).apps
        new_user_model = new_apps.get_model('users', 'User')
        self.assertEqual(new_user_model._meta.get_field('currentlySelectedAdminYear').get_internal_type(), 'PositiveIntegerField')
        self.assertEqual(new_user_model.objects.get(pk=user.pk).currentlySelectedAdminYear, 2025)
        self.assertIsNone(new_user_model.objects.get(pk=unselected_user.pk).currentlySelectedAdminYear)

    def test_existing_ids_are_not_overwritten(self):
        year_model = self.old_apps.get_model('events', 'Year')
        year_model.objects.create(year=2025, id=42)

        with self.assertRaisesRegex(RuntimeError, 'existing ID values would be overwritten'):
            MigrationExecutor(connection).migrate(self.migrate_to)

        self.assertEqual(year_model.objects.get(year=2025).id, 42)
        year_model.objects.filter(year=2025).update(id=None)

    def test_primary_key_transition_preserves_data_and_advances_sequence(self):
        year_model = self.old_apps.get_model('events', 'Year')
        state_model = self.old_apps.get_model('regions', 'State')
        user_model = self.old_apps.get_model('users', 'User')
        event_model = self.old_apps.get_model('events', 'Event')
        year_model.objects.create(year=2025)
        year_model.objects.create(year=2026)
        state = state_model.objects.create(name='Victoria', abbreviation='VIC')
        user = user_model.objects.create(email='migration@example.com', currentlySelectedAdminYear=2025)
        event = event_model.objects.create(name='Event', eventType='competition', state=state, year=2025, directEnquiriesTo_id=user.pk)

        targets = [
            ('events', '0035_alter_event_year_alter_year_id_alter_year_year'),
            ('regions', '0008_participation_deeds'),
            ('users', '0009_alter_user_currentlyselectedadminyear'),
        ]
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        new_apps = executor.loader.project_state(targets).apps
        new_year_model = new_apps.get_model('events', 'Year')
        migrated_year = new_year_model.objects.get(year=2025)
        self.assertEqual(new_apps.get_model('events', 'Event').objects.get(pk=event.pk).year_id, migrated_year.pk)
        self.assertEqual(new_apps.get_model('users', 'User').objects.get(pk=user.pk).currentlySelectedAdminYear, 2025)
        self.assertGreater(new_year_model.objects.create(year=2027).pk, max(new_year_model.objects.get(year=2025).pk, new_year_model.objects.get(year=2026).pk))

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        self.assertEqual(old_apps.get_model('events', 'Event').objects.get(pk=event.pk).year, 2025)

        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        reapplied_apps = executor.loader.project_state(targets).apps
        reapplied_year = reapplied_apps.get_model('events', 'Year')
        self.assertGreater(reapplied_year.objects.create(year=2028).pk, reapplied_year.objects.get(year=2027).pk)