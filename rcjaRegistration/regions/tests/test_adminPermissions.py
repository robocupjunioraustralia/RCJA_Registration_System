from regions.models import Country, Region
from common.baseTests import Base_Test_NotStaff, Base_Test_SuperUser, Base_Test_FullCoordinator, Base_Test_CountryWideFullCoordinator, Base_Test_ViewCoordinator, Base_Test_EventFullCoordinator, Base_Test_EventViewCoordinator, EventCoordinatorNoAccessMixin, ADDDELETE_PAGE_DENIED_VIEWONLY, POST_DENIED, GET_SUCCESS, POST_SUCCESS, POST_VALIDATION_FAILURE

from django.test import TestCase
from django.urls import reverse

from regions.models import State
from coordination.models import Coordinator

# Country

class Country_Base:
    modelName = 'Countr' # Prefix of both 'Country' and 'Countries' in the change list count
    modelURLName = 'regions_country'
    # Countries have no state, so both state objects are country 1
    state1Obj = 'country1'
    state2Obj = 'country1'
    country2Obj = 'country2'
    expectedCountry2ListItems = 1
    # Match the list cells, country names are always shown in the admin country selector
    expectedCountry2Strings = [
        'NZL',
    ]
    validPayload = {
        'name': 'New Country',
        'alphaCode': 'NEW',
        'invoiceFromName': 'New invoice sender',
        'invoiceFromDetails': 'New invoice details',
        'invoiceFooterMessage': 'New invoice footer',
        'firstInvoiceNumber': 100,
        'currencyCode': 'NZD',
        'currencySymbol': '$',
        'taxPercentage': 15,
        'taxName': 'GST',
        'paypalFeeMultiplier': 1,
        'paypalFeeConstant': 0,
        'surchargeAmount': 5,
        'surchargeName': 'New surcharge',
    }

    @classmethod
    def additionalSetup(cls):
        cls.country1 = cls.state1.country

