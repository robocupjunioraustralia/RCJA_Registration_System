from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone

import datetime
import re

from association.models import AssociationMember
from coordination.models import Coordinator, EventCoordinator
from events.models import Event
from regions.models import Country
from teams.models import Team
from users.models import User

from .populateDatabase import createStates, createUsers, createSchools, createCountry2, createEvents

""" Status codes
Get
200 Success
302 Access denied - redirect to login page or home page
403 Access denied - don't have any permissions for object

POST
302 Success - redirect to list page or back to edit page if continue editing
200 Validation failure - page redisplayed, will contain error message
403 Access denied

GET: Add and delete pages
200 Success
302 Access denied - redirect to login page or home page
403 Access denied - have permission to view object but not add or delete
"""

GET_SUCCESS = 200
GET_DENIED = 302
GET_DENIED_ALL = 403
ADDDELETE_PAGE_DENIED_VIEWONLY = 403

POST_SUCCESS = 302
POST_VALIDATION_FAILURE = 200
POST_DENIED = 403

class Base:
    """Base for admin permissions tests for all user test cases"""

    @classmethod
    def additionalSetup(cls):
        """Hook for doing additional database setup"""
        pass

    @classmethod
    def updatePayload(cls):
        """Hook for updating valid payload with foreign foreign key ids"""
        pass

    # Runs once (per class) and uses transactions to refresh database between tests
    @classmethod
    def setUpTestData(cls):
        createStates(cls)
        createUsers(cls)
        createSchools(cls)
        createCountry2(cls)
        cls.additionalSetup()

        # IDs of objects for admin being tested
        # Should be from state 1, as coordinators from state 1 should have access to this object
        # For superuser and notstaff tests, an id is still required for the string reverse
        cls.state1ObjID = getattr(cls, cls.state1Obj).id

        # Should be from state 2, as coordinators from state 2 should not have access to this object
        # Ignored for superuser and notstaff tests
        cls.state2ObjID = getattr(cls, cls.state2Obj).id

        # Set the country-wide object id if it is specified or None if not applicable - applicable tests only run if not none
        cls.countryWideObjID = getattr(cls, cls.countryWideObj).id if hasattr(cls, 'countryWideObj') else None

        # Objects from country 2, which coordinators from country 1 should not have access to
        cls.country2ObjID = getattr(cls, cls.country2Obj).id if hasattr(cls, 'country2Obj') else None
        cls.country2CountryWideObjID = getattr(cls, cls.country2CountryWideObj).id if hasattr(cls, 'country2CountryWideObj') else None

        cls.updatePayload()

    objectsToRefresh = []

    # Runs per test
    def setUp(self):
        for item in self.objectsToRefresh:
            getattr(self, item).refresh_from_db()

    # Change list

    def testListLoads(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertEqual(response.status_code, self.listLoadsCode)

    # Add

    def testAddLoads(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))
        self.assertEqual(response.status_code, self.addLoadsCode)

    # Change

    def testChangeLoads(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.assertEqual(response.status_code, self.changeLoadsCode)

    def testCountryWideChangeLoads(self):
        if self.countryWideObjID is not None:
            response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.countryWideObjID,)))
            self.assertEqual(response.status_code, self.countryWideChangeLoadsCode)

    # Delete

    def testDeleteLoads(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_delete', args=(self.state1ObjID,)))
        self.assertEqual(response.status_code, self.deleteLoadsCode)

class Base_Test_NotStaff(Base):
    """Test admin access with a user that has no admin/ staff permissions"""
    listLoadsCode = GET_DENIED
    changeLoadsCode = GET_DENIED
    countryWideChangeLoadsCode = GET_DENIED

    addLoadsCode = GET_DENIED
    deleteLoadsCode = GET_DENIED

    def setUp(self):
        super().setUp()
        self.client.login(request=HttpRequest(), username=self.email_user_notstaff, password=self.password)

    def testRedirectToLogin(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertIn('/admin/login/', response.url)

class DoesLoadBase(Base):
    """Provides additional tests for users that have admin permisisons"""
    def testListCorrectNumber(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertContains(response, f'{self.expectedListItems} {self.modelName}')

    def testListCorrectContent(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        for expectedString in self.expectedStrings:
            self.assertContains(response, expectedString)

        for expectedMissingString in self.expectedMissingStrings:
            self.assertNotContains(response, expectedMissingString)

    # Multiple countries
    # expectedCountry2ListItems and expectedCountry2Strings are the country 2 objects listed when the user is also an admin of country 2
    # For super users these are already included in expectedListItems and expectedStrings
    country2IncludedInExpected = False

    def makeCountry2Admin(self):
        """Give the logged in user the same coordinator access to country 2 as they have to country 1"""
        for coordinator in list(self.loggedInUser.coordinator_set.all()):
            Coordinator.objects.create(
                country=self.country2,
                user=self.loggedInUser,
                state=self.country2_state1 if coordinator.state else None,
                permissionLevel=coordinator.permissionLevel,
                position=coordinator.position,
            )

    def testListMultipleCountriesNoneSelected(self):
        self.makeCountry2Admin()

        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))

        expectedListItems = self.expectedListItems if self.country2IncludedInExpected else self.expectedListItems + self.expectedCountry2ListItems
        self.assertContains(response, f'{expectedListItems} {self.modelName}')

        for expectedString in self.expectedStrings + self.expectedCountry2Strings:
            self.assertContains(response, expectedString)

    def testListMultipleCountriesSelectedCountry(self):
        self.makeCountry2Admin()
        self.loggedInUser.currentlySelectedAdminCountry = self.state1.country
        self.loggedInUser.save(update_fields=['currentlySelectedAdminCountry'])

        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))

        expectedListItems = self.expectedListItems - self.expectedCountry2ListItems if self.country2IncludedInExpected else self.expectedListItems
        self.assertContains(response, f'{expectedListItems} {self.modelName}')

        for expectedString in self.expectedStrings:
            if expectedString not in self.expectedCountry2Strings:
                self.assertContains(response, expectedString)

        for expectedMissingString in self.expectedMissingStrings + self.expectedCountry2Strings:
            self.assertNotContains(response, expectedMissingString)

    def assertObjectNotFoundRedirect(self, response):
        # Objects excluded from the admin queryset redirect to the admin index rather than loading
        self.assertEqual(response.status_code, GET_DENIED)
        self.assertEqual(response.url, reverse('admin:index'))

    def testChangeLoadsMultipleCountriesSelectedCountry(self):
        self.makeCountry2Admin()
        self.loggedInUser.currentlySelectedAdminCountry = self.state1.country
        self.loggedInUser.save(update_fields=['currentlySelectedAdminCountry'])

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.assertEqual(response.status_code, self.changeLoadsCode)

        # Admin of country 2 but excluded because country 1 is selected
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.country2ObjID,)))
        self.assertObjectNotFoundRedirect(response)

    # Country field
    # Super users can access every country, so have multiple countries available by default
    multipleCountriesByDefault = False

    def selectCountry1(self):
        self.loggedInUser.currentlySelectedAdminCountry = self.state1.country
        self.loggedInUser.save(update_fields=['currentlySelectedAdminCountry'])

    def getListDisplay(self):
        """Returns the list_display used by the change list, and the admin's country field if the admin declares it in list_display"""
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        changeList = response.context['cl']
        countryField = getattr(changeList.model_admin, 'countryFilterLookup', None)
        return changeList.list_display, countryField if countryField in changeList.model_admin.list_display else None

    def checkCountryInListDisplay(self, expected):
        listDisplay, countryField = self.getListDisplay()
        if countryField is None:
            return
        self.assertEqual(countryField in listDisplay, expected)

    def testListDisplayCountryDefault(self):
        self.checkCountryInListDisplay(self.multipleCountriesByDefault)

    def testListDisplayCountryMultipleCountriesNoneSelected(self):
        self.makeCountry2Admin()
        self.checkCountryInListDisplay(True)

    def testListDisplayCountryMultipleCountriesSelectedCountry(self):
        self.makeCountry2Admin()
        self.selectCountry1()
        self.checkCountryInListDisplay(False)

    def getCountryFormField(self, url):
        """Returns the country form field and its bound value, or None if the page doesn't have an editable country field"""
        response = self.client.get(url)
        if response.status_code != GET_SUCCESS:
            return None
        form = response.context['adminform'].form
        countryField = getattr(response.context['adminform'].model_admin, 'countryFilterLookup', None)
        if countryField not in form.fields:
            return None
        return form[countryField]

    def checkCountryFieldReadonly(self, url, existingObjID=None):
        boundField = self.getCountryFormField(url)
        if boundField is None:
            return
        self.assertTrue(boundField.field.disabled)
        self.assertEqual(list(boundField.field.queryset), [self.state1.country])

        if existingObjID is None:
            # New objects default to the only available country
            self.assertEqual(boundField.field.initial, self.state1.country.id)
            self.assertEqual(boundField.value(), self.state1.country.id)
        else:
            # Existing objects keep their own country rather than the default
            self.assertIsNone(boundField.field.initial)
            obj = boundField.form.instance._meta.model.objects.get(pk=existingObjID)
            self.assertEqual(boundField.value(), getattr(obj, f'{boundField.name}_id'))

    def checkCountryFieldEditable(self, url):
        boundField = self.getCountryFormField(url)
        if boundField is None:
            return
        self.assertFalse(boundField.field.disabled)
        self.assertIn(self.country2, boundField.field.queryset)

    def checkCountryFieldDefault(self, url, existingObjID=None):
        if self.multipleCountriesByDefault:
            self.checkCountryFieldEditable(url)
        else:
            self.checkCountryFieldReadonly(url, existingObjID)

    def testAddCountryFieldDefault(self):
        self.checkCountryFieldDefault(reverse(f'admin:{self.modelURLName}_add'))

    def testChangeCountryFieldDefault(self):
        self.checkCountryFieldDefault(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), self.state1ObjID)

    def testAddCountryFieldMultipleCountriesNoneSelected(self):
        self.makeCountry2Admin()
        self.checkCountryFieldEditable(reverse(f'admin:{self.modelURLName}_add'))

    def testAddCountryFieldMultipleCountriesSelectedCountry(self):
        self.makeCountry2Admin()
        self.selectCountry1()
        self.checkCountryFieldReadonly(reverse(f'admin:{self.modelURLName}_add'))

    def testChangeCountryFieldMultipleCountriesSelectedCountry(self):
        self.makeCountry2Admin()
        self.selectCountry1()
        self.checkCountryFieldReadonly(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), self.state1ObjID)

    def checkPostAddCountryReadonlyIgnoresPostedCountry(self):
        if self.addPostCode != POST_SUCCESS:
            return

        url = reverse(f'admin:{self.modelURLName}_add')
        boundField = self.getCountryFormField(url)
        if boundField is None:
            return

        # Posted country is ignored because the field is read only, the only available country is used instead
        payload = self.validPayload.copy()
        payload[boundField.name] = self.country2.id
        response = self.client.post(url, data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

        model = response.wsgi_request.resolver_match.func.model_admin.model
        self.assertEqual(getattr(model.objects.latest('pk'), boundField.name), self.state1.country)

    def testPostAddCountryReadonlyIgnoresPostedCountryDefault(self):
        # Only applicable where the user has access to a single country by default
        if not self.multipleCountriesByDefault:
            self.checkPostAddCountryReadonlyIgnoresPostedCountry()

    def testPostAddCountryReadonlyIgnoresPostedCountrySelectedCountry(self):
        self.makeCountry2Admin()
        self.selectCountry1()
        self.checkPostAddCountryReadonlyIgnoresPostedCountry()

    # Inlines
    expectedAddInlines = []
    expectedMissingAddInlines = []
    expectedChangeInlines = []
    expectedMissingChangeInlines = []

    def testCorrectAddInlines(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))

        for expectedInline in self.expectedAddInlines:
            self.assertContains(response, f'class="inline-heading">\n  \n    {expectedInline}\n  \n  </h2>')

    def testCorrectMissingAddInlines(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))

        for expectedMissingInline in self.expectedMissingAddInlines:
            self.assertNotContains(response, expectedMissingInline)

    def testCorrectChangeInlines(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        for expectedInline in self.expectedChangeInlines:
            self.assertContains(response, f'class="inline-heading">\n  \n    {expectedInline}\n  \n  </h2>')

    def testCorrectMissingChangeInlines(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        for expectedMissingInline in self.expectedMissingChangeInlines:
            self.assertNotContains(response, expectedMissingInline)

    # Readonly fields
    expectedAddEditableFields = []
    expectedAddReadonlyFields = []
    expectedChangeEditableFields = []
    expectedChangeReadonlyFields = []
    expectedChangeMissingFields = []

    def checkReadonly(self, response, fields):
        for expectedField in fields:
            self.assertNotContains(response, f'id="id_{expectedField[0]}"')
            self.assertNotContains(response, f'name="{expectedField[0]}"')
            # Booleans have a class on the label
            self.assertRegex(response.content.decode(), f'<label( class="inline")?>{re.escape(expectedField[1])}:</label>')

    def checkEditable(self, response, fields):
        for expectedField in fields:
            self.assertContains(response, f'id="id_{expectedField[0]}"')
            self.assertContains(response, f'name="{expectedField[0]}"')
    
    def checkMissingFields(self, response, fields):
        for expectedField in fields:
            self.assertNotContains(response, f'id="id_{expectedField[0]}"')
            self.assertNotContains(response, f'name="{expectedField[0]}"')
            self.assertNotContains(response, f'<label>{expectedField[1]}:</label>')
            self.assertNotContains(response, f'id="id_{expectedField[0]}"')
            self.assertNotContains(response, f'name="{expectedField[0]}"')

    def testCorrectAddEditableFields(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))
        self.checkEditable(response, self.expectedAddEditableFields)

    def testCorrectAddReadonlyFields(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_add'))
        self.checkReadonly(response, self.expectedAddReadonlyFields)

    def testCorrectChangeEditableFields(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.checkEditable(response, self.expectedChangeEditableFields)

    def testCorrectChangeReadonlyFields(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.checkReadonly(response, self.expectedChangeReadonlyFields)

    def testCorrectChangeMissingFields(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.checkMissingFields(response, self.expectedChangeMissingFields)

    # Post tests
    def testPostAdd(self):
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=self.validPayload)
        self.assertEqual(response.status_code, self.addPostCode)

    def testPostChange(self):
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=self.validPayload)
        self.assertEqual(response.status_code, self.changePostCode)

class Base_Test_SuperUser(DoesLoadBase):
    """Test admin access with a superuser"""
    listLoadsCode = GET_SUCCESS
    changeLoadsCode = GET_SUCCESS
    countryWideChangeLoadsCode = GET_SUCCESS

    addLoadsCode = GET_SUCCESS
    deleteLoadsCode = GET_SUCCESS

    addPostCode = POST_SUCCESS
    changePostCode = POST_SUCCESS

    country2IncludedInExpected = True
    multipleCountriesByDefault = True

    def setUp(self):
        super().setUp()
        self.client.login(request=HttpRequest(), username=self.email_user_state1_super1, password=self.password)
        self.loggedInUser = self.user_state1_super1

class CoordinatorBase(DoesLoadBase):
    """Provides additional tests for coordinators"""
    wrongStateCode = GET_DENIED

    def testChangeDeniedOtherState(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state2ObjID,)))
        self.assertEqual(response.status_code, self.wrongStateCode)

    def testCountryWideChangeEditable(self):
        if self.countryWideObjID is not None and self.countryWideChangeLoadsCode == GET_SUCCESS:
            response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.countryWideObjID,)))
            self.assertNotContains(response, 'Save')
            self.assertNotContains(response, 'Save and continue editing')
            self.assertContains(response, 'Close')

    # Users and schools from outside the coordinator's state or country
    # Set visitorField on the user and school admins, to the registration field holding the object under test
    visitorField = None
    otherStateVisitor = {'mentorUser': 'user_state2_school3_mentor4', 'school': 'school3_state2'}
    otherCountryVisitor = {'mentorUser': 'user_country2_state1_school1_mentor1', 'school': 'country2_school1_state1'}
    visitors = [otherStateVisitor, otherCountryVisitor]

    def visitorObjects(self):
        """Yields each visitor and the object under test for it"""
        if self.visitorField is None:
            return

        for visitor in self.visitors:
            obj = getattr(self, visitor[self.visitorField])
            with self.subTest(visitor=str(obj)):
                yield visitor, obj

    def enterVisitor(self, visitor):
        """Connect the visitor to the coordinator by entering them in the event they coordinate"""
        mentorUser = getattr(self, visitor['mentorUser'])
        # Access to connected objects only lasts for recent events
        Event.objects.filter(pk=self.state1_openCompetition.pk).update(year=datetime.date.today().year)
        Team.objects.create(
            event=self.state1_openCompetition,
            division=self.division3,
            mentorUser=mentorUser,
            school=getattr(self, visitor['school']),
            name=f'Visitor {mentorUser.pk}',
        )

    def listedObjects(self):
        return self.client.get(reverse(f'admin:{self.modelURLName}_changelist')).context['cl'].result_list

    def testUnconnectedVisitorNotListed(self):
        for visitor, obj in self.visitorObjects():
            self.assertNotIn(obj, self.listedObjects())

    def testConnectedVisitorListed(self):
        for visitor, obj in self.visitorObjects():
            self.enterVisitor(visitor)
            self.assertIn(obj, self.listedObjects())

    def testUnconnectedVisitorNotViewable(self):
        for visitor, obj in self.visitorObjects():
            response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(obj.pk,)))
            self.assertObjectNotFoundRedirect(response)

    def testConnectedVisitorReadOnly(self):
        for visitor, obj in self.visitorObjects():
            self.enterVisitor(visitor)
            url = reverse(f'admin:{self.modelURLName}_change', args=(obj.pk,))

            response = self.client.get(url)
            self.assertNotContains(response, 'Save')
            self.assertContains(response, 'Close')
            self.assertEqual(self.client.post(url, data={}).status_code, POST_DENIED)

