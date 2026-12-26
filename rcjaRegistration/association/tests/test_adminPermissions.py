from common.baseTests import Base_Test_NotStaff, Base_Test_SuperUser, Base_Test_FullCoordinator, Base_Test_ViewCoordinator, createAssociationMemberships, POST_VALIDATION_FAILURE, GET_SUCCESS, POST_SUCCESS, ADDDELETE_PAGE_DENIED_VIEWONLY, POST_DENIED

from django.test import TestCase
from django.urls import reverse

import datetime

# AssociationMember

class AssociationMember_Base:
    modelName = 'Association Member'
    modelURLName = 'association_associationmember'
    state1Obj = 'state1_associationMember1'
    state2Obj = 'state2_associationMember3'
    validPayload = {
        'birthday': (datetime.datetime.now() + datetime.timedelta(days=-10)).date(),
        'user': 0,
        'approvalStatus':'pending',
        'membershipStartDate': datetime.date.today(),
        'rulesAcceptedDate': datetime.date.today(),
    }

    @classmethod
    def additionalSetup(cls):
        createAssociationMemberships(cls)

    @classmethod
    def updatePayload(cls):
        cls.validPayload['user'] = cls.user_state1_school2_mentor3.id

class Test_AssociationMember_NotStaff(AssociationMember_Base, Base_Test_NotStaff, TestCase):
    pass

class AdditionalAssociationMemberTestsMixin:
    expectedAddEditableFields = [
        ('approvalStatus', 'Approval status'),
        ('rulesAcceptedDate', 'Rules accepted date'),
    ]
    expectedAddReadonlyFields = [
        ('approvalRejectionBy', 'Approved/ rejected by'),
        ('approvalRejectionDate', 'Approval/ rejection date'),
    ]
    expectedChangeEditableFields = [
        ('approvalStatus', 'Approval status'),
        ('rulesAcceptedDate', 'Rules accepted date'),
    ]
    expectedChangeReadonlyFields = [
        ('approvalRejectionBy', 'Approved/ rejected by'),
        ('approvalRejectionDate', 'Approval/ rejection date'),
    ]

    def test_save_rulesAcceptedDate_changed(self):
        payload = self.validPayload.copy()
        payload['rulesAcceptedDate'] = datetime.date.today() + datetime.timedelta(days=-5)

        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)
        self.state1_associationMember1.refresh_from_db()
        self.assertEqual(self.state1_associationMember1.rulesAcceptedDate, datetime.date.today() + datetime.timedelta(days=-5))

    def test_save_rulesAcceptedDate_cleared(self):
        payload = self.validPayload.copy()
        payload['rulesAcceptedDate'] = ''

        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)
        self.state1_associationMember1.refresh_from_db()
        self.assertIsNone(self.state1_associationMember1.rulesAcceptedDate)

    def test_save_rulesAcceptedDate_cleared_approving(self):
        payload = self.validPayload.copy()
        payload['approvalStatus'] = 'approved'
        payload['rulesAcceptedDate'] = ''

        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Rules must be accepted before approval.')

    def test_save_rulesAcceptedDate_cleared_alreadyApproved(self):
        self.state1_associationMember1.approvalStatus = 'approved'
        self.state1_associationMember1.approvalRejectionDate = datetime.date.today()
        self.state1_associationMember1.save()

        payload = self.validPayload.copy()
        del payload['approvalStatus'] # since approvalStatus is readonly if already approved
        payload['rulesAcceptedDate'] = ''

        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Rules must be accepted before approval.')
        self.state1_associationMember1.refresh_from_db()
        self.assertIsNotNone(self.state1_associationMember1.rulesAcceptedDate)

    def test_save_membershipStartDate_cleared_alreadyApproved(self):
        self.state1_associationMember1.approvalStatus = 'approved'
        self.state1_associationMember1.approvalRejectionDate = datetime.date.today()
        self.state1_associationMember1.save()

        payload = self.validPayload.copy()
        del payload['approvalStatus'] # since approvalStatus is readonly if already approved
        payload['membershipStartDate'] = ''

        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_VALIDATION_FAILURE)
        self.assertContains(response, 'Membership start date must be set before approval.')
        self.state1_associationMember1.refresh_from_db()
        self.assertIsNotNone(self.state1_associationMember1.membershipStartDate)

    def test_approvalStatus_approved_readonly(self):
        self.state1_associationMember1.approvalStatus = 'approved'
        self.state1_associationMember1.approvalRejectionDate = datetime.date.today()
        self.state1_associationMember1.save()
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))

        self.checkReadonly(response, [('approvalStatus', 'Approval status'),])

    def test_save_sets_approvalRejectionBy_not_already_set(self):
        payload = self.validPayload.copy()
        payload['approvalStatus'] = 'approved'

        self.assertIsNone(self.state1_associationMember1.approvalRejectionBy)

        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)
        self.state1_associationMember1.refresh_from_db()
        self.assertEqual(self.state1_associationMember1.approvalRejectionBy, self.loggedInUser)

    def test_save_does_not_set_approvalRejectionBy_already_set(self):
        payload = self.validPayload.copy()
        payload['approvalStatus'] = 'approved'
        self.state1_associationMember1.approvalRejectionBy = self.user_state2_super2
        self.state1_associationMember1.save()

        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)
        self.state1_associationMember1.refresh_from_db()
        self.assertEqual(self.state1_associationMember1.approvalRejectionBy, self.user_state2_super2)

    def test_save_does_not_set_approvalRejectionBy_not_approved(self):
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=self.validPayload)
        self.assertEqual(response.status_code, POST_SUCCESS)
        self.state1_associationMember1.refresh_from_db()
        self.assertIsNone(self.state1_associationMember1.approvalRejectionBy)

    def test_save_sets_approvalRejectionDate_not_already_set(self):
        payload = self.validPayload.copy()
        payload['approvalStatus'] = 'approved'

        self.assertIsNone(self.state1_associationMember1.approvalRejectionDate)

        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)
        self.state1_associationMember1.refresh_from_db()
        self.assertEqual(self.state1_associationMember1.approvalRejectionDate, datetime.date.today())

    def test_save_does_not_set_approvalRejectionDate_already_set(self):
        payload = self.validPayload.copy()
        payload['approvalStatus'] = 'approved'
        self.state1_associationMember1.approvalRejectionDate = datetime.date.today() + datetime.timedelta(days=-1)
        self.state1_associationMember1.save()

        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=payload)
        self.assertEqual(response.status_code, POST_SUCCESS)
        self.state1_associationMember1.refresh_from_db()
        self.assertEqual(self.state1_associationMember1.approvalRejectionDate, datetime.date.today() + datetime.timedelta(days=-1))

    def test_save_does_not_set_approvalRejectionDate_not_approved(self):
        response = self.client.post(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)), data=self.validPayload)
        self.assertEqual(response.status_code, POST_SUCCESS)
        self.state1_associationMember1.refresh_from_db()
        self.assertIsNone(self.state1_associationMember1.approvalRejectionDate)

