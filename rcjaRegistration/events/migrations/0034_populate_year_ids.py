from django.db import migrations
from django.db.models import OuterRef, Subquery


def remap_references(apps, schema_editor, source_field, target_field):
    year_model = apps.get_model('events', 'Year')
    event_model = apps.get_model('events', 'Event')
    user_model = apps.get_model('users', 'User')
    database = schema_editor.connection.alias

    for model, field_name in ((event_model, 'year'), (user_model, 'currentlySelectedAdminYear')):
        rows = model.objects.using(database).exclude(**{f'{field_name}__isnull': True})
        valid_values = year_model.objects.using(database).values(source_field)
        if rows.exclude(**{f'{field_name}__in': valid_values}).exists():
            raise RuntimeError(f'Cannot remap {model._meta.label}.{field_name}: unknown year reference.')
        matching_year = year_model.objects.using(database).filter(**{source_field: OuterRef(field_name)})
        rows.update(**{field_name: Subquery(matching_year.values(target_field)[:1])})


def populate_year_ids(apps, schema_editor):
    year_model = apps.get_model('events', 'Year')
    years = year_model.objects.using(schema_editor.connection.alias)
    if years.filter(id__isnull=False).exists():
        raise RuntimeError('Cannot populate year IDs: existing ID values would be overwritten.')

    for new_id, year in enumerate(list(years.order_by('year').values_list('year', flat=True)), start=1):
        years.filter(year=year).update(id=new_id)

    remap_references(apps, schema_editor, 'year', 'id')


def restore_year_references(apps, schema_editor):
    remap_references(apps, schema_editor, 'id', 'year')
    apps.get_model('events', 'Year').objects.using(schema_editor.connection.alias).update(id=None)


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0033_year_id'),
        ('users', '0009_alter_user_currentlyselectedadminyear'),
    ]

    operations = [
        migrations.RunPython(populate_year_ids, restore_year_references),
    ]