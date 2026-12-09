from odoo import fields, models


class Complaint(models.Model):
    _name = "aecore.complaint"
    _description = "Project complaint"
    _inherit = ["mail.thread"]
    _order = "create_date desc"

    project_id = fields.Many2one("project.project", required=True, ondelete="cascade", index=True)
    source = fields.Selection([("client", "Client"), ("third_party", "Third party"), ("internal", "Internal")],
                              required=True)  # BR-PRJ-7
    description = fields.Text("What happened", required=True)
    cause = fields.Text()
    handled_by = fields.Many2one("res.users", default=lambda self: self.env.user, readonly=True)
    state = fields.Selection([("open", "Open"), ("resolved", "Resolved")], default="open", readonly=True,
                             tracking=True)
    resolved_at = fields.Datetime(readonly=True)

    def action_resolve(self):
        self.write({"state": "resolved", "resolved_at": fields.Datetime.now()})
