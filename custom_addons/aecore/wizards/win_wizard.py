from odoo import fields, models
from odoo.exceptions import UserError

from ..rules import SERVICE_TYPES
from .numbering import peek, take


class WinWizard(models.TransientModel):
    _name = "aecore.win.wizard"
    _description = "Win quotation with SPK"

    order_id = fields.Many2one("sale.order", required=True)
    # filled in with the next number; overwrite it with the client's own SPK / PO number if there is one
    spk_number = fields.Char("SPK / PO number", required=True, default=lambda self: peek(self.env, "aecore.spk"))
    suggested = fields.Char(default=lambda self: peek(self.env, "aecore.spk"))
    target_days = fields.Integer("Target hari (kalender)", required=True)  # old label said "working days": wrong
    service_type = fields.Selection(SERVICE_TYPES, default="installation", required=True)

    def action_win(self):
        """BR-SAL-7: one transaction. Any error (e.g. duplicate SPK) rolls everything back (AC-SAL-5)."""
        self.ensure_one()
        if not 0 < self.target_days <= 3650:
            raise UserError(self.env._("Target days must be between 1 and 3650."))
        order = self.order_id
        order.spk_number = take(self.env, "aecore.spk", "sale.order", "spk_number", self.spk_number, self.suggested)
        order.with_context(aecore_win=True).action_confirm()  # creates project + delivery order
        project = self.env["project.project"].search([("sale_order_id", "=", order.id)], limit=1)
        if not project:
            raise UserError(self.env._("No project was created. Check the HVAC job line."))
        project.sudo().write({"target_days": self.target_days, "service_type": self.service_type,
                              "privacy_visibility": "followers"})  # teknik sees only projects they follow
        project.sudo()._aecore_set_name(f"{order.spk_number} · {order.partner_id.name}")  # not "UBP/Q/.. - <job line>"
        lead = order.opportunity_id
        if lead.stage_key in ("quoted", "negotiation"):
            lead.with_context(aecore_win=True).action_set_won()  # BR-SAL-7
        users = self.env["res.users"].search([("aecore_role", "in", ("direktur", "gudang"))])
        for user in users.filtered(lambda u: u.aecore_role == "direktur"):
            project.sudo().activity_schedule("mail.mail_activity_data_todo", user_id=user.id,
                                             summary=self.env._("Assign the project team"))
        for user in users.filtered(lambda u: u.aecore_role == "gudang"):  # gudang can't open followers-only projects
            for picking in order.sudo().picking_ids:
                picking.activity_schedule("mail.mail_activity_data_todo", user_id=user.id,
                                          summary=self.env._("Prepare material"))
        return {"type": "ir.actions.act_window", "res_model": "project.project", "res_id": project.id,
                "views": [(self.env.ref("aecore.project_view_form_aecore").id, "form")]}