class Base_Test_FullCoordinator(CoordinatorBase):
    """Test admin access with a coordinator with full permisisons to state 1"""
    listLoadsCode = GET_SUCCESS
    changeLoadsCode = GET_SUCCESS
    countryWideChangeLoadsCode = GET_DENIED # Default to denied so access must be explicitly specified on tests for country-wide objects

    addLoadsCode = GET_SUCCESS
    deleteLoadsCode = GET_SUCCESS

    addPostCode = POST_SUCCESS
    changePostCode = POST_SUCCESS

    def setUp(self):
        super().setUp()
        self.client.login(request=HttpRequest(), username=self.email_user_state1_fullcoordinator, password=self.password)
        self.loggedInUser = self.user_state1_fullcoordinator

    def testChangeEditable(self):
        if self.changePostCode == POST_SUCCESS:
            response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
            self.assertContains(response, 'Save and continue editing')

class Base_Test_CountryWideFullCoordinator(CoordinatorBase):
    """Test admin access with a country-wide coordinator (no state) with full permissions to country 1"""
    listLoadsCode = GET_SUCCESS
    changeLoadsCode = GET_SUCCESS
    countryWideChangeLoadsCode = GET_SUCCESS
    wrongStateCode = GET_SUCCESS

    addLoadsCode = GET_SUCCESS
    deleteLoadsCode = GET_SUCCESS

    addPostCode = POST_SUCCESS
    changePostCode = POST_SUCCESS

    # Other states are already accessible, so only visitors from other countries are outside the coordinator's access
    visitors = [CoordinatorBase.otherCountryVisitor]

    # Map of payload field name to the name of a country 2 object attribute, used to test add is rejected for foreign keys to country 2 objects
    country2AddPayload = {}

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.coord_state1_fullcoordinator.state = None
        cls.coord_state1_fullcoordinator.save()

    def setUp(self):
        super().setUp()
        self.client.login(request=HttpRequest(), username=self.email_user_state1_fullcoordinator, password=self.password)
        self.loggedInUser = self.user_state1_fullcoordinator

    def testChangeEditable(self):
        if self.changePostCode == POST_SUCCESS:
            response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
            self.assertContains(response, 'Save and continue editing')

    def testCountryWideChangeEditable(self):
        if self.countryWideObjID is not None and self.changePostCode == POST_SUCCESS:
            response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.countryWideObjID,)))
            self.assertContains(response, 'Save and continue editing')

    # Other country

    def testChangeDeniedOtherCountry(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.country2ObjID,)))
        self.assertObjectNotFoundRedirect(response)

    def testCountryWideChangeDeniedOtherCountry(self):
        if self.country2CountryWideObjID is not None:
            response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.country2CountryWideObjID,)))
            self.assertObjectNotFoundRedirect(response)

    def testDeleteDeniedOtherCountry(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_delete', args=(self.country2ObjID,)))
        # Django checks delete permission before checking the object exists
        # If the coordinator can delete this model, the other country object is excluded from the queryset and redirects to the admin index
        # Otherwise the delete permission check fails first, so expect the same response as deleting an object in their own country
        if self.deleteLoadsCode == GET_SUCCESS:
            self.assertObjectNotFoundRedirect(response)
        else:
            self.assertEqual(response.status_code, self.deleteLoadsCode)

    def testPostChangeDeniedOtherCountry(self):
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.country2ObjID,)), data=self.validPayload)
        # Django checks change permission before checking the object exists
        # If the coordinator can change this model, the other country object is excluded from the queryset and redirects to the admin index
        # Otherwise the change permission check fails first, so expect the same response as changing an object in their own country
        if self.changePostCode == POST_SUCCESS:
            self.assertObjectNotFoundRedirect(response)
        else:
            self.assertEqual(response.status_code, self.changePostCode)

    def testPostAddOtherCountryForeignKey(self):
        if self.addPostCode != POST_SUCCESS or not self.country2AddPayload:
            return

        # Give the user the same access to a third country, so foreign keys to country 2 must be filtered out of multiple available countries
        country3 = Country.objects.create(name='Country Three', alphaCode='CTH')
        Coordinator.objects.create(country=country3, user=self.loggedInUser, state=None, permissionLevel=self.coord_state1_fullcoordinator.permissionLevel, position='Text')

        payload = self.validPayload.copy()
        for field, objName in self.country2AddPayload.items():
            payload[field] = getattr(self, objName).id

        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        form = response.context['adminform'].form
        for field in self.country2AddPayload:
            self.assertIn('Select a valid choice. That choice is not one of the available choices.', form.errors.get(field, []))

        # Country field must be editable with only the user's countries available, otherwise country 2 would be ignored rather than rejected
        countryField = getattr(response.context['adminform'].model_admin, 'countryFilterLookup', None)
        if countryField in self.country2AddPayload:
            self.assertFalse(form.fields[countryField].disabled)
            self.assertEqual(set(form.fields[countryField].queryset), {self.state1.country, country3})

