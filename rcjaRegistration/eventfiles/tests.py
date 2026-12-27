from regions.models import Country
from django.test import TestCase, override_settings
from django.urls import reverse
from django.http import HttpRequest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from unittest.mock import patch

from invoices.models import InvoiceGlobalSettings
from users.models import User
from regions.models import State, Region
from schools.models import School, SchoolAdministrator, Campus
from events.models import Event, Year, Division, AvailableDivision
from coordination.models import Coordinator
from teams.models import Team, Student, HardwarePlatform, SoftwarePlatform

from .models import MentorEventFileType, MentorEventFileUpload, EventAvailableFileType
from .forms import MentorEventFileUploadForm
from .s3_upload import (
    MENTOR_FILE_PENDING_S3_KEY_PATTERN,
    MENTOR_FILE_S3_KEY_PATTERN,
    PRESIGNED_URL_EXPIRY_SECONDS,
    delete_s3_object,
    direct_s3_upload_enabled,
    generate_mentor_file_s3_key,
    generate_presigned_put_url,
    get_file_extension,
    pending_key_to_final_key,
    promote_pending_s3_object,
    validate_upload_metadata,
    verify_s3_object,
)

import datetime
import json

def newCommonSetUp(self):
        self.state1 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name='Victoria', abbreviation='VIC')
        self.state2 = State.objects.create(country=Country.objects.get(alphaCode='AUS'), typeCompetition=True, typeUserRegistration=True, name='NSW', abbreviation='NSW')
        self.region1 = Region.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Test Region', description='test desc')

        self.user1 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email1, password=self.password, homeState=self.state1)
        self.user2 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email2, password=self.password, homeState=self.state1)
        self.user3 = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email3, password=self.password, homeState=self.state2)
        self.superUser = User.objects.create_user(homeCountry=Country.objects.get(alphaCode='AUS'), adminChangelogVersionShown=User.ADMIN_CHANGELOG_CURRENT_VERSION, email=self.email_superUser, password=self.password, is_superuser=True, is_staff=True, homeState=self.state1)

        self.school1 = School.objects.create(country=Country.objects.get(alphaCode='AUS'), name='School 1', state=self.state1, region=self.region1)
        self.school2 = School.objects.create(country=Country.objects.get(alphaCode='AUS'), name='School 2', state=self.state1, region=self.region1)
        self.school3 = School.objects.create(country=Country.objects.get(alphaCode='AUS'), name='School 3', state=self.state2, region=self.region1)

        self.year = Year.objects.create(country=Country.objects.get(alphaCode='AUS'), year=2020)
        self.event = Event.objects.create(
            year=self.year,
            state=self.state1,
            name='Test event 1',
            eventType='competition',
            status='published',
            maxMembersPerTeam=5,
            entryFeeIncludesGST=True,
            competition_billingType='team',
            competition_defaultEntryFee = 50,
            startDate=(datetime.datetime.now() + datetime.timedelta(days=5)).date(),
            endDate = (datetime.datetime.now() + datetime.timedelta(days=5)).date(),
            registrationsOpenDate = (datetime.datetime.now() + datetime.timedelta(days=-10)).date(),
            registrationsCloseDate = (datetime.datetime.now() + datetime.timedelta(days=1)).date(),
            directEnquiriesTo = self.user1,
        )
        self.division1 = Division.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Division 1')
        self.division2 = Division.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Division 2')
        self.division3 = Division.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Division 3')
        self.division4 = Division.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Division 4', state=self.state2)

        self.invoiceSettings = InvoiceGlobalSettings.objects.create(country=Country.objects.get(alphaCode='AUS'),
            invoiceFromName='From Name',
            invoiceFromDetails='Test Details Text',
            invoiceFooterMessage='Test Footer Text',
        )

        self.team1 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        self.team2 = Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 2', division=self.division1)

        self.docFile = SimpleUploadedFile("doc.doc", b"file_content", content_type="application/msword")
        self.pdfFile = SimpleUploadedFile("pdf.pdf", b"file_content", content_type="application/pdf")
        self.jpegFile = SimpleUploadedFile("jpeg.jpeg", b"file_content", content_type="image/jpeg")
        self.noExtFile = SimpleUploadedFile("noext", b"file_content", content_type="image/jpeg")

        self.fileType1 = MentorEventFileType.objects.create(country=Country.objects.get(alphaCode='AUS'), name="File Type 1")

        self.availableFileType1 = EventAvailableFileType.objects.create(event=self.event, fileType=self.fileType1, uploadDeadline=(datetime.datetime.now() + datetime.timedelta(days=4)).date())

@patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
def createFile(self, mock_save):
    return MentorEventFileUpload.objects.create(eventAttendance=self.team1, fileType=self.fileType1, fileUpload=self.docFile, originalFilename="doc.doc", uploadedBy=self.user2)

class Base_Test_MentorEventFileUploadView:
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'
    
    def url(self):
        pass

    def setUp(self):
        newCommonSetUp(self)

class Test_MentorEventFileUploadView_LoginRequired(Base_Test_MentorEventFileUploadView, TestCase):
    def testNewFileGet(self):
        response = self.client.get(reverse('eventfiles:uploadFile', kwargs={'eventAttendanceID':self.team1.id}))
        self.assertEqual(response.url, f"/accounts/login/?next=/teams/{self.team1.id}/uploadFile")
        self.assertEqual(response.status_code, 302)

    def testExistingFileGet(self):
        self.uploadedFile1 = createFile(self)

        response = self.client.get(reverse('eventfiles:edit', kwargs={'uploadedFileID':self.uploadedFile1.id}))
        self.assertEqual(response.url, f"/accounts/login/?next=/eventfiles/{self.uploadedFile1.id}/edit")
        self.assertEqual(response.status_code, 302)

# Permissions

