import base64
from unittest.mock import MagicMock, patch

from odoo.tests import tagged

from odoo.addons.aecore.tests.common import AecoreCase

GET = "odoo.addons.aecore_billing.models.telegram.requests.get"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==")


@tagged("post_install", "-at_install")
class TestBilling(AecoreCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ir.config_parameter"].sudo().set_param("aecore_telegram.bot_token", "123:SECRET")
        cls.Msg = cls.env["aecore.telegram.message"]
        cls.bank = cls.env["res.partner.bank"].create({
            "partner_id": cls.env.company.partner_id.id, "acc_number": "1234567890",
            "acc_holder_name": "PT Unggul Bayu Pratama", "allow_out_payment": True,  # Odoo 19: only trusted accounts post
            "bank_id": cls.env["res.bank"].create({"name": "Bank Demo Nusantara"}).id})
        cls.pic = cls.env["res.partner"].create({"name": "Bu Rina", "parent_id": cls.client.id})
        other = cls.env["res.partner"].create({"name": "PT Lain", "is_company": True})
        cls.other_pic = cls.env["res.partner"].create({"name": "Pak Budi", "parent_id": other.id})
        cls.chat = {}
        for name in ("pic", "other_pic", "keuangan", "direktur"):
            record = getattr(cls, name)
            partner = record.partner_id if record._name == "res.users" else record
            partner.sudo().telegram_chat_id = cls.chat[name] = f"chat-{name}"
        cls.who = {v: k for k, v in cls.chat.items()}

    def setUp(self):
        super().setUp()
        self.mark = self.Msg.sudo().search([], limit=1).id or 0

    def sent(self):
        out = {}
        for msg in self.Msg.sudo().search([("id", ">", self.mark)], order="id"):
            out.setdefault(self.who.get(msg.chat_id, msg.chat_id), []).append(msg.text)
        self.mark = self.Msg.sudo().search([], limit=1).id or self.mark
        return out

    def invoice(self, bank=True):
        project = self.started()
        self.report(project, self.teknik)
        self.bast(project)
        action = project.with_user(self.keuangan).action_create_invoice()
        invoice = self.env["account.move"].with_user(self.keuangan).browse(action["res_id"])
        invoice.partner_bank_id = self.bank if bank else False
        self.sent()
        invoice.action_post()
        return project, invoice

    def proof(self, who, caption=None, content=PNG, size=None, document=False):
        file = {"file_id": "F1", "file_size": size if size is not None else len(content)}
        message = {"document": dict(file, mime_type="application/pdf")} if document else {"photo": [file]}
        if caption is not None:
            message["caption"] = caption
        with patch.object(type(self.Msg), "_call", return_value={"file_path": "photos/f.png"}), \
                patch(GET, return_value=MagicMock(content=content, raise_for_status=lambda: None)) as get:
            reply = self.Msg._handle_message(self.chat[who], message)
        return reply, get

    def test_ac_int_6_invoice_message(self):
        project, invoice = self.invoice()
        sent = self.sent()
        self.assertEqual(set(sent), {"pic"})  # the stage message "invoiced" is replaced by the invoice message
        text = sent["pic"][0]
        for part in (invoice.name, project.name, "15,000,000", "Bank Demo Nusantara", "1234567890",
                     "PT Unggul Bayu Pratama", f"/my/invoices/{invoice.id}?", "access_token=", "report_type=pdf"):
            self.assertIn(part, text)

    def test_br_int_9_no_bank_account(self):
        project, invoice = self.invoice(bank=False)
        sent = self.sent()
        self.assertNotIn("pic", sent)
        self.assertIn("Set the recipient bank account", sent["keuangan"][0])

    def test_ac_int_7_proof_attached_and_task_for_keuangan(self):
        project, invoice = self.invoice()
        self.sent()
        reply, _get = self.proof("pic", invoice.name.lower())
        self.assertIn("Proof received", reply)
        self.assertEqual(self.proofs_on(invoice).mimetype, "image/png")
        self.assertTrue(invoice.activity_ids.filtered(lambda a: a.user_id == self.keuangan
                                                      and a.summary == "Check transfer proof"))
        self.assertIn("Check transfer proof", self.sent()["keuangan"][0])
        self.assertEqual(invoice.payment_state, "not_paid")  # BR-INT-6: a proof never pays the invoice

    def test_proof_without_caption_uses_the_only_open_invoice(self):
        project, invoice = self.invoice()
        reply, _get = self.proof("pic")
        self.assertIn(invoice.name, reply)

    def test_ac_int_7_other_company_refused(self):
        project, invoice = self.invoice()
        reply, get = self.proof("other_pic", invoice.name)
        self.assertIn("not found", reply)
        get.assert_not_called()

    def test_staff_cannot_send_proof(self):
        project, invoice = self.invoice()
        reply, get = self.proof("keuangan", invoice.name)
        self.assertIn("client contacts", reply)
        get.assert_not_called()

    def test_too_large_refused_before_download(self):
        project, invoice = self.invoice()
        reply, get = self.proof("pic", invoice.name, size=11 * 1024 * 1024)
        self.assertIn("10 MB", reply)
        get.assert_not_called()

    def test_fake_type_refused(self):  # a ".pdf" that is really something else
        project, invoice = self.invoice()
        reply, _get = self.proof("pic", invoice.name, content=b"MZ\x90\x00 not a pdf", document=True)
        self.assertIn("Only JPG, PNG or PDF", reply)
        self.assertFalse(self.proofs_on(invoice))

    def test_ac_int_8_paid(self):
        project, invoice = self.invoice()
        self.sent()
        self.env["account.payment.register"].with_user(self.keuangan).with_context(
            active_model="account.move", active_ids=invoice.ids).create({})._create_payments()
        self.assertEqual(project.stage_key, "closed")
        sent = self.sent()
        self.assertEqual(set(sent), {"pic", "keuangan"})  # no extra "closed" stage message
        self.assertIn("is paid", sent["pic"][0])
        reply, _get = self.proof("pic", invoice.name)
        self.assertIn("already paid", reply)

    # --- choosing the invoice with a button (no caption, several open invoices) ---------------------

    def tap(self, who, data):
        with patch.object(type(self.Msg), "_call", return_value={"file_path": "photos/f.png"}), \
                patch(GET, return_value=MagicMock(content=PNG, raise_for_status=lambda: None)) as get:
            reply = self.Msg._handle_callback(self.chat[who], data)
        return reply, get

    def proofs_on(self, invoice):  # the transfer proofs only, not the invoice PDF stored on posting
        return self.env["ir.attachment"].sudo().search([("res_model", "=", "account.move"), ("res_id", "=", invoice.id),
                                                        ("name", "=like", "Transfer proof%")])

    def test_buttons_choose_the_invoice(self):
        _p1, first = self.invoice()
        _p2, second = self.invoice()
        reply, get = self.proof("pic")  # no caption, two open invoices
        get.assert_not_called()  # nothing is downloaded before the client chooses
        text, markup = reply
        self.assertIn("Which invoice", text)
        buttons = [row[0] for row in markup["inline_keyboard"]]
        self.assertEqual([b["callback_data"] for b in buttons], [f"proof:{first.id}", f"proof:{second.id}"])
        self.assertIn(second.name, buttons[1]["text"])
        reply, _get = self.tap("pic", f"proof:{second.id}")
        self.assertIn(second.name, reply)
        self.assertEqual(self.proofs_on(second).mimetype, "image/png")
        self.assertFalse(self.proofs_on(first))
        reply, get = self.tap("pic", f"proof:{first.id}")  # tapped again: the proof is already used
        self.assertIn("no longer active", reply)
        get.assert_not_called()

    def test_button_for_another_company_refused(self):  # callback data can be forged by a modified app
        self.invoice()
        self.invoice()
        self.proof("pic")
        other_invoice = self.env["account.move"].create({
            "move_type": "out_invoice", "partner_id": self.other_pic.parent_id.id,
            "invoice_line_ids": [(0, 0, {"name": "x", "quantity": 1, "price_unit": 10})]})
        other_invoice.action_post()
        reply, get = self.tap("pic", f"proof:{other_invoice.id}")
        self.assertIn("no longer open", reply)
        get.assert_not_called()
        self.assertFalse(self.proofs_on(other_invoice))

    def test_poll_reads_button_taps(self):
        calls = []

        def fake_call(_self, method, **payload):
            calls.append(method)
            if method == "getUpdates":
                return [{"update_id": 7, "callback_query": {
                    "id": "cb1", "data": "unknown",
                    "message": {"chat": {"id": self.chat["pic"], "type": "private"}}}}]
            return {}

        with patch.object(type(self.Msg), "_call", fake_call), \
                patch.object(type(self.Msg), "_handle_callback", return_value=("Pick", {"inline_keyboard": []})):
            self.Msg._cron_poll()
        self.assertEqual(calls[:2], ["getUpdates", "answerCallbackQuery"])
        msg = self.Msg.sudo().search([], limit=1)
        self.assertEqual((msg.chat_id, msg.text, msg.reply_markup), (self.chat["pic"], "Pick", '{"inline_keyboard": []}'))

    # --- the PDF link shows the real invoice, not a "Proforma" ----------------------------------------

    def test_official_pdf_stored_on_post(self):
        with patch.object(type(self.env["account.move.send"]), "_generate_and_send_invoices") as gen:
            _project, invoice = self.invoice()
        gen.assert_called_once()
        self.assertEqual(gen.call_args.args[0], invoice)
        self.assertEqual(gen.call_args.kwargs, {"sending_methods": []})  # no email to the client

    def test_pdf_failure_never_blocks_posting(self):
        with patch.object(type(self.env["account.move.send"]), "_generate_and_send_invoices",
                   side_effect=RuntimeError("wkhtmltopdf down")):
            _project, invoice = self.invoice()
        self.assertEqual(invoice.state, "posted")
        self.assertIn(invoice.name, self.sent()["pic"][0])
