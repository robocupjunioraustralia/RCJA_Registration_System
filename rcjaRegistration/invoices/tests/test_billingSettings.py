from django.http import HttpRequest
from django.test import TestCase
from django.urls import reverse

from invoices.models import Invoice
from invoices.tests.tests_legacy import commonSetUp
from teams.models import Team

class TestBillingSettings(TestCase):
    email1 = 'user1@user.com'
    email2 = 'user2@user.com'
    email3 = 'user3@user.com'
    email_superUser = 'user4@user.com'
    password = 'chdj48958DJFHJGKDFNM'

    def setUp(self):
        commonSetUp(self)
        self.state1.paypalEmail = 'test@test.com'
        self.state1.save()

    def createInvoice(self, **eventValues):
        for field, value in eventValues.items():
            setattr(self.event, field, value)
        self.event.save()
        Team.objects.create(event=self.event, mentorUser=self.user1, name='Team 1', division=self.division1)
        return Invoice.objects.get(event=self.event)

    def getPage(self, name, invoice):
        self.client.login(request=HttpRequest(), username=self.email1, password=self.password)
        return self.client.get(reverse(f'invoices:{name}', kwargs={'invoiceID': invoice.id}))

    def assertTotals(self, invoice, exclTax, tax, inclTax):
        self.assertEqual(
            (invoice.invoiceAmountExclTax(), invoice.amountTax(), invoice.invoiceAmountInclTax()),
            (exclTax, tax, inclTax),
        )

    def testDecimalTaxInclusiveWithSurcharge(self):
        self.event.eventSurchargeAmount = 5
        invoice = self.createInvoice(taxPercentage=25.5)
        self.assertTotals(invoice, 43.82, 11.18, 55)

    def testDecimalTaxExclusive(self):
        invoice = self.createInvoice(taxPercentage=8.1, entryFeeIncludesGST=False)
        self.assertTotals(invoice, 50, 4.05, 54.05)

    def testNoTax(self):
        invoice = self.createInvoice(taxPercentage=0, entryFeeIncludesGST=False)
        self.assertTotals(invoice, 50, 0, 50)

        response = self.getPage('details', invoice)
        self.assertNotContains(response, 'Tax Invoice')
        self.assertNotContains(response, 'Total (ex')
        self.assertContains(response, 'All amounts in AUD')

    def testCountryChangesDontAffectExistingEvent(self):
        self.country.taxPercentage = 15
        self.country.taxName = 'VAT'
        self.country.currencyCode = 'NZD'
        self.country.save()

        invoice = self.createInvoice()

        self.assertTotals(invoice, 45.45, 4.55, 50)
        response = self.getPage('details', invoice)
        self.assertContains(response, 'Total (incl GST)')
        self.assertContains(response, 'All amounts in AUD')

    def testBankDetails(self):
        self.state1.bankDetails = 'BSB: 111222\r\n\r\nRef: a:b\nPay <b>online</b>'
        self.state1.save()

        response = self.getPage('details', self.createInvoice())

        self.assertContains(response, '<p>BSB: <strong>111222</strong></p>', html=True)
        self.assertContains(response, '<p>Ref: <strong>a:b</strong></p>', html=True)
        self.assertContains(response, '<p>Pay &lt;b&gt;online&lt;/b&gt;</p>', html=True)

    def testPaypalFeeAndSettings(self):
        self.country.paypalFeeMultiplier = '1.0275'
        self.country.paypalFeeConstant = '0.30'
        self.country.save()
        invoice = self.createInvoice()

        response = self.getPage('paypal', invoice)

        self.assertContains(response, '<input type="hidden" name="amount" value="51.68">', html=True)
        self.assertContains(response, '<input type="hidden" name="currency_code" value="AUD">', html=True)
        self.assertContains(response, '<input type="hidden" name="country" value="AU">', html=True)

    def testPaypalUnavailableWithoutCurrency(self):
        invoice = self.createInvoice(currencyCode='')
        self.assertFalse(invoice.paypalAvailable())