class Base_Test_MentorEventFileUploadView_Permissions(Base_Test_MentorEventFileUploadView):
    def setUp(self):
        super().setUp()
        self.login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

    def getResponse(self):
        return self.client.get(self.url())

    def testPageLoads(self):
        response = self.getResponse()
        self.assertEqual(response.status_code, 200)

    def testUsesCorrectTemplate(self):
        response = self.getResponse()
        self.assertTemplateUsed(response, 'eventfiles/uploadMentorEventFile.html')

    def testDeniedUploadDeadlinePassed(self):
        self.availableFileType1.uploadDeadline=(datetime.datetime.now() - datetime.timedelta(days=5)).date()
        self.availableFileType1.save()

        response = self.getResponse()
        self.assertEqual(response.status_code, 403)
        return response

    def testDeniedNotAdminTeam(self):
        self.team1.mentorUser = self.user2
        self.team1.save()

        response = self.getResponse()
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "You are not an administrator of this team/ attendee", status_code=403)

    def testAllowedSuperUser(self):
        self.client.logout()
        self.login = self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)

        response = self.getResponse()
        self.assertEqual(response.status_code, 200)

    def testAllowedSuperUserUploadDeadlinePassed(self):
        self.availableFileType1.uploadDeadline=(datetime.datetime.now() - datetime.timedelta(days=5)).date()
        self.availableFileType1.save()

        self.client.logout()
        self.login = self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)

        response = self.getResponse()
        self.assertEqual(response.status_code, 200)

    def testDeniedEventNotPublished(self):
        self.event.status = 'draft'
        self.event.save()

        response = self.getResponse()
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Event is not published", status_code=403)

    @patch('events.models.BaseEventAttendance.eventAttendanceType', return_value='workshopattendee')
    def testDeniedWorkshopAttendee(self, mock_eventAttendanceType):
        response = self.getResponse()
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "File upload is only supported for teams", status_code=403)

class Test_MentorEventFileUploadView_Permissions_NewFile_Get(Base_Test_MentorEventFileUploadView_Permissions, TestCase):
    def url(self):
        return reverse('eventfiles:uploadFile', kwargs={'eventAttendanceID': self.team1.id})
    
    def testDeniedUploadDeadlinePassed(self):
        response = super().testDeniedUploadDeadlinePassed()
        self.assertContains(response, "File upload not available", status_code=403)

    def test_mentor_correct_cancel_url(self):
        response = self.getResponse()
        self.assertContains(response, reverse('teams:details', kwargs = {"teamID": self.team1.id}))
    
    def test_superUser_correct_cancel_url(self):
        self.client.logout()
        self.login = self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)

        response = self.getResponse()
        self.assertContains(response, reverse('admin:teams_team_changelist') + f"?event__id__exact={str(self.team1.event.id)}")

class Test_MentorEventFileUploadView_Permissions_ExistingFile_Get(Base_Test_MentorEventFileUploadView_Permissions, TestCase):
    def setUp(self):
        super().setUp()
        self.uploadedFile1 = createFile(self)

    def url(self):
        return reverse('eventfiles:edit', kwargs={'uploadedFileID': self.uploadedFile1.id})

    def testDeniedUploadDeadlinePassed(self):
        response = super().testDeniedUploadDeadlinePassed()
        self.assertContains(response, "The upload deadline has passed for this file type for this event", status_code=403)

    def test_mentor_correct_cancel_url(self):
        response = self.getResponse()
        self.assertContains(response, reverse('teams:details', kwargs = {"teamID": self.team1.id}))
    
    def test_superUser_correct_cancel_url(self):
        self.client.logout()
        self.login = self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)

        response = self.getResponse()
        self.assertContains(response, reverse('admin:teams_team_changelist') + f"?event__id__exact={str(self.team1.event.id)}")

class Test_MentorEventFileUploadView_Permissions_NewFile_Post(Base_Test_MentorEventFileUploadView_Permissions, TestCase):
    def url(self):
        return reverse('eventfiles:uploadFile', kwargs={'eventAttendanceID': self.team1.id})

    def getResponse(self):
        return self.client.post(self.url())

    def testDeniedUploadDeadlinePassed(self):
        response = super().testDeniedUploadDeadlinePassed()
        self.assertContains(response, "File upload not available", status_code=403)

class Patched_Base_Test_MentorEventFileUploadView_Permissions(Base_Test_MentorEventFileUploadView_Permissions):
    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testPageLoads(self, mock_save, mock_size, mock_delete):
        return super().testPageLoads()

    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testUsesCorrectTemplate(self, mock_save, mock_size, mock_delete):
        return super().testUsesCorrectTemplate()

    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testAllowedSuperUser(self, mock_save, mock_size, mock_delete):
        return super().testAllowedSuperUser()

    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testAllowedSuperUserUploadDeadlinePassed(self, mock_save, mock_size, mock_delete):
        return super().testAllowedSuperUserUploadDeadlinePassed()

class Test_MentorEventFileUploadView_Permissions_ExistingFile_Post(Patched_Base_Test_MentorEventFileUploadView_Permissions, TestCase):
    def setUp(self):
        super().setUp()
        self.uploadedFile1 = createFile(self)

    def url(self):
        return reverse('eventfiles:edit', kwargs={'uploadedFileID': self.uploadedFile1.id})

    def getResponse(self):
        return self.client.post(self.url())

    def testDeniedUploadDeadlinePassed(self):
        response = super().testDeniedUploadDeadlinePassed()
        self.assertContains(response, "The upload deadline has passed for this file type for this event", status_code=403)

