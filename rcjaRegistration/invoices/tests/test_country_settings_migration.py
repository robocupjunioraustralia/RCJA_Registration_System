from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class InvoiceSettingsToCountryMigrationTests(TransactionTestCase):
    migrate_from = [
        ('invoices', '0014_remove_invoice_invoice_event_school_and_more'),
        ('regions', '0011_alter_country_fields'),
    ]
    migrate_to = [('invoices', '0015_move_invoiceglobalsettings_to_country')]

    def setUp(self):
        super().setUp()
        executor = MigrationExecutor(connection)
        self.latest_migrations = executor.loader.graph.leaf_nodes()
        executor.migrate(self.migrate_from)
        self.old_apps = executor.loader.project_state(self.migrate_from).apps

    def tearDown(self):
        MigrationExecutor(connection).migrate(self.latest_migrations)
        super().tearDown()

    def test_copies_settings_to_matching_country(self):
        country_model = self.old_apps.get_model('regions', 'Country')
        settings_model = self.old_apps.get_model('invoices', 'InvoiceGlobalSettings')
        values = {}
        for number, code in enumerate(['XXA', 'XXB'], start=1):
            country = country_model.objects.create(name=f'Country {code}', alphaCode=code)
            values[country.pk] = {
                'invoiceFromName': f'Name {code}',
                'invoiceFromDetails': f'Details {code}',
                'invoiceFooterMessage': f'Footer {code}',
                'firstInvoiceNumber': number * 100,
                'surchargeAmount': number * 5.5,
                'surchargeName': f'Surcharge {code}',
                'surchargeInvoiceDescription': f'Invoice description {code}',
                'surchargeEventDescription': f'Event description {code}',
            }
            settings_model.objects.create(country=country, **values[country.pk])
        without_settings = country_model.objects.create(name='Country XXC', alphaCode='XXC', invoiceFromName='Unchanged')

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new_country_model = executor.loader.project_state(self.migrate_to).apps.get_model('regions', 'Country')

        for pk, expected in values.items():
            self.assertEqual(new_country_model.objects.filter(pk=pk).values(*expected).get(), expected)
        self.assertEqual(new_country_model.objects.get(pk=without_settings.pk).invoiceFromName, 'Unchanged')
        self.assertNotIn('invoices_invoiceglobalsettings', connection.introspection.table_names())
