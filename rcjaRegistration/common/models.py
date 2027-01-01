from django.core.exceptions import ValidationError

# **********EVENT COORDINATOR PERMISSIONS**********
# Common sets of EventCoordinator permissions, used by eventCoordinatorPermissions on models

def eventScopeViewPermissions(level):
    if level in ['full', 'viewall']:
        return ['view']

    return []

def eventScopeEditPermissions(level):
    if level in ['full']:
        return ['add', 'view', 'change', 'delete']

    return eventScopeViewPermissions(level)

# **********CUSTOM CLASSES**********

class SaveDeleteMixin:
    # *****Save*****

    # Hook for custom pre save actions
    def preSave(self):
        return

    # Hook for custom post save actions
    def postSave(self):
        return

    # Save
    def save(self, skipPrePostSave=False, *args, **kwargs):
        # Run custom pre save actions
        if not skipPrePostSave:
            self.preSave()
        # Save object
        super().save(*args, **kwargs)
        # Run custom post save actions
        if not skipPrePostSave:
            self.postSave()

    # *****Delete*****

    # Hook for custom pre delete actions
    def preDelete(self):
        return

    # Hook for custom post delete actions
    def postDelete(self):
        return

    # Delete
    def delete(self, skipPrePostDelete=False, *args, **kwargs):
        # Run custom pre save actions
        if not skipPrePostDelete:
            self.preDelete()
        # Save object
        super().delete(*args, **kwargs)
        # Run custom post save actions
        if not skipPrePostDelete:
            self.postDelete()

# **********FUNCTIONS**********

def checkRequiredFieldsNotNone(self, requiredFields):
    errors = []
    # Check each field is not None
    for field in requiredFields:
        if getattr(self,field, None) is None:
            errors.append('{} must not be blank'.format(self._meta.get_field(field).verbose_name))
    # Raise any errors
    if errors:
        raise ValidationError(errors)


def validateForeignCountryMatches(instance, countryField, foreignFields, reverseRelations=None):
    """Return field and non-field errors for country mismatches in both directions."""
    errors = {}
    country = getattr(instance, countryField, None)

    if country is None:
        return errors

    for foreignField in foreignFields:
        foreignObject = getattr(instance, foreignField, None)
        if foreignObject is not None and foreignObject.country is not None and foreignObject.country != country:
            foreignVerboseName = instance._meta.get_field(foreignField).verbose_name
            errors[foreignField] = f'{foreignVerboseName} must belong to the selected country.'

    if instance.pk:
        for relationName, lookup in (reverseRelations or {}).items():
            relationManager = getattr(instance, relationName, None)
            if relationManager is None:
                continue

            if relationManager.exclude(**{lookup: country}).exclude(**{lookup: None}).exists():
                downstreamModelName = relationManager.model._meta.object_name
                modelName = instance._meta.object_name
                message = f'Cannot change country due to {downstreamModelName} connected to this {modelName}'
                errors.setdefault(countryField, []).append(message)

    return errors
