"""Move invoice settings to Country; reversing this migration leaves the values on Country and does not recreate the settings rows."""

from django.db import migrations

FIELDS = [
    'invoiceFromName',
    'invoiceFromDetails',
    'invoiceFooterMessage',
    'firstInvoiceNumber',
    'surchargeAmount',
    'surchargeName',
    'surchargeInvoiceDescription',
    'surchargeEventDescription',
]


def copy_settings_to_country(apps, schema_editor):
    database = schema_editor.connection.alias
    settings_model = apps.get_model('invoices', 'InvoiceGlobalSettings')
    country_model = apps.get_model('regions', 'Country')

    for row in settings_model.objects.using(database).values('country_id', *FIELDS):
        country_id = row.pop('country_id')
        country_model.objects.using(database).filter(pk=country_id).update(**row)


class Migration(migrations.Migration):

    dependencies = [
        ('invoices', '0014_remove_invoice_invoice_event_school_and_more'),
        ('regions', '0011_alter_country_fields'),
    ]

    operations = [
        migrations.RunPython(copy_settings_to_country, migrations.RunPython.noop),
        migrations.DeleteModel(
            name='InvoiceGlobalSettings',
        ),
    ]
