import logging

from odoo import fields, models
from odoo.tools import format_date, formatLang

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = "account.move"

    def _aecore_billing_project(self):
        # a search, not line_ids.sale_line_ids: keuangan cannot read quotations (same as aecore's _aecore_projects)
        orders = self.env["sale.order.line"].sudo().search([("invoice_lines.move_id", "in", self.ids)]).order_id
        return self.env["project.project"].sudo().search([("sale_order_id", "in", orders.ids)], limit=1)

    def _aecore_keuangan(self):
        return self.env["res.users"].sudo().search([("aecore_role", "=", "keuangan")])

    def action_post(self):
        res = super().action_post()
        for move in self.filtered(lambda m: m.move_type == "out_invoice"):
            project = move._aecore_billing_project()
            if project:
                move._aecore_send_invoice(project)
        return res

    def _aecore_send_invoice(self, project):
        """US-INT-5: invoice number, amount, due date, transfer instructions and a PDF link to the client contact."""
        move = self.sudo()
        if not move.partner_bank_id:  # BR-INT-9: never send transfer instructions without an account
            for user in self._aecore_keuangan():
                move.activity_schedule("mail.mail_activity_data_todo", user_id=user.id, summary=self.env._(
                    "Set the recipient bank account, reset to draft and post again to send this invoice to the client"))
            return
        move._aecore_official_pdf()
        # access-token link: opens without a login, for this one document only (BR-INT-8)
        url = move.get_base_url() + move.get_portal_url(report_type="pdf", download=True)
        self.env["aecore.telegram.message"].queue_to(
            project._aecore_pic_partners(), lambda env: move._aecore_invoice_text(env, project, url), move)

    def _aecore_official_pdf(self):
        """The portal link serves the stored invoice PDF; without one, Odoo prints a "Proforma" copy instead.
        Store it now, as "Send & Print" would, but without sending an email."""
        if self.invoice_pdf_report_id:
            return
        try:
            with self.env.cr.savepoint():
                self.env["account.move.send"].sudo()._generate_and_send_invoices(self, sending_methods=[])
        except Exception:  # the PDF must never block posting: the client then gets the proforma copy
            _logger.warning("Invoice PDF for %s not stored; the client link shows a proforma", self.name,
                            exc_info=True)

    def _aecore_invoice_text(self, env, project, url):
        move = self.with_env(env).sudo()
        bank = move.partner_bank_id
        return env._(
            "Invoice %(number)s for project %(project)s\n"
            "Total: %(amount)s\n"
            "Due: %(due)s\n\n"
            "Please transfer to:\n%(bank)s\nAccount number: %(account)s\nAccount holder: %(holder)s\n\n"
            "Invoice PDF: %(url)s\n\n"
            "After paying, send a photo or PDF of the transfer proof here with %(number)s as the caption.",
            number=move.name, project=project.name,
            amount=formatLang(env, move.amount_total, currency_obj=move.currency_id),
            due=format_date(env, move.invoice_date_due, date_format="dd MMM yyyy"),
            bank=bank.bank_id.name or "-", account=bank.acc_number,
            holder=bank.acc_holder_name or bank.partner_id.name, url=url)

    def _invoice_paid_hook(self):
        res = super()._invoice_paid_hook()  # aecore closes the project here
        for move in self.sudo().filtered(lambda m: m.move_type == "out_invoice"):
            project = move._aecore_billing_project()
            if project:  # US-INT-7, AC-INT-8: the client contact and keuangan
                self.env["aecore.telegram.message"].queue_to(
                    project._aecore_pic_partners() | self._aecore_keuangan().partner_id,
                    lambda env, move=move, project=project: env._(
                        "Invoice %(number)s is paid. Project %(project)s is complete. Thank you.",
                        number=move.name, project=project.name), move)
        return res

    def _aecore_attach_proof(self, partner, content, ext):
        """US-INT-6: the proof goes on the invoice and keuangan gets a task. It never pays the invoice (BR-INT-6)."""
        move = self.sudo()
        name = f"{self.env._('Transfer proof')} {move.name.replace('/', '-')} {fields.Date.context_today(self)}.{ext}"
        attachment = self.env["ir.attachment"].sudo().create(
            {"name": name, "raw": content, "res_model": "account.move", "res_id": move.id})
        move.message_post(body=self.env._(
            "Transfer proof sent by %s over Telegram. Check it against the bank statement, then record the payment.",
            partner.name), attachment_ids=attachment.ids)
        for user in self._aecore_keuangan():
            move.activity_schedule("mail.mail_activity_data_todo", user_id=user.id,
                                   summary=self.env._("Check transfer proof"))


class Project(models.Model):
    _inherit = "project.project"

    def _aecore_stage_is_sent(self):
        # the client gets the invoice and the "paid" message instead of these two stage messages
        return super()._aecore_stage_is_sent() and self.stage_key not in ("invoiced", "closed")