class AssociationBulkActionsTestsMixin:
    def runBulkAction(self, action, members, follow=False):
        return self.client.post(
            reverse(f'admin:{self.modelURLName}_changelist'),
            data={'action': action, '_selected_action': [member.id for member in members]},
            follow=follow,
        )

    def test_bulkApprove_action_available(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertContains(response, 'Approve selected')

    def test_bulkReject_action_available(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertContains(response, 'Reject selected')

    def test_bulkApprove_setsApproved(self):
        response = self.runBulkAction('bulkApproveMembers', [self.state1_associationMember1, self.state1_associationMember2])
        self.assertEqual(response.status_code, POST_SUCCESS)

        self.state1_associationMember1.refresh_from_db()
        self.state1_associationMember2.refresh_from_db()

        for member in (self.state1_associationMember1, self.state1_associationMember2):
            self.assertEqual(member.approvalStatus, 'approved')
            self.assertEqual(member.approvalRejectionBy, self.loggedInUser)
            self.assertEqual(member.approvalRejectionDate, datetime.date.today())

    def test_bulkReject_setsRejected(self):
        response = self.runBulkAction('bulkRejectMembers', [self.state1_associationMember1])
        self.assertEqual(response.status_code, POST_SUCCESS)

        self.state1_associationMember1.refresh_from_db()
        self.assertEqual(self.state1_associationMember1.approvalStatus, 'rejected')
        self.assertEqual(self.state1_associationMember1.approvalRejectionBy, self.loggedInUser)
        self.assertEqual(self.state1_associationMember1.approvalRejectionDate, datetime.date.today())

    def test_bulkApprove_successMessage(self):
        response = self.runBulkAction('bulkApproveMembers', [self.state1_associationMember1, self.state1_associationMember2], follow=True)
        self.assertContains(response, '2 association member(s) approved.')

    def test_bulkApprove_skipsReadonlyMembers(self):
        # Already approved/rejected members are readonly
        self.state1_associationMember1.approvalStatus = 'rejected'
        self.state1_associationMember1.approvalRejectionDate = datetime.date.today()
        self.state1_associationMember1.save()

        response = self.runBulkAction('bulkApproveMembers', [self.state1_associationMember1, self.state1_associationMember2], follow=True)

        self.state1_associationMember1.refresh_from_db()
        self.assertEqual(self.state1_associationMember1.approvalStatus, 'rejected')
        self.assertContains(response, '1 association member(s) skipped (status can only be changed if pending).')

        self.state1_associationMember2.refresh_from_db()
        self.assertEqual(self.state1_associationMember2.approvalStatus, 'approved')

    def test_bulkApprove_skipsValidationFailure(self):
        # Approval requires the rules to have been accepted
        self.state1_associationMember1.rulesAcceptedDate = None
        self.state1_associationMember1.save()

        response = self.runBulkAction('bulkApproveMembers', [self.state1_associationMember1], follow=True)

        self.state1_associationMember1.refresh_from_db()
        self.assertEqual(self.state1_associationMember1.approvalStatus, 'pending')
        self.assertContains(response, 'Rules must be accepted before approval.')

class Test_AssociationMember_SuperUser(AssociationBulkActionsTestsMixin, AdditionalAssociationMemberTestsMixin, AssociationMember_Base, Base_Test_SuperUser, TestCase):
    expectedListItems = 8
    expectedStrings = [
        'user6@user.com',
        'user7@user.com',
        'user9@user.com',
    ]
    expectedMissingStrings = []

class AssociationMember_Coordinators_Base(AssociationMember_Base):
    addLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY
    deleteLoadsCode = ADDDELETE_PAGE_DENIED_VIEWONLY

    addPostCode = POST_DENIED
    changePostCode = POST_DENIED

    expectedListItems = 5
    expectedStrings = [
        'user6@user.com',
        'user7@user.com',
    ]
    expectedMissingStrings = [
        'user9@user.com',
    ]

    def test_bulkApprove_action_hidden(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertNotContains(response, 'Approve selected')

    def test_bulkReject_action_hidden(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_changelist'))
        self.assertNotContains(response, 'Reject selected')

class Test_AssociationMember_FullCoordinator(AssociationMember_Coordinators_Base, Base_Test_FullCoordinator, TestCase):
    def testChangeReadOnly(self):
        response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(self.state1ObjID,)))
        self.assertNotContains(response, 'Save')
        self.assertNotContains(response, 'Save and continue editing')
        self.assertContains(response, 'Close')

class Test_AssociationMember_CountryWideFullCoordinator(AssociationBulkActionsTestsMixin, AdditionalAssociationMemberTestsMixin, Test_AssociationMember_FullCoordinator):
    addLoadsCode = GET_SUCCESS
    deleteLoadsCode = GET_SUCCESS

    addPostCode = POST_SUCCESS
    changePostCode = POST_SUCCESS

    wrongStateCode = GET_SUCCESS
    expectedListItems = 8
    expectedStrings = [
        'user6@user.com',
        'user7@user.com',
        'user9@user.com',
    ]
    expectedMissingStrings = []

    @classmethod
    def additionalSetup(cls):
        super().additionalSetup()
        cls.coord_state1_fullcoordinator.state = None
        cls.coord_state1_fullcoordinator.save()

    def testChangeReadOnly(self):
        pass

    def test_bulkApprove_action_hidden(self):
        pass

    def test_bulkReject_action_hidden(self):
        pass

class Test_AssociationMember_StateAssociationManager(Test_AssociationMember_FullCoordinator):
    @classmethod
    def additionalSetup(cls):
        super().additionalSetup()
        cls.coord_state1_fullcoordinator.permissionLevel = 'associationmanager'
        cls.coord_state1_fullcoordinator.save()

class Test_AssociationMember_CountryWideAssociationManager(Test_AssociationMember_CountryWideFullCoordinator):
    @classmethod
    def additionalSetup(cls):
        super().additionalSetup()
        cls.coord_state1_fullcoordinator.permissionLevel = 'associationmanager'
        cls.coord_state1_fullcoordinator.save()

class Test_AssociationMember_ViewCoordinator(AssociationMember_Coordinators_Base, Base_Test_ViewCoordinator, TestCase):
    pass
