from odoo import _, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    aecore_telegram_bot_token = fields.Char("Bot token", config_parameter="aecore_telegram.bot_token")
    aecore_telegram_bot_username = fields.Char("Bot username", config_parameter="aecore_telegram.bot_username")
    aecore_telegram_test_chat_id = fields.Char("Test chat ID", config_parameter="aecore_telegram.test_chat_id")

    def action_aecore_telegram_test(self):
        self.ensure_one()
        self.set_values()  # the button runs before Save, so store what is on screen first
        chat_id = self.aecore_telegram_test_chat_id or self.env.user.partner_id.sudo().telegram_chat_id
        msg = self.env["aecore.telegram.message"].queue(chat_id, _("AECore test: the Telegram connection works."))
        msg._send()  # only this message, now: the rest of the queue stays with the cron
        if msg.state == "sent":
            kind, text = "success", _("Sent. Check Telegram.")
        else:
            kind, text = "danger", _("Not sent: %s", msg.error or _("fill in the bot token and test chat ID"))
        return {"type": "ir.actions.client", "tag": "display_notification",
                "params": {"type": kind, "message": text, "sticky": kind == "danger"}}