class Test_Country_NotStaff(Country_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_Country_SuperUser(Country_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 2
    expectedStrings = [
        'AUS',
        'NZL',
    ]
    expectedMissingStrings = []

    # Readonly fields

    expectedAddEditableFields = [
        ('name', 'Name'),
        ('alphaCode', 'Country code'),
        ('domain', 'Domain'),
        ('associationMembershipEnabled', 'Association membership enabled'),
        ('organisationName', 'Organisation name'),
        ('organisationShortTitle', 'Organisation short title'),
        ('supportEmail', 'Support email'),
        ('supportEmailSubject', 'Support email subject'),
        ('termsAndConditions', 'Terms and conditions'),
        ('logo', 'Logo'),
        ('squareLogo', 'Square logo'),
        ('loginSplashImage', 'Login splash image'),
        ('invoiceFromName', 'Invoice from name'),
        ('invoiceFromDetails', 'Invoice from details'),
        ('invoiceFooterMessage', 'Invoice footer message'),
        ('firstInvoiceNumber', 'First invoice number'),
        ('surchargeAmount', 'Surcharge amount'),
        ('surchargeName', 'Surcharge name'),
        ('surchargeInvoiceDescription', 'Surcharge invoice description'),
        ('surchargeEventDescription', 'Surcharge event page description'),
    ]
    expectedChangeEditableFields = [
        ('name', 'Name'),
        ('alphaCode', 'Country code'),
        ('domain', 'Domain'),
        ('associationMembershipEnabled', 'Association membership enabled'),
        ('organisationName', 'Organisation name'),
        ('organisationShortTitle', 'Organisation short title'),
        ('supportEmail', 'Support email'),
        ('supportEmailSubject', 'Support email subject'),
        ('termsAndConditions', 'Terms and conditions'),
        ('logo', 'Logo'),
        ('squareLogo', 'Square logo'),
        ('loginSplashImage', 'Login splash image'),
        ('invoiceFromName', 'Invoice from name'),
        ('invoiceFromDetails', 'Invoice from details'),
        ('invoiceFooterMessage', 'Invoice footer message'),
        ('firstInvoiceNumber', 'First invoice number'),
        ('surchargeAmount', 'Surcharge amount'),
        ('surchargeName', 'Surcharge name'),
        ('surchargeInvoiceDescription', 'Surcharge invoice description'),
        ('surchargeEventDescription', 'Surcharge event page description'),
    ]

class Country_Coordinators_Base(Country_Base):
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED

    expectedListItems = 1
    expectedStrings = [
        'AUS',
    ]
    expectedMissingStrings = [
        'NZL',
    ]

class Country_StateCoordinators_Base(Country_Coordinators_Base):
    # State coordinators can view their own country
    wrongStateCode = GET_SUCCESS
    changePostCode = POST_DENIED

    # Readonly fields

    expectedChangeReadonlyFields = [
        ('name', 'Name'),
        ('alphaCode', 'Country code'),
        ('domain', 'Domain'),
        ('associationMembershipEnabled', 'Association membership enabled'),
        ('organisationName', 'Organisation name'),
        ('organisationShortTitle', 'Organisation short title'),
        ('supportEmail', 'Support email'),
        ('supportEmailSubject', 'Support email subject'),
        ('termsAndConditions', 'Terms and conditions'),
        ('logo', 'Logo'),
        ('squareLogo', 'Square logo'),
        ('loginSplashImage', 'Login splash image'),
        ('invoiceFromName', 'Invoice from name'),
        ('invoiceFromDetails', 'Invoice from details'),
        ('invoiceFooterMessage', 'Invoice footer message'),
        ('firstInvoiceNumber', 'First invoice number'),
        ('surchargeAmount', 'Surcharge amount'),
        ('surchargeName', 'Surcharge name'),
        ('surchargeInvoiceDescription', 'Surcharge invoice description'),
        ('surchargeEventDescription', 'Surcharge event page description'),
    ]

class Test_Country_FullCoordinator(Country_StateCoordinators_Base, Base_Test_FullCoordinator, TestCase):
    def testChangeReadOnly(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.assertNotContains(response, 'Save')
        self.assertContains(response, 'Close')

class Test_Country_CountryWideFullCoordinator(Country_Coordinators_Base, Base_Test_CountryWideFullCoordinator, TestCase):

    # Readonly fields

    expectedChangeReadonlyFields = [
        ('name', 'Name'),
        ('alphaCode', 'Country code'),
        ('domain', 'Domain'),
    ]

    expectedChangeEditableFields = [
        ('associationMembershipEnabled', 'Association membership enabled'),
        ('organisationName', 'Organisation name'),
        ('organisationShortTitle', 'Organisation short title'),
        ('supportEmail', 'Support email'),
        ('supportEmailSubject', 'Support email subject'),
        ('termsAndConditions', 'Terms and conditions'),
        ('logo', 'Logo'),
        ('squareLogo', 'Square logo'),
        ('loginSplashImage', 'Login splash image'),
        ('invoiceFromName', 'Invoice from name'),
        ('invoiceFromDetails', 'Invoice from details'),
        ('invoiceFooterMessage', 'Invoice footer message'),
        ('firstInvoiceNumber', 'First invoice number'),
        ('surchargeAmount', 'Surcharge amount'),
        ('surchargeName', 'Surcharge name'),
        ('surchargeInvoiceDescription', 'Surcharge invoice description'),
        ('surchargeEventDescription', 'Surcharge event page description'),
    ]

class Test_Country_ViewCoordinator(Country_StateCoordinators_Base, Base_Test_ViewCoordinator, TestCase):
    pass

class Country_EventCoordinators_Base(Country_StateCoordinators_Base):
    # Both events are in country 1 by default, so use a country 2 event for the second event
    secondCoordinatedEvent = 'country2_state1_openCompetition'
    expectedTwoEventListItems = 2
    expectedTwoEventStrings = [
        'NZL',
    ]

class Test_Country_EventFullCoordinator(Country_EventCoordinators_Base, Base_Test_EventFullCoordinator, TestCase):
    pass

class Test_Country_EventViewCoordinator(Country_EventCoordinators_Base, Base_Test_EventViewCoordinator, TestCase):
    pass

# State

class State_Base:
    modelName = 'State'
    modelURLName = 'regions_state'
    state1Obj = 'state1'
    state2Obj = 'state2'
    country2Obj = 'country2_state1'
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'NZ State',
    ]
    validPayload = {
        'name': 'New State',
        'abbreviation': 'new',
        'coordinator_set-TOTAL_FORMS': 0,
        'coordinator_set-INITIAL_FORMS': 0,
        'coordinator_set-MIN_NUM_FORMS': 0,
        'coordinator_set-MAX_NUM_FORMS': 1000,
    }

    @classmethod
    def updatePayload(cls):
        cls.validPayload['country'] = cls.state1.country.id

class Test_State_NotStaff(State_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_State_SuperUser(State_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 3
    expectedStrings = [
        'State 1',
        'State 2',
        'NZ State',
    ]
    expectedMissingStrings = []

    # Inlines

    expectedAddInlines = []
    expectedMissingAddInlines = [
        'Coordinators',
    ]
    expectedChangeInlines = [
        'Coordinators',
    ]
    expectedMissingChangeInlines = []

    # Readonly fields

    expectedAddEditableFields = [
        ('typeCompetition', 'Competition'),
        ('typeUserRegistration', 'User registration'),
        ('typeWebsite', 'Website'),
        ('country', 'Country'),
    ]
    expectedAddReadonlyFields = [
        ('typeCountryWide', 'Country-wide'),
    ]
    expectedChangeEditableFields = [
        ('typeCountryWide', 'Country-wide'),
        ('typeWebsite', 'Website'),
    ]
    expectedChangeReadonlyFields = [
        ('typeCompetition', 'Competition'), # Existing states are typeCompetition=True and typeUserRegistration=True
        ('typeUserRegistration', 'User registration'),
        ('country', 'Country'),
    ]

    # Additional readonly field tests

    def testCorrectReadonlyFields_changeNotUserRegistration_NotCompetition(self):
        self.state3 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 3', abbreviation='ST3')

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state3.id,)))

        self.checkEditable(response, [
            ('typeCompetition', 'Competition'),
            ('typeUserRegistration', 'User registration'),
            ('typeCountryWide', 'Country-wide'),
            ('typeWebsite', 'Website'),
        ])

    def testCorrectReadonlyFields_changeNotUserRegistration_Competition(self):
        self.state3 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 3', abbreviation='ST3', typeCompetition=True)

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state3.id,)))

        self.checkEditable(response, [
            ('typeUserRegistration', 'User registration'),
            ('typeCountryWide', 'Country-wide'),
            ('typeWebsite', 'Website'),
        ])
        self.checkReadonly(response, [
            ('typeCompetition', 'Competition'),
        ])

    def testCorrectReadonlyFields_changeUserRegistration_NotCompetition(self):
        self.state3 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 3', abbreviation='ST3', typeUserRegistration=True)

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state3.id,)))

        self.checkEditable(response, [
            ('typeCompetition', 'Competition'),
            ('typeCountryWide', 'Country-wide'),
            ('typeWebsite', 'Website'),
        ])
        self.checkReadonly(response, [
            ('typeUserRegistration', 'User registration'),
        ])

    def testCorrectReadonlyFields_changeCountryWide(self):
        self.state3 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 3', abbreviation='ST3', typeCountryWide=True)

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state3.id,)))

        self.checkReadonly(response, [
        ])
        self.checkEditable(response, [
            ('typeCompetition', 'Competition'),
            ('typeUserRegistration', 'User registration'),
            ('typeCountryWide', 'Country-wide'),
            ('typeWebsite', 'Website'),
        ])

    def testCorrectReadonlyFields_changeOtherCountryWide(self):
        self.state3 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 3', abbreviation='ST3')
        self.state4 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 4', abbreviation='ST4', typeCountryWide=True)

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state3.id,)))

        self.checkReadonly(response, [
            ('typeCountryWide', 'Country-wide'),
        ])
        self.checkEditable(response, [
            ('typeCompetition', 'Competition'),
            ('typeUserRegistration', 'User registration'),
            ('typeWebsite', 'Website'),
        ])

    def testCorrectReadonlyFields_changeOtherCountryState_countryWide(self):
        self.state3 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 3', abbreviation='ST3')
        self.country2_state1.typeCountryWide = True
        self.country2_state1.save()

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state3.id,)))

        self.checkEditable(response, [
            ('typeCountryWide', 'Country-wide'),
            ('typeCompetition', 'Competition'),
            ('typeUserRegistration', 'User registration'),
            ('typeWebsite', 'Website'),
        ])

