from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command

ROLES = [
    ("direktur", "Direktur"),
    ("marketing", "Marketing"),
    ("gudang", "Gudang"),
    ("teknik", "Teknik"),
    ("keuangan", "Keuangan"),
]

# Odoo groups each role gets. Command.set replaces all groups, so a role change never leaves old rights behind.
ROLE_GROUPS = {
    "direktur": ["aecore.group_direktur", "base.group_system", "sales_team.group_sale_manager",
                 "project.group_project_manager", "stock.group_stock_manager", "account.group_account_manager"],
    "marketing": ["aecore.group_marketing", "sales_team.group_sale_salesman_all_leads", "project.group_project_user"],
    "gudang": ["aecore.group_gudang", "stock.group_stock_user"],
    "teknik": ["aecore.group_teknik", "project.group_project_user"],
    "keuangan": ["aecore.group_keuangan", "account.group_account_invoice"],
}


class ResUsers(models.Model):
    _inherit = "res.users"

    aecore_role = fields.Selection(ROLES, string="AECore role")

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        users.filtered("aecore_role")._aecore_sync_role()
        return users

    def write(self, vals):
        # the direktur must not lock themself out
        if vals.get("aecore_role", "direktur") != "direktur" and self.env.user in self:
            raise UserError(self.env._("You cannot remove your own direktur role."))
        res = super().write(vals)
        if "aecore_role" in vals:
            self.filtered("aecore_role")._aecore_sync_role()
        return res

    def _aecore_sync_role(self):
        for user in self:
            groups = self.env.ref("base.group_user")
            for xmlid in ROLE_GROUPS[user.aecore_role]:
                groups |= self.env.ref(xmlid)
            user.sudo().write({"group_ids": [Command.set(groups.ids)]})