class Test_MentorEventFileUploadView_Permissions_ExistingFile_Delete(Patched_Base_Test_MentorEventFileUploadView_Permissions, TestCase):
    def setUp(self):
        super().setUp()
        self.uploadedFile1 = createFile(self)

    def url(self):
        return reverse('eventfiles:edit', kwargs={'uploadedFileID': self.uploadedFile1.id})

    def getResponse(self):
        return self.client.delete(self.url())

    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testPageLoads(self, mock_save, mock_size, mock_delete):
        response = self.getResponse()
        self.assertEqual(response.status_code, 204)

    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testUsesCorrectTemplate(self, mock_save, mock_size, mock_delete):
        response = self.getResponse()
        self.assertTemplateNotUsed(response, 'eventfiles/uploadMentorEventFile.html')

    def testDeniedUploadDeadlinePassed(self):
        response = super().testDeniedUploadDeadlinePassed()
        self.assertContains(response, "The upload deadline has passed for this file type for this event", status_code=403)

    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testAllowedSuperUser(self, mock_save, mock_size, mock_delete):
        self.client.logout()
        self.login = self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)

        response = self.getResponse()
        self.assertEqual(response.status_code, 204)

    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testAllowedSuperUserUploadDeadlinePassed(self, mock_save, mock_size, mock_delete):
        self.availableFileType1.uploadDeadline=(datetime.datetime.now() - datetime.timedelta(days=5)).date()
        self.availableFileType1.save()

        self.client.logout()
        self.login = self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)

        response = self.getResponse()
        self.assertEqual(response.status_code, 204)

# File upload post

class Test_MentorEventFileUploadView_NewFileUpload_Post(Base_Test_MentorEventFileUploadView, TestCase):
    def setUp(self):
        super().setUp()
        self.login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

    def url(self):
        return reverse('eventfiles:uploadFile', kwargs={'eventAttendanceID': self.team1.id})

    def getResponse(self):
        return self.client.post(self.url())

    def testErrorBlankForm(self):
        with patch('eventfiles.views.direct_s3_upload_enabled', return_value=False):
            form = MentorEventFileUploadForm({}, {}, instance=None, uploadedFile=None, eventAttendance=self.team1)

        self.assertFalse(form.is_valid())
        self.assertIn('fileUpload', form.errors)
        self.assertIn('fileType', form.errors)

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=False)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testSuccess(self, mock_save, mock_size, mock_direct_s3):
        data = {
            'fileUpload': self.docFile,
            'fileType': self.fileType1.id,
        }
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)
        response = self.client.post(self.url(), data=data)
        self.assertEqual(response.status_code, 302)

        self.assertEqual(MentorEventFileUpload.objects.count(), 1)
        self.assertEqual(MentorEventFileUpload.objects.first().uploadedBy, self.user1)
        self.assertEqual(MentorEventFileUpload.objects.first().eventAttendance.childObject(), self.team1)
        self.assertEqual(MentorEventFileUpload.objects.first().originalFilename, "doc.doc")
        self.assertEqual(response.url, reverse('teams:details', kwargs={"teamID": self.team1.id}))

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=False)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testSuccessSuperUser(self, mock_save, mock_size, mock_direct_s3):
        self.client.logout()
        self.login = self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)
        data = {
            'fileUpload': self.docFile,
            'fileType': self.fileType1.id,
        }
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)
        response = self.client.post(self.url(), data=data)
        self.assertEqual(response.status_code, 302)

        self.assertEqual(MentorEventFileUpload.objects.count(), 1)
        self.assertEqual(MentorEventFileUpload.objects.first().uploadedBy, self.superUser)
        self.assertEqual(MentorEventFileUpload.objects.first().eventAttendance.childObject(), self.team1)
        self.assertEqual(MentorEventFileUpload.objects.first().originalFilename, "doc.doc")
        self.assertEqual(response.url, reverse('admin:teams_team_changelist') + f"?event__id__exact={str(self.team1.event.id)}")

