from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestInvoiceLink(HttpCase):
    def test_br_int_8_link_opens_without_login(self):
        partner = self.env["res.partner"].create({"name": "PT Link"})
        invoice = self.env["account.move"].create({
            "move_type": "out_invoice", "partner_id": partner.id,
            "invoice_line_ids": [(0, 0, {"name": "Jasa", "quantity": 1, "price_unit": 1000})]})
        invoice.action_post()
        url = invoice.get_portal_url(report_type="html")  # the same token the Telegram message carries
        self.assertIn("access_token=", url)
        response = self.url_open(url)  # no login
        self.assertEqual(response.status_code, 200)
        self.assertIn(invoice.name, response.text)
        response = self.url_open(f"/my/invoices/{invoice.id}?report_type=html")  # without the token
        self.assertNotIn(invoice.name, response.text)
