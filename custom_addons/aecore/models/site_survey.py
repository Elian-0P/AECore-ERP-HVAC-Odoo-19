from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date


class SiteSurvey(models.Model):
    _name = "aecore.site.survey"  # not "survey": that's Odoo's questionnaire app
    _description = "Site survey"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "state desc, schedule_date"  # open ones first (AS_BUILT §1.4)
    _rec_name = "lead_id"  # title shows the lead, not "aecore.site.survey,4"

    lead_id = fields.Many2one("crm.lead", required=True, ondelete="cascade", index=True)
    partner_id = fields.Many2one(related="lead_id.partner_id", string="Client")
    street = fields.Char(related="lead_id.partner_id.street", string="Address")
    technician_id = fields.Many2one("res.users", required=True, tracking=True,
                                    domain=[("aecore_role", "=", "teknik")])
    schedule_date = fields.Date(required=True, tracking=True)
    result = fields.Text(tracking=True)
    state = fields.Selection([("scheduled", "Scheduled"), ("done", "Done")],
                             compute="_compute_state", store=True)
    result_only = fields.Boolean(compute="_compute_result_only")  # DEF-010: the form locks what write() refuses

    def _is_result_only(self):
        user = self.env.user
        return not self.env.su and user.has_group("aecore.group_teknik") and not user.has_group("aecore.group_marketing")

    @api.depends_context("uid")
    def _compute_result_only(self):
        self.result_only = self._is_result_only()

    @api.depends("result")
    def _compute_state(self):
        for survey in self:
            survey.state = "done" if survey.result else "scheduled"

    @api.model_create_multi
    def create(self, vals_list):
        surveys = super().create(vals_list)  # after super(): the lead may come from context defaults
        for survey in surveys:
            if not survey.lead_id.active or survey.lead_id.stage_key != "qualified":  # BR-CRM-3; lost leads are archived
                raise UserError(self.env._("A survey can only be scheduled for a qualified lead."))
            survey.lead_id._aecore_move("qualified", "survey_scheduled")  # BR-CRM-3
            survey.activity_schedule("mail.mail_activity_data_todo", date_deadline=survey.schedule_date,
                                     user_id=survey.technician_id.id, summary=self.env._("Site survey"))
            survey.lead_id.message_post(body=self.env._(
                "Survey scheduled for %(date)s with %(tech)s.",
                date=format_date(self.env, survey.schedule_date, date_format="dd MMM yyyy"),  # NFR-5: 26 Nov 2026
                tech=survey.technician_id.name))
        return surveys

    def write(self, vals):
        if self._is_result_only():
            if set(vals) - {"result"}:
                raise AccessError(self.env._("Technicians can only fill in the survey result."))
        res = super().write(vals)
        if vals.get("result"):
            self.lead_id._aecore_move("survey_scheduled", "surveyed")  # BR-CRM-3
            self.activity_feedback(["mail.mail_activity_data_todo"])
            for survey in self:
                survey.lead_id.sudo().message_post(body=self.env._("Survey result: %s", survey.result))  # AC-CRM-6
        return res
