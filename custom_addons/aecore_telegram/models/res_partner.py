import secrets

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError


class ResPartner(models.Model):
    _inherit = "res.partner"

    # Staff use their own partner (res.users inherits res.partner), so one field serves staff and PICs
    telegram_chat_id = fields.Char(copy=False, index="btree_not_null", groups="base.group_system")
    telegram_link_token = fields.Char(copy=False, index="btree_not_null", groups="base.group_system")
    telegram_linked = fields.Boolean("Telegram linked", compute="_compute_telegram", compute_sudo=True)
    telegram_invite_url = fields.Char("Telegram link", compute="_compute_telegram", compute_sudo=True,
                                      groups="aecore.group_direktur,aecore.group_marketing")

    @api.depends("telegram_chat_id", "telegram_link_token")
    def _compute_telegram(self):
        for partner in self:
            partner.telegram_linked = bool(partner.telegram_chat_id)
            partner.telegram_invite_url = partner._telegram_url() if partner.telegram_link_token else False

    def _telegram_url(self):
        bot = self.env["ir.config_parameter"].sudo().get_param("aecore_telegram.bot_username")
        if not bot:
            raise UserError(self.env._("Fill in the bot username in Settings first."))
        return f"https://t.me/{bot.lstrip('@')}?start={self.sudo().telegram_link_token}"

    def _telegram_new_token(self):
        self.ensure_one()
        self._telegram_url()  # fail before writing when the bot username is missing
        self.sudo().telegram_link_token = secrets.token_urlsafe(16)  # one-time, cleared by /start (BR-INT-2)

    def action_telegram_invite(self):
        """Contact form button: a link the direktur or marketing sends to the PIC over WhatsApp."""
        user = self.env.user
        if not (user.has_group("aecore.group_direktur") or user.has_group("aecore.group_marketing")):
            raise AccessError(self.env._("Only direktur and marketing can create Telegram links for contacts."))
        self._telegram_new_token()
        return True


class ResUsers(models.Model):
    _inherit = "res.users"

    def action_telegram_link(self):
        """Own profile button: opens Telegram with a one-time link; pressing Start links this account."""
        self.ensure_one()
        if self != self.env.user:
            raise AccessError(self.env._("You can only link your own Telegram account."))
        partner = self.partner_id
        partner._telegram_new_token()
        return {"type": "ir.actions.act_url", "target": "new", "url": partner._telegram_url()}

    def action_telegram_unlink(self):
        self.ensure_one()
        if self != self.env.user:
            raise AccessError(self.env._("You can only unlink your own Telegram account."))
        self.partner_id.sudo().write({"telegram_chat_id": False, "telegram_link_token": False})
        return True
