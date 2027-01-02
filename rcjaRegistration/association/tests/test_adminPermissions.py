from common.baseTests import Base_Admin_Test, Base_Test_NotStaff, Base_Test_SuperUser, Base_Test_CountryWideFullCoordinator, Base_Test_EventFullCoordinator, Base_Test_EventViewCoordinator, EventCoordinatorNoAccessMixin, createAssociationMemberships, GET_DENIED_ALL, POST_VALIDATION_FAILURE, POST_SUCCESS, POST_DENIED

from django.http import HttpRequest
from django.test import TestCase
from django.urls import reverse

import datetime

# AssociationMember

class AssociationMember_Base:
    modelName = 'Association Member'
    modelURLName = 'association_associationmember'
    state1Obj = 'state1_associationMember1'
    state2Obj = 'state2_associationMember3'
    country2Obj = 'country2_associationMember1'
    expectedCountry2ListItems = 1
    expectedCountry2Strings = [
        'nzmentor@user.com',
    ]
    validPayload = {
        'birthday': (datetime.datetime.now() + datetime.timedelta(days=-10)).date(),
        'user': 0,
        'country': 0,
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
        cls.validPayload['country'] = cls.user_state1_school2_mentor3.homeCountry.id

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
    expectedListItems = 9
    expectedStrings = [
        'user6@user.com',
        'user7@user.com',
        'user9@user.com',
        'nzmentor@user.com',
    ]
    expectedMissingStrings = []

class AssociationMember_StateCoordinator_Base(AssociationMember_Base, Base_Admin_Test):
    listLoadsCode = GET_DENIED_ALL
    changeLoadsCode = GET_DENIED_ALL
    countryWideChangeLoadsCode = GET_DENIED_ALL
    addLoadsCode = GET_DENIED_ALL
    deleteLoadsCode = GET_DENIED_ALL

    def setUp(self):
        super().setUp()
        self.client.login(request=HttpRequest(), username=getattr(self, self.coordinatorEmail), password=self.password)

    def testChangeDeniedOtherStateAndCountry(self):
        for objID in (self.state2ObjID, self.country2ObjID):
            with self.subTest(objID=objID):
                response = self.client.get(reverse(f'admin:{self.modelURLName}_change', args=(objID,)))
                self.assertEqual(response.status_code, GET_DENIED_ALL)

    def testPostDenied(self):
        for action, args in (
            ('add', ()),
            ('change', (self.state1ObjID,)),
            ('delete', (self.state1ObjID,)),
        ):
            with self.subTest(action=action):
                response = self.client.post(reverse(f'admin:{self.modelURLName}_{action}', args=args), data=self.validPayload)
                self.assertEqual(response.status_code, POST_DENIED)

    def testBulkActionsDenied(self):
        for action in ('bulkApproveMembers', 'bulkRejectMembers'):
            with self.subTest(action=action):
                response = self.client.post(
                    reverse(f'admin:{self.modelURLName}_changelist'),
                    data={'action': action, '_selected_action': [self.state1ObjID]},
                )
                self.assertEqual(response.status_code, POST_DENIED)
                self.state1_associationMember1.refresh_from_db()
                self.assertEqual(self.state1_associationMember1.approvalStatus, 'pending')

class Test_AssociationMember_FullCoordinator(AssociationMember_StateCoordinator_Base, TestCase):
    coordinatorEmail = 'email_user_state1_fullcoordinator'

class Test_AssociationMember_CountryWideFullCoordinator(AssociationBulkActionsTestsMixin, AdditionalAssociationMemberTestsMixin, AssociationMember_Base, Base_Test_CountryWideFullCoordinator, TestCase):

    expectedListItems = 8
    expectedStrings = [
        'user6@user.com',
        'user7@user.com',
        'user9@user.com',
    ]
    expectedMissingStrings = [
        'nzmentor@user.com',
    ]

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

class Test_AssociationMember_ViewCoordinator(AssociationMember_StateCoordinator_Base, TestCase):
    coordinatorEmail = 'email_user_state1_viewcoordinator'

class Test_AssociationMember_EventFullCoordinator(EventCoordinatorNoAccessMixin, AssociationMember_Base, Base_Test_EventFullCoordinator, TestCase):
    pass

class Test_AssociationMember_EventViewCoordinator(EventCoordinatorNoAccessMixin, AssociationMember_Base, Base_Test_EventViewCoordinator, TestCase):
    pass