class State_Coordinators_Base(State_Base):
    expectedListItems = 1
    expectedStrings = [
        'State 1',
    ]
    expectedMissingStrings = [
        'State 2',
        'NZ State',
    ]

class Test_State_FullCoordinator(State_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED

    # Inlines

    expectedChangeInlines = [
        'Coordinators',
    ]
    expectedMissingChangeInlines = []

    # Readonly fields

    expectedChangeReadonlyFields = [
        ('typeCompetition', 'Competition'),
        ('typeUserRegistration', 'User registration'),
        ('typeCountryWide', 'Country-wide'),
        ('typeWebsite', 'Website'),
        ('country', 'Country'),
    ]

    # Additional readonly field tests

    def testCorrectReadonlyFields_changeNotRegistration(self):
        self.state3 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 3', abbreviation='ST3')
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user_state1_fullcoordinator, state=self.state3, permissionLevel='full', position='Text')

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state3.id,)))

        self.checkReadonly(response, [
            ('typeCompetition', 'Competition'),
            ('typeUserRegistration', 'User registration'),
            ('typeCountryWide', 'Country-wide'),
            ('typeWebsite', 'Website'),
        ])

    def testCorrectReadonlyFields_changeCountryWide(self):
        self.state3 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 3', abbreviation='ST3', typeCountryWide=True)
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user_state1_fullcoordinator, state=self.state3, permissionLevel='full', position='Text')

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state3.id,)))

        self.checkReadonly(response, [
            ('typeCompetition', 'Competition'),
            ('typeUserRegistration', 'User registration'),
            ('typeCountryWide', 'Country-wide'),
            ('typeWebsite', 'Website'),
        ])

    def testCorrectReadonlyFields_changeOtherCountryWide(self):
        self.state3 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 3', abbreviation='ST3')
        self.state4 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), name='State 4', abbreviation='ST4', typeCountryWide=True)
        Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user_state1_fullcoordinator, state=self.state3, permissionLevel='full', position='Text')

        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state3.id,)))

        self.checkReadonly(response, [
            ('typeCompetition', 'Competition'),
            ('typeUserRegistration', 'User registration'),
            ('typeCountryWide', 'Country-wide'),
            ('typeWebsite', 'Website'),
        ])