class Test_MentorEventFilePresignView_LoginRequired(Base_Test_MentorEventFileUploadView, TestCase):
    def testPresignRequiresLogin(self):
        response = self.client.post(
            reverse('eventfiles:uploadFilePresign', kwargs={'eventAttendanceID': self.team1.id}),
            data=json.dumps({'originalFilename': 'doc.doc', 'fileSize': 12, 'contentType': 'application/msword', 'fileType': self.fileType1.id}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"/accounts/login/?next=/teams/{self.team1.id}/uploadFile/presign")

class Test_MentorEventFilePresignView(Base_Test_MentorEventFileUploadView, TestCase):
    def setUp(self):
        super().setUp()
        self.login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

    def url(self):
        return reverse('eventfiles:uploadFilePresign', kwargs={'eventAttendanceID': self.team1.id})

    def validPayload(self, **overrides):
        payload = {
            'originalFilename': 'doc.doc',
            'fileSize': 12,
            'contentType': 'application/msword',
            'fileType': self.fileType1.id,
        }
        payload.update(overrides)
        return payload

    def postPresign(self, payload):
        with patch('eventfiles.views.direct_s3_upload_enabled', return_value=True):
            return self.client.post(self.url(), data=json.dumps(payload), content_type='application/json')

    @patch('eventfiles.views.generate_presigned_put_url', return_value='https://example.com/presigned')
    @patch('eventfiles.views.generate_mentor_file_s3_key', return_value='MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc')
    def testSuccess(self, mock_generate_key, mock_presign):
        response = self.postPresign(self.validPayload())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['presignedUrl'], 'https://example.com/presigned')
        self.assertEqual(response.json()['s3Key'], 'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc')
        mock_generate_key.assert_called_once_with('doc.doc')
        mock_presign.assert_called_once_with(
            'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc',
            'application/msword',
        )

    @patch('eventfiles.views.generate_presigned_put_url', return_value='https://example.com/presigned')
    @patch('eventfiles.views.generate_mentor_file_s3_key', return_value='MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc')
    def testSuccessSuperUser(self, mock_generate_key, mock_presign):
        self.client.logout()
        self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)

        response = self.postPresign(self.validPayload())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['presignedUrl'], 'https://example.com/presigned')

    @patch('eventfiles.views.generate_presigned_put_url', return_value='https://example.com/presigned')
    @patch('eventfiles.views.generate_mentor_file_s3_key', return_value='MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc')
    def testDefaultsEmptyContentType(self, mock_generate_key, mock_presign):
        response = self.postPresign(self.validPayload(contentType=''))

        self.assertEqual(response.status_code, 200)
        mock_presign.assert_called_once_with(
            'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc',
            'application/octet-stream',
        )

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=False)
    def testDisabled(self, mock_direct_s3):
        response = self.client.post(self.url(), data=json.dumps(self.validPayload()), content_type='application/json')

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.content.decode(), 'Direct S3 upload is not enabled')

    def testInvalidJson(self):
        with patch('eventfiles.views.direct_s3_upload_enabled', return_value=True):
            response = self.client.post(self.url(), data='not json', content_type='application/json')

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['errors'], ['Invalid request body'])

    def testMissingRequiredFields(self):
        response = self.postPresign({})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['errors'], ['Missing required fields'])

    def testInvalidFileSize(self):
        response = self.postPresign(self.validPayload(fileSize='abc'))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['errors'], ['Invalid file size'])

    def testRejectsInvalidExtension(self):
        self.fileType1.allowedFileTypes = 'pdf'
        self.fileType1.save()

        response = self.postPresign(self.validPayload())

        self.assertEqual(response.status_code, 400)
        self.assertIn('File not of allowed type', response.json()['errors'][0])

    def testRejectsMissingExtension(self):
        response = self.postPresign(self.validPayload(originalFilename='noext'))

        self.assertEqual(response.status_code, 400)
        self.assertIn('File must have a file extension', response.json()['errors'][0])

    def testRejectsFileTooLarge(self):
        self.fileType1.maxFilesizeMB = 1
        self.fileType1.save()

        response = self.postPresign(self.validPayload(fileSize=2 * 2**20))

        self.assertEqual(response.status_code, 400)
        self.assertIn('File must be less than', response.json()['errors'][0])

    def testUnknownFileTypeReturns404(self):
        response = self.postPresign(self.validPayload(fileType=99999))

        self.assertEqual(response.status_code, 404)

    def testFileTypeNotOnEventReturns404(self):
        other_file_type = MentorEventFileType.objects.create(country=Country.objects.get(alphaCode='AUS'), name='Other File Type')

        response = self.postPresign(self.validPayload(fileType=other_file_type.id))

        self.assertEqual(response.status_code, 404)

    def testDeniedNotAdminTeam(self):
        self.team1.mentorUser = self.user2
        self.team1.save()

        response = self.postPresign(self.validPayload())

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'You are not an administrator of this team/ attendee', status_code=403)

    def testDeniedEventNotPublished(self):
        self.event.status = 'draft'
        self.event.save()

        response = self.postPresign(self.validPayload())

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Event is not published', status_code=403)

    def testDeniedUploadDeadlinePassed(self):
        self.availableFileType1.uploadDeadline = (datetime.datetime.now() - datetime.timedelta(days=5)).date()
        self.availableFileType1.save()

        response = self.postPresign(self.validPayload())

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'File upload not available', status_code=403)

    @patch('events.models.BaseEventAttendance.eventAttendanceType', return_value='workshopattendee')
    def testDeniedWorkshopAttendee(self, mock_eventAttendanceType):
        response = self.postPresign(self.validPayload())

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'File upload is only supported for teams', status_code=403)

    @patch('eventfiles.views.generate_presigned_put_url', return_value='https://example.com/presigned')
    @patch('eventfiles.views.generate_mentor_file_s3_key', return_value='MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc')
    def testAllowedSuperUserUploadDeadlinePassed(self, mock_generate_key, mock_presign):
        self.availableFileType1.uploadDeadline = (datetime.datetime.now() - datetime.timedelta(days=5)).date()
        self.availableFileType1.save()
        self.client.logout()
        self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)

        response = self.postPresign(self.validPayload())

        self.assertEqual(response.status_code, 200)

    def testGetNotAllowed(self):
        response = self.client.get(self.url())

        self.assertEqual(response.status_code, 405)

class Test_MentorEventFileUploadView_DirectS3_Get(Base_Test_MentorEventFileUploadView, TestCase):
    def setUp(self):
        super().setUp()
        self.login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)

    def url(self):
        return reverse('eventfiles:uploadFile', kwargs={'eventAttendanceID': self.team1.id})

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    def testIncludesPresignScript(self, mock_direct_s3):
        response = self.client.get(self.url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('eventfiles:uploadFilePresign', kwargs={'eventAttendanceID': self.team1.id}))
        self.assertContains(response, 'id="uploadProgress"')
        self.assertNotContains(response, 'files larger than approximately 10MB')

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=False)
    def testShowsSizeWarningWhenDisabled(self, mock_direct_s3):
        response = self.client.get(self.url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'files larger than approximately 10MB')
        self.assertNotContains(response, reverse('eventfiles:uploadFilePresign', kwargs={'eventAttendanceID': self.team1.id}))
        self.assertNotContains(response, 'id="uploadProgress"')

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    def testExistingFileDoesNotIncludePresignScript(self, mock_direct_s3):
        uploaded_file = createFile(self)

        response = self.client.get(reverse('eventfiles:edit', kwargs={'uploadedFileID': uploaded_file.id}))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse('eventfiles:uploadFilePresign', kwargs={'eventAttendanceID': self.team1.id}))
        self.assertNotContains(response, 'id="uploadProgress"')

