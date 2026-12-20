from odoo import fields, models
from odoo.exceptions import UserError


class BastWizard(models.TransientModel):
    _name = "aecore.bast.wizard"
    _description = "Record BAST"

    project_id = fields.Many2one("project.project", required=True, readonly=True)
    number = fields.Char("BAST number", required=True)
    signed_date = fields.Date("Signed on", required=True, default=fields.Date.context_today)
    scan = fields.Binary("Scan / photo (optional)")

    def action_record(self):  # US-PRJ-6 / BR-PRJ-8 / AC-PRJ-5
        self.ensure_one()
        p = self.project_id
        p._aecore_check_actor(("aecore.group_direktur",), members=True)  # direktur or an assigned technician
        if p.stage_key != "in_progress":
            raise UserError(self.env._("BAST can only be recorded while the project is in progress."))
        if self.signed_date < p.start_date:
            raise UserError(self.env._("BAST date cannot be before the start date."))
        if self.signed_date > fields.Date.context_today(self):  # DEF-006: a BAST is recorded after it is signed
            raise UserError(self.env._("BAST date cannot be later than today."))
        p.sudo().write({"bast_number": self.number.strip(), "bast_date": self.signed_date, "bast_scan": self.scan})
        p._aecore_set_stage("bast_signed")
        for user in self.env["res.users"].search([("aecore_role", "=", "keuangan")]):
            p.sudo().activity_schedule("mail.mail_activity_data_todo", user_id=user.id,
                                       summary=self.env._("Ready to invoice"))
