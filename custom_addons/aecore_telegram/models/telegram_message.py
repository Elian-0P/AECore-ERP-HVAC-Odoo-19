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

    @api.model
    def queue(self, chat_id, text, record=None):
        """The only way in. Never calls Telegram itself, so saving data never waits on it (BR-INT-1)."""
        if not chat_id:
            return self.browse()
        return self.sudo().create({"chat_id": chat_id, "text": text,
                                   "res_model": record and record._name, "res_id": record and record.id})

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
                    raise TelegramError("No bot token")
                self._call("sendMessage", chat_id=msg.chat_id, text=msg.text)
                msg.write({"state": "sent", "error": False})
            except Exception as e:  # network down, wrong token, chat blocked
                tries = msg.tries + 1
                msg.write({"tries": tries, "error": str(e)[:250],
                           "state": "failed" if tries >= MAX_TRIES else "queued"})
                _logger.warning("Telegram send failed for message %s: %s", msg.id, e)