class Test_MentorEventFileUploadView_DirectS3_Post(Base_Test_MentorEventFileUploadView, TestCase):
    def setUp(self):
        super().setUp()
        self.login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        self.pending_key = 'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc'
        self.final_key = 'MentorFiles/MentorFile_12345678-1234-1234-1234-123456789012.doc'
        self.s3_key = self.pending_key

    def url(self):
        return reverse('eventfiles:uploadFile', kwargs={'eventAttendanceID': self.team1.id})

    def validData(self, **overrides):
        data = {
            'fileType': self.fileType1.id,
            's3Key': self.pending_key,
            'originalFilename': 'doc.doc',
        }
        data.update(overrides)
        return data

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    @patch('eventfiles.views.delete_s3_object')
    @patch('eventfiles.views.promote_pending_s3_object', return_value='MentorFiles/MentorFile_12345678-1234-1234-1234-123456789012.doc')
    @patch('eventfiles.views.verify_s3_object', return_value=12)
    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=True)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=12)
    def testSuccess(self, mock_size, mock_exists, mock_verify, mock_promote, mock_delete, mock_direct_s3):
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)
        response = self.client.post(self.url(), data=self.validData())
        self.assertEqual(response.status_code, 302)

        uploaded_file = MentorEventFileUpload.objects.first()
        self.assertEqual(uploaded_file.uploadedBy, self.user1)
        self.assertEqual(uploaded_file.eventAttendance.childObject(), self.team1)
        self.assertEqual(uploaded_file.originalFilename, 'doc.doc')
        self.assertEqual(uploaded_file.fileUpload.name, self.final_key)
        self.assertEqual(response.url, reverse('teams:details', kwargs={"teamID": self.team1.id}))
        mock_verify.assert_called_once()
        mock_promote.assert_called_once_with(self.pending_key)
        mock_delete.assert_called_once_with(self.pending_key)

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    @patch('eventfiles.views.delete_s3_object')
    @patch('eventfiles.views.promote_pending_s3_object', return_value='MentorFiles/MentorFile_12345678-1234-1234-1234-123456789012.doc')
    @patch('eventfiles.views.verify_s3_object', return_value=12)
    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=True)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=12)
    def testSuccessSuperUser(self, mock_size, mock_exists, mock_verify, mock_promote, mock_delete, mock_direct_s3):
        self.client.logout()
        self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)

        response = self.client.post(self.url(), data=self.validData())

        self.assertEqual(response.status_code, 302)
        uploaded_file = MentorEventFileUpload.objects.first()
        self.assertEqual(uploaded_file.uploadedBy, self.superUser)
        self.assertEqual(uploaded_file.fileUpload.name, self.final_key)
        self.assertEqual(response.url, reverse('admin:teams_team_changelist') + f"?event__id__exact={str(self.team1.event.id)}")

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    @patch('eventfiles.views.promote_pending_s3_object')
    def testMissingOriginalFilename(self, mock_promote, mock_direct_s3):
        response = self.client.post(self.url(), data=self.validData(originalFilename=''))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Missing required upload fields')
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)
        mock_promote.assert_not_called()

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    @patch('eventfiles.views.promote_pending_s3_object')
    def testInvalidS3Key(self, mock_promote, mock_direct_s3):
        response = self.client.post(self.url(), data=self.validData(s3Key='not-a-valid-key.doc'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid upload key')
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)
        mock_promote.assert_not_called()

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    @patch('eventfiles.views.promote_pending_s3_object')
    def testRejectsFinalKey(self, mock_promote, mock_direct_s3):
        response = self.client.post(self.url(), data=self.validData(s3Key=self.final_key))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid upload key')
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)
        mock_promote.assert_not_called()

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    @patch('eventfiles.views.promote_pending_s3_object')
    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=False)
    def testRejectsMissingS3ObjectOnPost(self, mock_exists, mock_promote, mock_direct_s3):
        response = self.client.post(self.url(), data=self.validData())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Uploaded file not found')
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)
        mock_promote.assert_not_called()

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    @patch('eventfiles.views.promote_pending_s3_object')
    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=True)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=12)
    def testRejectsInvalidExtension(self, mock_size, mock_exists, mock_promote, mock_direct_s3):
        self.fileType1.allowedFileTypes = 'pdf'
        self.fileType1.save()

        response = self.client.post(self.url(), data=self.validData())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'File not of allowed type')
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)
        mock_promote.assert_not_called()

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    @patch('eventfiles.views.promote_pending_s3_object')
    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=True)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=2 * 2**20)
    def testRejectsFileTooLarge(self, mock_size, mock_exists, mock_promote, mock_direct_s3):
        self.fileType1.maxFilesizeMB = 1
        self.fileType1.save()

        response = self.client.post(self.url(), data=self.validData())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'File must be less than')
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)
        mock_promote.assert_not_called()

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    def testFallsBackToFormWithoutS3Key(self, mock_direct_s3):
        response = self.client.post(self.url(), data={'fileType': self.fileType1.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)

    @patch('eventfiles.views.direct_s3_upload_enabled', return_value=True)
    def testDeniedNotAdminTeam(self, mock_direct_s3):
        self.team1.mentorUser = self.user2
        self.team1.save()

        response = self.client.post(self.url(), data=self.validData())

        self.assertEqual(response.status_code, 403)
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)

    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=False)
    def testRejectsMissingS3Object(self, mock_exists):
        with self.assertRaises(ValidationError) as ctx:
            verify_s3_object(self.pending_key, self.fileType1)

        self.assertIn('Uploaded file not found', str(ctx.exception))

class Test_MentorEventFileUploadView_ExistingFile_Post(Base_Test_MentorEventFileUploadView, TestCase):
    def setUp(self):
        super().setUp()
        self.login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        self.uploadedFile1 = createFile(self)

    def url(self):
        return reverse('eventfiles:edit', kwargs={'uploadedFileID': self.uploadedFile1.id})

    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testSuccess(self, mock_save, mock_size):
        data = {
            'fileUpload': self.jpegFile,
            'fileType': self.fileType1.id,
        }
        self.assertEqual(MentorEventFileUpload.objects.count(), 1)
        response = self.client.post(self.url(), data=data)
        self.assertEqual(response.status_code, 302)

        self.assertEqual(MentorEventFileUpload.objects.count(), 1)
        self.assertEqual(MentorEventFileUpload.objects.first().uploadedBy, self.user2)
        self.assertEqual(MentorEventFileUpload.objects.first().eventAttendance.childObject(), self.team1)
        self.assertEqual(MentorEventFileUpload.objects.first().originalFilename, "doc.doc")
        self.assertRedirects(response, reverse('teams:details', kwargs = {"teamID": self.team1.id}))

    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=1)
    @patch('storages.backends.s3boto3.S3Boto3Storage.save', return_value='fileName.ext')
    def testSuccessSuperUser(self, mock_save, mock_size):
        self.client.logout()
        self.login = self.client.login(request=HttpRequest(), username=self.email_superUser, password=self.password)
        data = {
            'fileUpload': self.jpegFile,
            'fileType': self.fileType1.id,
        }
        self.assertEqual(MentorEventFileUpload.objects.count(), 1)
        response = self.client.post(self.url(), data=data)
        self.assertEqual(response.status_code, 302)

        self.assertEqual(MentorEventFileUpload.objects.count(), 1)
        self.assertEqual(MentorEventFileUpload.objects.first().uploadedBy, self.user2)
        self.assertEqual(MentorEventFileUpload.objects.first().eventAttendance.childObject(), self.team1)
        self.assertEqual(MentorEventFileUpload.objects.first().originalFilename, "doc.doc")
        self.assertRedirects(response, reverse('admin:teams_team_changelist') + f"?event__id__exact={str(self.team1.event.id)}")

