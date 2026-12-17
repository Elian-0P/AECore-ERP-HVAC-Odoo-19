import json
import logging

import requests

from odoo import api, fields, models
from odoo.tools import formatLang
from odoo.tools.mimetypes import guess_mimetype

from odoo.addons.aecore_telegram.models.telegram_message import TelegramError

_logger = logging.getLogger(__name__)
MAX_PROOF = 10 * 1024 * 1024  # BR-INT-7 [ASSUMPTION: size]; Telegram bots can download up to 20 MB
PROOF_TYPES = {"image/jpeg": "jpg", "image/png": "png", "application/pdf": "pdf"}
MAX_BUTTONS = 10


class ResPartner(models.Model):
    _inherit = "res.partner"

    # a proof sent without a caption while several invoices are open waits here until a button is tapped
    aecore_pending_proof = fields.Char(copy=False, groups="base.group_system")


class TelegramMessage(models.Model):
    _inherit = "aecore.telegram.message"

    @api.model
    def _handle_message(self, chat_id, message):
        partner = self._partner_for_chat(chat_id)
        if partner and (message.get("photo") or message.get("document")):
            return self._with_lang(partner)._receive_proof(partner, message)
        return super()._handle_message(chat_id, message)

    @api.model
    def _handle_callback(self, chat_id, data):
        if not data.startswith("proof:"):
            return super()._handle_callback(chat_id, data)
        partner = self._partner_for_chat(chat_id)
        if not partner:
            return None
        return self._with_lang(partner)._choose_proof_invoice(partner, data.removeprefix("proof:"))

    def _with_lang(self, partner):
        return self.with_context(lang=partner.lang or self.env.company.partner_id.lang)

    @api.model
    def _open_invoices(self, partner, unpaid=True):
        """Posted invoices of this contact's own company: the only ones a client may send a proof for."""
        domain = [("move_type", "=", "out_invoice"), ("state", "=", "posted"),
                  ("commercial_partner_id", "=", partner.sudo().commercial_partner_id.id)]
        if unpaid:
            domain.append(("payment_state", "in", ("not_paid", "partial")))
        return self.env["account.move"].sudo().search(domain, order="invoice_date, id")

    @api.model
    def _receive_proof(self, partner, message):
        """BR-INT-7: only from a linked client contact, for a posted unpaid invoice of their own company;
        JPG, PNG or PDF up to 10 MB, the type read from the file itself."""
        _ = self.env._
        if partner.sudo().user_ids.filtered(lambda u: not u.share):
            return _("Transfer proofs come from client contacts. Record payments in AECore.")
        file = message["photo"][-1] if message.get("photo") else message["document"]  # last photo = largest
        if (file.get("file_size") or 0) > MAX_PROOF:  # checked before downloading or keeping it
            return _("The file is larger than 10 MB. Send a smaller photo or PDF.")
        unpaid = self._open_invoices(partner)
        caption = (message.get("caption") or "").strip()
        if caption:
            # exact match on the contact's own invoices: no "%" wildcards, another company's never matches
            invoice = self._open_invoices(partner, unpaid=False).filtered(lambda m: m.name.lower() == caption.lower())
            if not invoice:  # another company's invoice is "not found" too
                return _("Invoice %s was not found. Check the number and send the proof again.", caption)
            if invoice not in unpaid:
                return _("Invoice %s is already paid.", invoice.name)
            return self._attach_proof(partner, invoice, file)
        if len(unpaid) == 1:
            return self._attach_proof(partner, unpaid, file)  # only one open invoice: nothing to choose
        if not unpaid:
            return _("You have no unpaid invoices, so this proof was not saved.")
        # several open invoices: the client taps one instead of typing the number
        partner.sudo().aecore_pending_proof = json.dumps({"file_id": file["file_id"],
                                                          "file_size": file.get("file_size")})
        buttons = [[{"text": f"{inv.name} · {formatLang(self.env, inv.amount_residual, currency_obj=inv.currency_id)}",
                     "callback_data": f"proof:{inv.id}"}] for inv in unpaid[:MAX_BUTTONS]]
        return _("Which invoice is this proof for? Tap one:"), {"inline_keyboard": buttons}

    @api.model
    def _choose_proof_invoice(self, partner, invoice_id):
        _ = self.env._
        pending = partner.sudo().aecore_pending_proof
        if not pending:  # tapped twice, or an old button
            return _("This choice is no longer active. Send the proof again.")
        # the button data comes from the client app: check it against this contact's open invoices again
        invoice = self._open_invoices(partner).filtered(lambda m: str(m.id) == invoice_id)
        if not invoice:
            return _("This invoice is no longer open. Send the proof again with the invoice number as the caption.")
        partner.sudo().aecore_pending_proof = False
        return self._attach_proof(partner, invoice, json.loads(pending))

    @api.model
    def _attach_proof(self, partner, invoice, file):
        _ = self.env._
        try:
            content = self._download(file["file_id"])
        except TelegramError as e:
            _logger.warning("Transfer proof not downloaded: %s", e)
            return _("The file could not be downloaded. Please send it again.")
        if len(content) > MAX_PROOF:
            return _("The file is larger than 10 MB. Send a smaller photo or PDF.")
        ext = PROOF_TYPES.get(guess_mimetype(content))  # never trust the name or Telegram's mime type
        if not ext:
            return _("Only JPG, PNG or PDF files are accepted.")
        invoice._aecore_attach_proof(partner, content, ext)
        return _("Proof received for invoice %s. Our finance team will check it; you will get a message"
                 " when the payment is recorded.", invoice.name)

    @api.model
    def _download(self, file_id):
        path = self._call("getFile", file_id=file_id)["file_path"]
        token = self._token() or ""
        try:
            r = requests.get(f"https://api.telegram.org/file/bot{token}/{path}", timeout=30)
            r.raise_for_status()
        except Exception as e:  # the URL holds the token: never log it
            raise TelegramError(str(e).replace(token, "***") if token else str(e)) from None
        return r.content


class MailActivity(models.Model):
    _inherit = "mail.activity"

    @api.model
    def _aecore_telegram_models(self):
        return super()._aecore_telegram_models() + ("account.move",)  # "check transfer proof", "set bank account"