class Test_State_CountryWideFullCoordinator(State_Base, Base_Test_CountryWideFullCoordinator, TestCase):

    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED

    expectedListItems = 2
    expectedStrings = [
        'State 1',
        'State 2',
    ]
    expectedMissingStrings = [
        'NZ State',
    ]

    # Inlines

    expectedChangeInlines = [
        'Coordinators',
    ]
    expectedMissingChangeInlines = []

    # Readonly fields

    expectedChangeReadonlyFields = [
        ('typeCompetition', 'Competition'),
        ('typeUserRegistration', 'User registration'),
        ('typeCountryWide', 'Country-wide'),
        ('typeWebsite', 'Website'),
    ]

class Test_State_ViewCoordinator(State_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):

    # Inlines

    expectedChangeInlines = []
    expectedMissingChangeInlines = [
        'Coordinators',
    ]

    # Readonly fields

    expectedChangeReadonlyFields = [
        ('typeCompetition', 'Competition'),
        ('typeUserRegistration', 'User registration'),
        ('typeCountryWide', 'Country-wide'),
        ('typeWebsite', 'Website'),
    ]

class State_EventCoordinators_Base(State_Coordinators_Base):
    # States are view only for event coordinators, and only the event's state
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED
    changePostCode = POST_DENIED

    expectedTwoEventListItems = 2
    expectedTwoEventStrings = [
        'State 2',
    ]

    expectedMissingChangeInlines = [
        'Coordinators',
    ]
    expectedChangeReadonlyFields = [
        ('typeCompetition', 'Competition'),
        ('typeUserRegistration', 'User registration'),
        ('typeCountryWide', 'Country-wide'),
        ('typeWebsite', 'Website'),
    ]

class Test_State_EventFullCoordinator(State_EventCoordinators_Base, Base_Test_EventFullCoordinator, TestCase):
    pass

class Test_State_EventViewCoordinator(State_EventCoordinators_Base, Base_Test_EventViewCoordinator, TestCase):
    pass

# Region

class Region_Base:
    modelName = 'Region'
    modelURLName = 'regions_region'
    state1Obj = 'region2_state1'
    state2Obj = 'region3_state2'
    countryWideObj = 'region1'
    country2Obj = 'country2_region2_state1'
    expectedCountry2ListItems = 2
    expectedCountry2Strings = [
        'NZ Country-wide Region',
        'NZ State Region',
    ]
    validPayload = {
        'name': 'New Region',
        'state': 0,
    }

    @classmethod
    def updatePayload(cls):
        cls.validPayload['state'] = cls.state1.id
        cls.validPayload['country'] = cls.state1.country_id