# File upload delete

class Test_MentorEventFileUploadView_Delete(Base_Test_MentorEventFileUploadView, TestCase):
    def setUp(self):
        super().setUp()
        self.login = self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        self.uploadedFile1 = createFile(self)

    def url(self):
        return reverse('eventfiles:edit', kwargs={'uploadedFileID': self.uploadedFile1.id})

    def getResponse(self):
        return self.client.delete(self.url())

    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    def testSuccessfulDelete(self, mock_delete):
        self.assertEqual(MentorEventFileUpload.objects.count(), 1)
        response = self.getResponse()
        self.assertEqual(response.status_code, 204)
        self.assertEqual(MentorEventFileUpload.objects.count(), 0)

    @patch('storages.backends.s3boto3.S3Boto3Storage.delete')
    def testDeniedEventAttendanceID(self, mock_delete):
        self.assertEqual(MentorEventFileUpload.objects.count(), 1)

        url = reverse('eventfiles:uploadFile', kwargs={'eventAttendanceID': self.team1.id})
        response = self.client.delete(url)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(MentorEventFileUpload.objects.count(), 1)

# Unit tests

class Test_S3Upload_Helpers(TestCase):
    def testDirectS3UploadEnabledWithTestSettings(self):
        self.assertTrue(direct_s3_upload_enabled())

    @override_settings(PRIVATE_BUCKET='PRIVATE_BUCKET')
    def testDirectS3UploadDisabledPlaceholderBucket(self):
        self.assertFalse(direct_s3_upload_enabled())

    @override_settings(AWS_ACCESS_KEY_ID='AWS_ACCESS_KEY_ID')
    def testDirectS3UploadDisabledPlaceholderAccessKey(self):
        self.assertFalse(direct_s3_upload_enabled())

    def testGetFileExtension(self):
        self.assertEqual(get_file_extension('doc.doc'), 'doc')
        self.assertEqual(get_file_extension('archive.tar.gz'), 'gz')
        self.assertEqual(get_file_extension('Photo.JPEG'), 'JPEG')
        self.assertIsNone(get_file_extension('noext'))

    def testGenerateMentorFileS3Key(self):
        key = generate_mentor_file_s3_key('my file.doc')

        self.assertTrue(MENTOR_FILE_PENDING_S3_KEY_PATTERN.match(key))
        self.assertFalse(MENTOR_FILE_S3_KEY_PATTERN.match(key))
        self.assertTrue(key.startswith('MentorFiles/pending/MentorFile_'))
        self.assertTrue(key.endswith('.doc'))

    def testGenerateMentorFileS3KeyUnique(self):
        key1 = generate_mentor_file_s3_key('file.doc')
        key2 = generate_mentor_file_s3_key('file.doc')

        self.assertNotEqual(key1, key2)

    def testGenerateMentorFileS3KeyRequiresExtension(self):
        with self.assertRaises(ValidationError) as ctx:
            generate_mentor_file_s3_key('noext')

        self.assertIn('File must have a file extension', str(ctx.exception))

    def testPendingKeyToFinalKey(self):
        pending_key = 'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc'

        self.assertEqual(
            pending_key_to_final_key(pending_key),
            'MentorFiles/MentorFile_12345678-1234-1234-1234-123456789012.doc',
        )
        self.assertTrue(MENTOR_FILE_S3_KEY_PATTERN.match(pending_key_to_final_key(pending_key)))

    def testPendingKeyToFinalKeyRejectsFinalKey(self):
        with self.assertRaises(ValidationError) as ctx:
            pending_key_to_final_key('MentorFiles/MentorFile_12345678-1234-1234-1234-123456789012.doc')

        self.assertIn('Invalid upload key', str(ctx.exception))

    @patch('eventfiles.s3_upload.boto3.client')
    def testGeneratePresignedPutUrl(self, mock_client):
        mock_s3 = mock_client.return_value
        mock_s3.generate_presigned_url.return_value = 'https://example.com/presigned'
        s3_key = 'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc'

        url = generate_presigned_put_url(s3_key, 'application/msword')

        self.assertEqual(url, 'https://example.com/presigned')
        mock_client.assert_called_once_with(
            's3',
            aws_access_key_id='testing',
            aws_secret_access_key='testing',
        )
        mock_s3.generate_presigned_url.assert_called_once_with(
            'put_object',
            Params={
                'Bucket': 'testing',
                'Key': s3_key,
                'ContentType': 'application/msword',
                'ACL': 'private',
            },
            ExpiresIn=PRESIGNED_URL_EXPIRY_SECONDS,
        )

    @patch('eventfiles.s3_upload.boto3.client')
    def testPromotePendingS3Object(self, mock_client):
        mock_s3 = mock_client.return_value
        pending_key = 'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc'
        final_key = 'MentorFiles/MentorFile_12345678-1234-1234-1234-123456789012.doc'

        self.assertEqual(promote_pending_s3_object(pending_key), final_key)
        mock_s3.copy_object.assert_called_once_with(
            Bucket='testing',
            CopySource={
                'Bucket': 'testing',
                'Key': pending_key,
            },
            Key=final_key,
            MetadataDirective='COPY',
        )

    @patch('eventfiles.s3_upload.boto3.client')
    def testPromotePendingS3ObjectCopyFailure(self, mock_client):
        mock_client.return_value.copy_object.side_effect = RuntimeError('S3 error')
        pending_key = 'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc'

        with self.assertRaises(ValidationError) as ctx:
            promote_pending_s3_object(pending_key)

        self.assertIn('Failed to save uploaded file', str(ctx.exception))

    @patch('eventfiles.s3_upload.boto3.client')
    def testDeleteS3Object(self, mock_client):
        mock_s3 = mock_client.return_value
        pending_key = 'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc'

        delete_s3_object(pending_key)

        mock_s3.delete_object.assert_called_once_with(
            Bucket='testing',
            Key=pending_key,
        )