class Base_Test_ViewCoordinator(CoordinatorBase):
    """Test admin access with a coordinator with view permisisons to state 1"""
    listLoadsCode = GET_SUCCESS
    changeLoadsCode = GET_SUCCESS
    countryWideChangeLoadsCode = GET_DENIED # Default to denied so access must be explicitly specified on tests for country-wide objects

    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY

    addPostCode = POST_DENIED
    changePostCode = POST_DENIED

    def setUp(self):
        super().setUp()
        self.client.login(request=HttpRequest(), username=self.email_user_state1_viewcoordinator, password=self.password)
        self.loggedInUser = self.user_state1_viewcoordinator

    def testChangeReadOnly(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.assertNotContains(response, 'Save')
        self.assertNotContains(response, 'Save and continue editing')
        self.assertContains(response, 'Close')

class EventCoordinatorBase(CoordinatorBase):
    """Provides setup for users whose only admin access is as a coordinator of a single event"""
    # Names of the event attributes coordinated in country 1 and country 2
    coordinatedEvent = 'state1_openCompetition'
    country2CoordinatedEvent = 'country2_state1_openCompetition'
    eventPermissionLevel = None
    email_user_eventcoordinator = 'eventcoordinator@user.com'

    # The inherited list tests cover coordinating one event, these are for also coordinating a second event
    # expectedTwoEventStrings are the strings listed in addition to expectedStrings
    secondCoordinatedEvent = 'state2_openCompetition'
    expectedTwoEventListItems = None
    expectedTwoEventStrings = []

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        if not hasattr(cls, cls.coordinatedEvent):
            createEvents(cls)
        cls.user_eventcoordinator = User.objects.create_user(
            email=cls.email_user_eventcoordinator,
            password=cls.password,
            adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION,
            homeCountry=cls.state1.country,
            homeState=cls.state1,
        )
        AssociationMember.objects.create(
            user=cls.user_eventcoordinator,
            country=cls.state1.country,
            birthday=datetime.date.today() - datetime.timedelta(days=20*365),
            rulesAcceptedDate=timezone.now(),
            membershipStartDate=timezone.now(),
        )
        cls.coord_eventcoordinator = EventCoordinator.objects.create(
            user=cls.user_eventcoordinator,
            event=getattr(cls, cls.coordinatedEvent),
            permissionLevel=cls.eventPermissionLevel,
            position='Text',
        )

    def setUp(self):
        super().setUp()
        self.client.login(request=HttpRequest(), username=self.email_user_eventcoordinator, password=self.password)
        self.loggedInUser = self.user_eventcoordinator

    def coordinateEvent(self, eventName):
        EventCoordinator.objects.create(
            user=self.loggedInUser,
            event=getattr(self, eventName),
            permissionLevel=self.eventPermissionLevel,
            position='Text',
        )

    def makeCountry2Admin(self):
        self.coordinateEvent(self.country2CoordinatedEvent)

    def testListCorrectNumberTwoEvents(self):
        self.coordinateEvent(self.secondCoordinatedEvent)
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertContains(response, f'{self.expectedTwoEventListItems} {self.modelName}')

    def testListCorrectContentTwoEvents(self):
        self.coordinateEvent(self.secondCoordinatedEvent)
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))

        for expectedString in self.expectedStrings + self.expectedTwoEventStrings:
            self.assertContains(response, expectedString)

        for expectedMissingString in self.expectedMissingStrings:
            if expectedMissingString not in self.expectedTwoEventStrings:
                self.assertNotContains(response, expectedMissingString)

