"""Backfill existing ownership; reversing this migration leaves the data in place."""

from django.db import migrations


def backfill_australia(apps, schema_editor):
    database = schema_editor.connection.alias
    country_model = apps.get_model('regions', 'Country')
    australia, created = country_model.objects.using(database).get_or_create(
        alphaCode='AUS',
        defaults={'name': 'Australia', 'associationMembershipEnabled': True},
    )
    if australia.name != 'Australia':
        raise RuntimeError('Cannot backfill Australia: country code AUS belongs to another country.')

    country_fields = [
        ('regions', 'State', 'country'),
        ('regions', 'Region', 'country'),
        ('events', 'Division', 'country'),
        ('events', 'DivisionCategory', 'country'),
        ('events', 'Year', 'country'),
        ('coordination', 'Coordinator', 'country'),
        ('users', 'User', 'homeCountry'),
        ('userquestions', 'Question', 'country'),
        ('invoices', 'InvoiceGlobalSettings', 'country'),
        ('invoices', 'Invoice', 'country'),
        ('schools', 'School', 'country'),
        ('teams', 'PlatformCategory', 'country'),
        ('teams', 'HardwarePlatform', 'country'),
        ('teams', 'SoftwarePlatform', 'country'),
        ('eventfiles', 'MentorEventFileType', 'country'),
        ('association', 'AssociationMember', 'country'),
    ]
    for app_label, model_name, field_name in country_fields:
        model = apps.get_model(app_label, model_name)
        rows = model.objects.using(database)
        if not created:
            rows = rows.filter(**{f'{field_name}__isnull': True})
        rows.update(**{f'{field_name}_id': australia.pk})


class Migration(migrations.Migration):

    dependencies = [
        ('regions', '0009_add_country'),
        ('events', '0034_add_country_fields'),
        ('coordination', '0009_coordinator_country'),
        ('eventfiles', '0002_mentoreventfiletype_country'),
        ('invoices', '0012_add_country_fields'),
        ('schools', '0010_add_country_field'),
        ('teams', '0013_hardwareplatform_country_platformcategory_country_and_more'),
        ('userquestions', '0006_question_country'),
        ('users', '0010_user_currentlyselectedadmincountry_user_homecountry'),
        ('association', '0005_add_country_field'),
    ]

    operations = [
        migrations.RunPython(backfill_australia, migrations.RunPython.noop),
    ]