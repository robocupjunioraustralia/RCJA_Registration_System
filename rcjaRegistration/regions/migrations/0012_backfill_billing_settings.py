"""Backfill billing settings for Australia and existing events, and combine the old bank fields."""

from django.db import migrations

# (old field, label used in bankDetails)
BANK_FIELDS = [
    ('bankAccountName', 'Account Name'),
    ('bankAccountBSB', 'BSB'),
    ('bankAccountNumber', 'Account Number'),
]

# What existing invoices currently use
TAX_AND_CURRENCY = {
    'taxPercentage': 10,
    'taxName': 'GST',
    'currencyCode': 'AUD',
    'currencySymbol': '$',
}


def backfill(apps, schema_editor):
    database = schema_editor.connection.alias
    # PayPal fees keep their defaults of no fee, matching current behaviour
    apps.get_model('regions', 'Country').objects.using(database).filter(alphaCode='AUS').update(
        paypalCountryCode='AU', **TAX_AND_CURRENCY,
    )
    apps.get_model('events', 'Event').objects.using(database).update(**TAX_AND_CURRENCY)

    for state in apps.get_model('regions', 'State').objects.using(database).all():
        lines = [f'{label}: {getattr(state, field)}' for field, label in BANK_FIELDS if getattr(state, field)]
        if lines:
            state.bankDetails = '\n'.join(lines)
            state.save(update_fields=['bankDetails'])


def restore_bank_fields(apps, schema_editor):
    database = schema_editor.connection.alias
    state_model = apps.get_model('regions', 'State')
    for state in state_model.objects.using(database).exclude(bankDetails=''):
        values = {}
        for line in state.bankDetails.splitlines():
            label, _, value = line.partition(':')
            values[label.strip()] = value.strip()
        for field, label in BANK_FIELDS:
            max_length = state_model._meta.get_field(field).max_length
            setattr(state, field, values.get(label, '')[:max_length])
        state.save(update_fields=[field for field, label in BANK_FIELDS])


class Migration(migrations.Migration):

    dependencies = [
        ('regions', '0011_alter_country_fields'),
        ('events', '0036_event_currencycode_event_currencysymbol_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill, restore_bank_fields),
        migrations.RemoveField(
            model_name='state',
            name='bankAccountBSB',
        ),
        migrations.RemoveField(
            model_name='state',
            name='bankAccountName',
        ),
        migrations.RemoveField(
            model_name='state',
            name='bankAccountNumber',
        ),
    ]