class EventCoordinatorNoAccessMixin:
    """For models event coordinators have no access to, so only the denied cases apply. Must be the first base class"""
    listLoadsCode = GET_DENIED_ALL
    changeLoadsCode = GET_DENIED_ALL
    countryWideChangeLoadsCode = GET_DENIED_ALL
    wrongStateCode = GET_DENIED_ALL
    addLoadsCode = GET_DENIED_ALL
    deleteLoadsCode = GET_DENIED_ALL
    addPostCode = POST_DENIED
    changePostCode = POST_DENIED

    # Tests of list contents and page contents don't apply without access
    testListCorrectNumber = None
    testListCorrectContent = None
    testListCorrectNumberTwoEvents = None
    testListCorrectContentTwoEvents = None
    testListMultipleCountriesNoneSelected = None
    testListMultipleCountriesSelectedCountry = None
    testChangeLoadsMultipleCountriesSelectedCountry = None
    testListDisplayCountryDefault = None
    testListDisplayCountryMultipleCountriesNoneSelected = None
    testListDisplayCountryMultipleCountriesSelectedCountry = None
    testChangeEditable = None
    testChangeReadOnly = None

class SavedRegistrationValuesTestsMixin:
    """For teams and workshop attendees, the saved mentor and school can be kept by coordinators who can't view them"""
    def testPostChangeKeepsSavedUnviewableMentorAndSchool(self):
        mentorUser, school = self.user_state2_school3_mentor4, self.school3_state2
        obj = getattr(self, self.state1Obj)
        type(obj).objects.filter(pk=obj.pk).update(mentorUser=mentorUser, school=school)
        # Users and schools from elsewhere are only viewable while the event is recent
        Event.objects.filter(pk=obj.event_id).update(year=datetime.date.today().year - 2)

        for url in [
            reverse('admin:users_user_change', args=(mentorUser.pk,)),
            reverse('admin:schools_school_change', args=(school.pk,)),
        ]:
            self.assertEqual(self.client.get(url).status_code, GET_DENIED, url)

        payload = dict(self.validPayload, mentorUser=mentorUser.pk, school=school.pk)
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(obj.pk,)), data=payload)

        self.assertEqual(response.status_code, POST_SUCCESS)
        obj.refresh_from_db()
        self.assertEqual((obj.mentorUser, obj.school), (mentorUser, school))