class Test_S3Upload_ValidateUploadMetadata(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)

    def testValidNoExtensionRestrictions(self):
        try:
            validate_upload_metadata(self.fileType1, 'doc.doc', 12)
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testValidExtensionRestrictions(self):
        self.fileType1.allowedFileTypes = 'doc,pdf'
        self.fileType1.save()

        try:
            validate_upload_metadata(self.fileType1, 'doc.doc', 12)
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testValidExtensionRestrictionsDifferentCase(self):
        self.fileType1.allowedFileTypes = 'DOC,PDF'
        self.fileType1.save()

        try:
            validate_upload_metadata(self.fileType1, 'file.Doc', 12)
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testInvalidExtension(self):
        self.fileType1.allowedFileTypes = 'pdf'
        self.fileType1.save()

        with self.assertRaises(ValidationError) as ctx:
            validate_upload_metadata(self.fileType1, 'doc.doc', 12)

        self.assertIn('File not of allowed type', str(ctx.exception))

    def testMissingExtension(self):
        with self.assertRaises(ValidationError) as ctx:
            validate_upload_metadata(self.fileType1, 'noext', 12)

        self.assertIn('File must have a file extension', str(ctx.exception))

    def testFileTooLarge(self):
        self.fileType1.maxFilesizeMB = 1
        self.fileType1.save()

        with self.assertRaises(ValidationError) as ctx:
            validate_upload_metadata(self.fileType1, 'doc.doc', 2 * 2**20)

        self.assertIn('File must be less than', str(ctx.exception))

class Test_S3Upload_VerifyS3Object(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.s3_key = 'MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc'

    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=True)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=12)
    def testSuccess(self, mock_size, mock_exists):
        self.assertEqual(verify_s3_object(self.s3_key, self.fileType1), 12)

    def testInvalidKey(self):
        with self.assertRaises(ValidationError) as ctx:
            verify_s3_object('not-a-valid-key.doc', self.fileType1)

        self.assertIn('Invalid upload key', str(ctx.exception))

    def testRejectsFinalKey(self):
        with self.assertRaises(ValidationError) as ctx:
            verify_s3_object('MentorFiles/MentorFile_12345678-1234-1234-1234-123456789012.doc', self.fileType1)

        self.assertIn('Invalid upload key', str(ctx.exception))

    def testInvalidKeyPathTraversal(self):
        with self.assertRaises(ValidationError) as ctx:
            verify_s3_object('../MentorFiles/pending/MentorFile_12345678-1234-1234-1234-123456789012.doc', self.fileType1)

        self.assertIn('Invalid upload key', str(ctx.exception))

    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=False)
    def testMissingObject(self, mock_exists):
        with self.assertRaises(ValidationError) as ctx:
            verify_s3_object(self.s3_key, self.fileType1)

        self.assertIn('Uploaded file not found', str(ctx.exception))

    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=True)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=2 * 2**20)
    def testFileTooLarge(self, mock_size, mock_exists):
        self.fileType1.maxFilesizeMB = 1
        self.fileType1.save()

        with self.assertRaises(ValidationError) as ctx:
            verify_s3_object(self.s3_key, self.fileType1)

        self.assertIn('File must be less than', str(ctx.exception))

    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=True)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=12)
    def testInvalidExtension(self, mock_size, mock_exists):
        self.fileType1.allowedFileTypes = 'pdf'
        self.fileType1.save()

        with self.assertRaises(ValidationError) as ctx:
            verify_s3_object(self.s3_key, self.fileType1)

        self.assertIn('File not of allowed type', str(ctx.exception))

    @patch('storages.backends.s3boto3.S3Boto3Storage.exists', return_value=True)
    @patch('storages.backends.s3boto3.S3Boto3Storage.size', return_value=12)
    def testValidExtensionDifferentCase(self, mock_size, mock_exists):
        self.fileType1.allowedFileTypes = 'DOC,PDF'
        self.fileType1.save()

        try:
            verify_s3_object(self.s3_key, self.fileType1)
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

class Test_MentorEventFileUploadForm(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)

        self.uploadedFile1 = createFile(self)

    def testBlankFormUploadEnabled(self):
        form = MentorEventFileUploadForm(instance=None, uploadedFile=None, eventAttendance=self.team1)

        self.assertEqual(form.fields['fileUpload'].disabled, False)

    def testExistingFormUploadDisabled(self):
        form = MentorEventFileUploadForm(instance=self.uploadedFile1, uploadedFile=self.uploadedFile1, eventAttendance=self.team1)

        self.assertEqual(form.fields['fileUpload'].disabled, True)

    def testFileTypeQuerysetFiltered_uploadOpen(self):
        form = MentorEventFileUploadForm(instance=None, uploadedFile=None, eventAttendance=self.team1)

        self.assertIn(self.availableFileType1.fileType, form.fields['fileType'].queryset)

    def testFileTypeQuerysetFiltered_uploadClosed(self):
        self.availableFileType1.uploadDeadline = (datetime.datetime.now() - datetime.timedelta(days=5)).date()
        self.availableFileType1.save()

        form = MentorEventFileUploadForm(instance=None, uploadedFile=None, eventAttendance=self.team1)

        self.assertNotIn(self.availableFileType1.fileType, form.fields['fileType'].queryset)

