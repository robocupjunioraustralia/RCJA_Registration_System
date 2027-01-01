from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class BillingSettingsMigrationTests(TransactionTestCase):
    migrate_from = [('regions', '0011_alter_country_fields')]
    migrate_to = [('regions', '0012_backfill_billing_settings')]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    def setUp(self):
        super().setUp()
        self.latest_migrations = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.old_apps = self.migrate(self.migrate_from)

    def tearDown(self):
        self.migrate(self.latest_migrations)
        super().tearDown()

    def test_combines_bank_fields_and_reverses(self):
        country_model = self.old_apps.get_model('regions', 'Country')
        country, _ = country_model.objects.get_or_create(alphaCode='AUS', defaults={'name': 'Australia'})
        state_model = self.old_apps.get_model('regions', 'State')
        state = state_model.objects.create(country=country, name='Victoria', abbreviation='VIC', bankAccountName='RCJ', bankAccountNumber='333444')

        apps = self.migrate(self.migrate_to)

        migrated = apps.get_model('regions', 'State').objects.get(pk=state.pk)
        self.assertEqual(migrated.bankDetails, 'Account Name: RCJ\nAccount Number: 333444')
        australia = apps.get_model('regions', 'Country').objects.get(pk=country.pk)
        self.assertEqual((australia.currencyCode, australia.taxName, australia.taxPercentage), ('AUD', 'GST', 10))

        restored = self.migrate(self.migrate_from).get_model('regions', 'State').objects.get(pk=state.pk)
        self.assertEqual((restored.bankAccountName, restored.bankAccountBSB, restored.bankAccountNumber), ('RCJ', '', '333444'))