class EventCoordinatorRegistrationTestsMixin:
    """Mentor and school choices for event coordinators adding and changing teams and workshop attendees.
    Only mentors and schools entered in their event are viewable, so only those can be selected.
    createRegistration(mentorUser, school) must be defined to enter them in the coordinated event."""
    invalidChoice = 'Select a valid choice. That choice is not one of the available choices.'

    def postRegistration(self, page, mentorUser, school):
        args = (self.state1ObjID,) if page == 'change' else ()
        payload = dict(self.validPayload, mentorUser=mentorUser.pk, school=school.pk)
        return self.client.post(reverse(f'admin:{self.modelURLName}_{page}', args=args), data=payload)

    def checkViewableMentorAndSchoolAccepted(self, page):
        mentorUser, school = self.user_state1_school2_mentor3, self.school2_state1
        self.createRegistration(mentorUser, school)

        response = self.postRegistration(page, mentorUser, school)
        self.assertEqual(response.status_code, POST_SUCCESS)

        model = response.wsgi_request.resolver_match.func.model_admin.model
        obj = model.objects.get(pk=self.state1ObjID) if page == 'change' else model.objects.latest('pk')
        self.assertEqual((obj.mentorUser, obj.school), (mentorUser, school))

    def checkUnviewableMentorAndSchoolDenied(self, page):
        response = self.postRegistration(page, self.user_state2_school3_mentor4, self.school3_state2)

        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        form = response.context['adminform'].form
        self.assertIn(self.invalidChoice, form.errors.get('mentorUser', []))
        self.assertIn(self.invalidChoice, form.errors.get('school', []))

    def testPostAddViewableMentorAndSchool(self):
        self.checkViewableMentorAndSchoolAccepted('add')

    def testPostChangeViewableMentorAndSchool(self):
        self.checkViewableMentorAndSchoolAccepted('change')

    def testPostAddUnviewableMentorAndSchool(self):
        self.checkUnviewableMentorAndSchoolDenied('add')

    def testPostChangeUnviewableMentorAndSchool(self):
        self.checkUnviewableMentorAndSchoolDenied('change')

