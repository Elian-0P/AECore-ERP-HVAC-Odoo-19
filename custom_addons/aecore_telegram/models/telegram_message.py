import json
import logging

import requests

from odoo import api, fields, models

_logger = logging.getLogger(__name__)
API = "https://api.telegram.org/bot{token}/{method}"
MAX_TRIES = 5


class TelegramError(Exception):
    pass


class TelegramMessage(models.Model):
    _name = "aecore.telegram.message"
    _description = "Telegram message queue"
    _order = "id desc"

    chat_id = fields.Char("Chat ID", required=True)
    text = fields.Text(required=True)
    state = fields.Selection([("queued", "Queued"), ("sent", "Sent"), ("failed", "Failed")],
                             default="queued", required=True, index=True)
    tries = fields.Integer(default=0)
    error = fields.Char()
    res_model = fields.Char("Source model")  # where the message came from, to trace it in the demo
    res_id = fields.Integer("Source record")
    reply_markup = fields.Text("Buttons")  # Telegram reply_markup as JSON, e.g. an inline keyboard

    @api.model
    def queue(self, chat_id, text, record=None, reply_markup=None):
        """The only way in. Never calls Telegram itself, so saving data never waits on it (BR-INT-1)."""
        if not chat_id:
            return self.browse()
        return self.sudo().create({"chat_id": chat_id, "text": text,
                                   "res_model": record and record._name, "res_id": record and record.id,
                                   "reply_markup": reply_markup and json.dumps(reply_markup)})

    @api.model
    def _token(self):
        return self.env["ir.config_parameter"].sudo().get_param("aecore_telegram.bot_token")

    @api.model
    def _call(self, method, **payload):
        token = self._token() or ""
        try:
            r = requests.post(API.format(token=token, method=method), json=payload, timeout=10)
            data = r.json()
        except Exception as e:
            # requests puts the URL, and so the bot token, in its error text: never store or log it
            raise TelegramError(str(e).replace(token, "***") if token else str(e)) from None
        if not data.get("ok"):
            raise TelegramError(data.get("description") or str(r.status_code))
        return data.get("result")

    @api.model
    def _cron_send(self):
        if not self._token():
            return
        # shortcut: one transaction per run, so a crash mid-batch resends that batch; fine at demo volume
        self.sudo().search([("state", "=", "queued")], limit=50, order="id")._send()

    def _send(self):
        """Send these messages now. Errors are recorded on the message, never raised (BR-INT-1)."""
        token = self._token()
        for msg in self:
            try:
                if not token:
                    raise TelegramError(self.env._("No bot token"))
                extra = {"reply_markup": json.loads(msg.reply_markup)} if msg.reply_markup else {}
                self._call("sendMessage", chat_id=msg.chat_id, text=msg.text, **extra)
                msg.write({"state": "sent", "error": False})
            except Exception as e:  # network down, wrong token, chat blocked
                tries = msg.tries + 1
                msg.write({"tries": tries, "error": str(e)[:250],
                           "state": "failed" if tries >= MAX_TRIES else "queued"})
                _logger.warning("Telegram send failed for message %s: %s", msg.id, e)

    # --- incoming messages -------------------------------------------------------------------------

    @api.model
    def _cron_poll(self):
        """Read new messages with getUpdates. Fill in the bot token in one database only: two databases
        polling the same bot would each take the other's messages."""
        if not self._token():
            return
        params = self.env["ir.config_parameter"].sudo()
        offset = int(params.get_param("aecore_telegram.update_offset") or 0)
        try:
            updates = self._call("getUpdates", offset=offset, timeout=0,
                                 allowed_updates=["message", "callback_query"])
        except TelegramError as e:
            _logger.warning("Telegram poll failed: %s", e)
            return
        for update in updates or []:
            # offset first: Telegram drops updates below it, so the same update is never handled twice
            params.set_param("aecore_telegram.update_offset", update["update_id"] + 1)
            callback = update.get("callback_query")  # a tap on a button under one of the bot's messages
            message = update.get("message") or (callback or {}).get("message") or {}
            chat = message.get("chat") or {}
            if chat.get("type") != "private":  # the bot is never used in groups: project data stays 1-to-1
                continue
            chat_id = str(chat["id"])
            if callback:
                try:
                    self._call("answerCallbackQuery", callback_query_id=callback["id"])  # stops the spinner
                except TelegramError as e:
                    _logger.warning("Telegram callback not answered: %s", e)
            try:
                with self.env.cr.savepoint():
                    if callback:
                        reply = self._handle_callback(chat_id, callback.get("data") or "")
                    else:
                        reply = self._handle_message(chat_id, message)
            except Exception:  # one bad message must not block the ones after it
                _logger.exception("Telegram update %s not handled", update["update_id"])
                continue
            if reply:
                text, markup = reply if isinstance(reply, tuple) else (reply, None)
                self.queue(chat_id, text, reply_markup=markup)._send()

    @api.model
    def _handle_callback(self, chat_id, data):
        """Return the reply to a button tap: text, (text, reply_markup) or None. aecore_billing extends this.
        The data comes from the client app, so extensions check it again like any other input."""
        return None

    @api.model
    def _partner_for_chat(self, chat_id):
        return self.env["res.partner"].sudo().search([("telegram_chat_id", "=", chat_id)], limit=1)

    @api.model
    def _handle_message(self, chat_id, message):
        """Return the reply text, or None. aecore_billing extends this for transfer proofs."""
        partner = self._partner_for_chat(chat_id)
        self = self.with_context(lang=partner.lang or self.env.company.partner_id.lang)
        command, _sep, arg = (message.get("text") or "").strip().partition(" ")
        command = command.split("@")[0].lower()  # "/status@aecore_ubp_bot" from the command menu
        if command == "/start":
            return self._link_chat(chat_id, arg.strip())
        if not partner:
            return self.env._("This Telegram account is not linked yet. Open the link from AECore to link it.")
        if command == "/status":
            return self.env["project.project"].with_context(lang=self.env.lang)._aecore_status_text(
                partner, arg.strip() or None)
        return self.env._("Hello %s. AECore sends your notifications here. Send /status to see your projects,"
                          " or /status followed by an SPK number.", partner.name)

    @api.model
    def queue_to(self, partners, render, record=None):
        """Queue one message per linked person, written in that person's language. render(env) -> text."""
        for partner in partners.sudo().filtered("telegram_chat_id"):
            env = self.with_context(lang=partner.lang or self.env.company.partner_id.lang).env
            self.queue(partner.telegram_chat_id, render(env), record)

    @api.model
    def _link_chat(self, chat_id, token):
        if not token:
            return self.env._("Open the link from AECore to link your account.")
        Partner = self.env["res.partner"].sudo()
        partner = Partner.search([("telegram_link_token", "=", token)], limit=1)
        if not partner:
            return self.env._("This link is not valid or was already used. Ask AECore for a new link.")
        # one chat belongs to one person: a phone that linked another account before is moved here
        Partner.search([("telegram_chat_id", "=", chat_id), ("id", "!=", partner.id)]).telegram_chat_id = False
        partner.write({"telegram_chat_id": chat_id, "telegram_link_token": False})  # one-time (BR-INT-2)
        return self.with_context(lang=partner.lang).env._("Linked to AECore as %s.", partner.name)
