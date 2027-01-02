from common.baseTests import Base_Test_NotStaff, Base_Test_SuperUser, Base_Test_FullCoordinator, Base_Test_CountryWideFullCoordinator, Base_Test_ViewCoordinator, Base_Test_EventFullCoordinator, Base_Test_EventViewCoordinator, EventCoordinatorNoAccessMixin, createEvents, createTeams, createInvoices, POST_VALIDATION_FAILURE, POST_SUCCESS, ADDDELETE_PAGE_DENIED_VIEWONLY, POST_DENIED, GET_SUCCESS

from django.test import TestCase
from django.urls import reverse

import datetime

# Team

class Invoice_Base:
    modelName = 'Invoice'
    modelURLName = 'invoices_invoice'
    state1Obj = 'state1_event1_invoice1'
    state2Obj = 'state2_event1_invoice2'
    country2Obj = 'country2_state1_event1_invoice1'
    expectedCountry2ListItems = 2
    expectedCountry2Strings = [
        'NZ Open Competition',
        'NZ Open Workshop',
    ]
    validPayload = {
        'purchaseOrderNumber': 'PONum',
        'notes': 'Notes',
        'invoicepayment_set-TOTAL_FORMS': 0,
        'invoicepayment_set-INITIAL_FORMS': 0,
        'invoicepayment_set-MIN_NUM_FORMS': 0,
        'invoicepayment_set-MAX_NUM_FORMS': 1000,
    }

    @classmethod
    def additionalSetup(cls):
        createEvents(cls)
        createInvoices(cls)
        createTeams(cls)

class Test_Invoice_NotStaff(Invoice_Base, Base_Test_NotStaff, TestCase):
    pass

class Test_Invoice_SuperUser(Invoice_Base, Base_Test_SuperUser, TestCase):
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY

    expectedListItems = 4
    expectedStrings = [
        'State 1 Open Competition',
        'State 2 Open Competition',
        'NZ Open Competition',
        'NZ Open Workshop', # Non-zero invoice because NZ workshop has an attendee
    ]
    expectedMissingStrings = []

    def test_delete_loads_zero_dollar_invoice(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_delete', args=[self.state1_workshopEvent1_invoice1.id]))
        self.assertEqual(response.status_code, GET_SUCCESS)

class Invoice_Coordinators_Base(Invoice_Base):
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED

    expectedListItems = 1
    expectedStrings = [
        'State 1 Open Competition',
    ]
    expectedMissingStrings = [
        'State 2 Open Competition',
        'NZ Open Competition',
        'NZ Open Workshop',
    ]

class Test_Invoice_FullCoordinator(Invoice_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY

    def test_delete_denied_zero_dollar_invoice(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_delete', args=[self.state1_workshopEvent1_invoice1.id]))
        self.assertEqual(response.status_code, ADDDELETE_PAGE_DENIED_VIEWONLY)

class Test_Invoice_CountryWideFullCoordinator(Invoice_Base, Base_Test_CountryWideFullCoordinator, TestCase):

    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY

    expectedListItems = 2
    expectedStrings = [
        'State 1 Open Competition',
        'State 2 Open Competition',
    ]
    expectedMissingStrings = [
        'NZ Open Competition',
        'NZ Open Workshop',
    ]

class Test_Invoice_ViewCoordinator(Invoice_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    pass

class Invoice_EventCoordinators_Base(Invoice_Coordinators_Base):
    expectedTwoEventListItems = 2
    expectedTwoEventStrings = [
        'State 2 Open Competition',
    ]
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'NZ Open Competition',
    ]
    expectedMissingStrings = [
        'State 2 Open Competition',
        'State 1 Open Workshop',
        'NZ Open Competition',
        'NZ Open Workshop',
    ]

class Test_Invoice_EventFullCoordinator(Invoice_EventCoordinators_Base, Base_Test_EventFullCoordinator, TestCase):
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    addPostCode = POST_DENIED
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY

class Test_Invoice_EventViewCoordinator(EventCoordinatorNoAccessMixin, Invoice_Base, Base_Test_EventViewCoordinator, TestCase):
    """View event coordinators have no access to invoices"""