class Base_Test_EventFullCoordinator(EventCoordinatorBase):
    """Test admin access with a coordinator with full permissions to an event in state 1.
    The codes are the defaults for objects belonging to the event, override for models that are view only."""
    eventPermissionLevel = 'full'

    listLoadsCode = GET_SUCCESS
    changeLoadsCode = GET_SUCCESS
    countryWideChangeLoadsCode = GET_DENIED

    addLoadsCode = GET_SUCCESS
    deleteLoadsCode = GET_SUCCESS

    addPostCode = POST_SUCCESS
    changePostCode = POST_SUCCESS

    def testChangeEditable(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        if self.changePostCode == POST_SUCCESS:
            self.assertContains(response, 'Save and continue editing')
        else:
            self.assertNotContains(response, 'Save and continue editing')

class Base_Test_EventViewCoordinator(EventCoordinatorBase):
    """Test admin access with a coordinator with view permissions to an event in state 1"""
    eventPermissionLevel = 'viewall'

    listLoadsCode = GET_SUCCESS
    changeLoadsCode = GET_SUCCESS
    countryWideChangeLoadsCode = GET_DENIED

    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY

    addPostCode = POST_DENIED
    changePostCode = POST_DENIED

    def testChangeReadOnly(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.assertNotContains(response, 'Save')
        self.assertNotContains(response, 'Save and continue editing')
        self.assertContains(response, 'Close')