class Test_MentorEventFileUpload_Clean(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)

    def testValidNoExtensionRestrictions(self):
        uploadedFile = MentorEventFileUpload(eventAttendance=self.team1, fileType=self.fileType1, fileUpload=self.docFile, originalFilename="doc.doc", uploadedBy=self.user2)

        try:
            uploadedFile.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testValidExtensionRestrictions(self):
        self.fileType1.allowedFileTypes = "doc,pdf"
        self.fileType1.save()

        uploadedFile = MentorEventFileUpload(eventAttendance=self.team1, fileType=self.fileType1, fileUpload=self.docFile, originalFilename="doc.doc", uploadedBy=self.user2)

        try:
            uploadedFile.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testValidExtensionRestrictions_differentCase(self):
        self.fileType1.allowedFileTypes = "DOC,PDF"
        self.fileType1.save()

        uploadedFile = MentorEventFileUpload(eventAttendance=self.team1, fileType=self.fileType1, fileUpload=self.docFile, originalFilename="doc.doc", uploadedBy=self.user2)

        try:
            uploadedFile.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testInvalidExtension(self):
        self.fileType1.allowedFileTypes = "png,jpeg"
        self.fileType1.save()

        uploadedFile = MentorEventFileUpload(eventAttendance=self.team1, fileType=self.fileType1, fileUpload=self.docFile, originalFilename="doc.doc", uploadedBy=self.user2)

        self.assertRaises(ValidationError, uploadedFile.clean)

    def testNoExtension(self):
        self.fileType1.allowedFileTypes = "png,jpeg"
        self.fileType1.save()

        uploadedFile = MentorEventFileUpload(eventAttendance=self.team1, fileType=self.fileType1, fileUpload=self.noExtFile, originalFilename="noext", uploadedBy=self.user2)

        self.assertRaises(ValidationError, uploadedFile.clean)

    @patch('eventfiles.models.MentorEventFileType.maxFilesizeBytes', return_value=5)
    def testInvalidFileSize(self, mock_size):
        uploadedFile = MentorEventFileUpload(eventAttendance=self.team1, fileType=self.fileType1, fileUpload=self.docFile, originalFilename="doc.doc", uploadedBy=self.user2)

        self.assertRaises(ValidationError, uploadedFile.clean)

class Test_MentorEventFileUpload_Methods(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
        self.uploadedFile = MentorEventFileUpload(eventAttendance=self.team1, fileType=self.fileType1, fileUpload=self.docFile, originalFilename="doc.doc", uploadedBy=self.user2)

    def testGetState(self):
        self.assertEqual(self.uploadedFile.getState(), self.state1)

    def testGetCountry(self):
        self.assertEqual(self.uploadedFile.getCountry(), self.uploadedFile.eventAttendance.event.state.country)

    def testEvent(self):
        self.assertEqual(self.uploadedFile.event(), self.event)

    def testDivision(self):
        self.assertEqual(self.uploadedFile.division(), self.division1)

    def testFilesize(self):
        self.assertEqual(self.uploadedFile.filesize(), "12\xa0bytes")

    @patch('storages.backends.s3boto3.S3Boto3Storage.url', return_value='testURL')
    def testFileURL(self, mock_URL):
        self.assertEqual(self.uploadedFile.fileURL(), "testURL")

    def testStr(self):
        self.assertEqual(str(self.uploadedFile), "doc.doc")

class Test_EventAvailableFileType_Methods(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)

    def testGetState(self):
        self.assertEqual(self.availableFileType1.getState(), self.state1)

    def testGetCountry(self):
        self.assertEqual(self.availableFileType1.getCountry(), self.availableFileType1.event.state.country)

    def testStr(self):
        self.assertEqual(str(self.availableFileType1), "Test event 1 2020 (VIC): File Type 1")

class Test_EventAvailableFileType_Clean(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)
    
    def testSuccessClean(self):
        try:
            self.availableFileType1.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testUploadDeadlineBeforeRegistrationClose(self):
        self.availableFileType1.uploadDeadline = self.event.registrationsCloseDate + datetime.timedelta(days=-1)
        self.assertRaises(ValidationError, self.availableFileType1.clean)

    def testFileTypeCountryCannotChangeWithAvailableFileType(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        self.availableFileType1.fileType.country = otherCountry
        self.assertRaises(ValidationError, self.availableFileType1.fileType.full_clean)

    def testFileTypeMustMatchEventCountry(self):
        otherCountry = Country.objects.create(name='New Zealand', alphaCode='NZL')
        otherFileType = MentorEventFileType.objects.create(country=otherCountry, name='NZ file', maxFilesizeMB=100)
        availableFileType = EventAvailableFileType(event=self.event, fileType=otherFileType, uploadDeadline=self.event.startDate)
        self.assertRaises(ValidationError, availableFileType.full_clean)

    def testUploadDeadlineAfterStartDate(self):
        self.availableFileType1.uploadDeadline = self.event.startDate + datetime.timedelta(days=1)
        self.assertRaises(ValidationError, self.availableFileType1.clean)

    def testUploadDeadlineNoRegistrationsCloseDate(self):
        self.event.registrationsCloseDate = None
        self.event.save()

        try:
            self.availableFileType1.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

    def testUploadDeadlineNoStartDate(self):
        self.event.startDate = None
        self.event.save()

        try:
            self.availableFileType1.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')

class Test_MentorEventFileType_Methods(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        newCommonSetUp(self)

    def testGetCountry(self):
        self.assertEqual(self.fileType1.getCountry(), self.fileType1.country)

    def testMaxFilesizeBytes(self):
        self.assertEqual(self.fileType1.maxFilesizeBytes(), 104857600)

    def testMxFileSizeStr(self):
        self.assertEqual(self.fileType1.maxFileSizeStr(), "100.0\xa0MB")

    def testStr(self):
        self.assertEqual(str(self.fileType1), "File Type 1")

    def testCleanValidFilesize(self):
        fileType2 = MentorEventFileType(name="File Type 2", maxFilesizeMB=500)
 
        try:
            fileType2.clean()
        except ValidationError:
            self.fail('ValidationError raised unexpectedly')


    def testCleanInvalidFilesize(self):
        fileType2 = MentorEventFileType(name="File Type 2", maxFilesizeMB=5000)

        self.assertRaises(ValidationError, fileType2.clean)