class Test_Region_NotStaff(Region_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_Region_SuperUser(Region_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 5
    expectedStrings = [
        'Region 1',
        'Region 2',
        'Region 3',
        'NZ Country-wide Region',
        'NZ State Region',
    ]
    expectedMissingStrings = []

    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

    def test_state_autocomplete_filtered_to_full_permissions(self):
        response = self.client.get(reverse('admin:autocomplete')+f"?app_label=regions&model_name=region&field_name=state", HTTP_REFERER=reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        self.assertContains(response, 'State 1')
        self.assertContains(response, 'State 2')

class Region_Coordinators_Base(Region_Base):
    countryWideChangeLoadsCode = GET_SUCCESS
    expectedListItems = 2
    expectedStrings = [
        'Region 1',
        'Region 2',
    ]
    expectedMissingStrings = [
        'Region 3',
        'NZ Country-wide Region',
        'NZ State Region',
    ]

class Test_Region_FullCoordinator(Region_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'This field is required.')

    def testPostAddWrongState(self):
        payload = self.validPayload.copy()
        payload['state'] = self.state2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'Select a valid choice. That choice is not one of the available choices.')

    def test_state_autocomplete_filtered_to_full_permissions(self):
        from coordination.models import Coordinator
        self.coord_state2_viewcoordinator = Coordinator.objects.create(country=Country.objects.get(alphaCode='AUS'), user=self.user_state1_fullcoordinator, state=self.state2, permissionLevel='viewall', position='Text')
        response = self.client.get(reverse('admin:autocomplete')+f"?app_label=regions&model_name=region&field_name=state", HTTP_REFERER=reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        self.assertContains(response, 'State 1')
        self.assertNotContains(response, 'State 2')

    def testStateCoordinatorWithCountryWidePermInOtherCountryCannotAddCountryWide(self):
        Coordinator.objects.create(user=self.loggedInUser, country=self.country2, state=None, permissionLevel='full', position="text")
        payload = self.validPayload.copy()
        payload['state'] = ''

        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Please correct the error below.')
        self.assertContains(response, 'You do not have permission to save this object with the selected country or state.')
        self.assertFalse(Region.objects.filter(name=payload['name']).exists())

class Test_Region_CountryWideFullCoordinator(Region_Coordinators_Base, Base_Test_CountryWideFullCoordinator, TestCase):
    country2CountryWideObj = 'country2_region1'
    country2AddPayload = {
        'country': 'country2',
        'state': 'country2_state1',
    }

    expectedListItems = 3
    expectedStrings = [
        'Region 1',
        'Region 2',
        'Region 3',
    ]
    expectedMissingStrings = [
        'NZ Country-wide Region',
        'NZ State Region',
    ]

    def testPostAddBlankState(self):
        payload = self.validPayload.copy()
        del payload['state']
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

    def testPostAddWrongState(self):
        payload = self.validPayload.copy()
        payload['state'] = self.state2.id
        response = self.client.post(reverse(f'admin:{self.modelURLName}_add'), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)

    def testCountryWideChangeEditable(self):
        if self.countryWideObjID is not None:
            response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.countryWideObjID,)))
            self.assertContains(response, 'Save and continue editing')

    def test_state_autocomplete_filtered_to_full_permissions(self):
        response = self.client.get(reverse('admin:autocomplete')+f"?app_label=regions&model_name=region&field_name=state", HTTP_REFERER=reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        self.assertContains(response, 'State 1')
        self.assertContains(response, 'State 2')

class Test_Region_ViewCoordinator(Region_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    def test_state_autocomplete_filtered_to_full_permissions(self):
        response = self.client.get(reverse('admin:autocomplete')+f"?app_label=regions&model_name=region&field_name=state", HTTP_REFERER=reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        self.assertNotContains(response, 'State 1')
        self.assertNotContains(response, 'State 2')

class Test_Region_EventFullCoordinator(EventCoordinatorNoAccessMixin, Region_Base, Base_Test_EventFullCoordinator, TestCase):
    pass

class Test_Region_EventViewCoordinator(EventCoordinatorNoAccessMixin, Region_Base, Base_Test_EventViewCoordinator, TestCase):
    pass

