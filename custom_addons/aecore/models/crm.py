from odoo import api, fields, models
from odoo.exceptions import UserError

from ..rules import LEAD_NEXT, can_move

# (key, Odoo's own stage to reuse, EN name, ID name). Order = sequence. Labels from AS_BUILT §6.2.
STAGES = [
    ("new", "crm.stage_lead1", "New", "Baru"),
    ("qualified", "crm.stage_lead2", "Qualified", "Layak"),
    ("survey_scheduled", None, "Survey scheduled", "Survei dijadwalkan"),
    ("surveyed", None, "Surveyed", "Sudah disurvei"),
    ("quoted", "crm.stage_lead3", "Quoted", "Sudah ditawar"),
    ("negotiation", None, "Negotiation", "Negosiasi"),
    ("won", "crm.stage_lead4", "Won", "Menang"),
]


class CrmStage(models.Model):
    _inherit = "crm.stage"

    aecore_key = fields.Char(index=True)

    @api.model
    def _aecore_setup(self):
        """Run from data/crm_data.xml on every install/upgrade. Python, not <record>, because Odoo's own
        stages are noupdate (an upgrade would skip them) and the names need EN + ID."""
        # a database created in Indonesian has English off; Odoo then writes the ID name over the EN one too,
        # and the EN names below are what the code compares against ("Disqualified")
        self.env["res.lang"]._activate_lang("en_US")
        has_id = self.env["res.lang"].search_count([("code", "=", "id_ID")])  # writing to an inactive lang crashes
        for seq, (key, xmlid, en, idn) in enumerate(STAGES, 1):
            stage = (self.search([("aecore_key", "=", key)], limit=1)
                     or (xmlid and self.env.ref(xmlid, raise_if_not_found=False))
                     or self.create({"name": en}))
            stage.with_context(lang="en_US").write({"aecore_key": key, "sequence": seq, "name": en})
            if has_id:
                stage.with_context(lang="id_ID").name = idn
        # BR-CRM-2: disqualified = Odoo's "Lost" with this reason
        reasons = self.env["crm.lost.reason"].with_context(lang="en_US")
        reason = reasons.search([("name", "=", "Disqualified")], limit=1) or reasons.create({"name": "Disqualified"})
        if has_id:
            reason.with_context(lang="id_ID").name = "Tidak layak"


class CrmLead(models.Model):
    _inherit = "crm.lead"

    partner_id = fields.Many2one(required=True)  # AC-CRM-1: client required
    contact_date = fields.Date("Contact date", required=True, default=fields.Date.context_today)  # AC-CRM-1
    survey_ids = fields.One2many("aecore.site.survey", "lead_id")
    stage_key = fields.Char(related="stage_id.aecore_key")

    @api.model_create_multi
    def create(self, vals_list):
        leads = super().create(vals_list)
        if not self.env.su and any(lead.stage_key not in (False, "new") for lead in leads):
            raise UserError(self.env._("A new lead must start in stage New."))
        return leads

    def write(self, vals):
        if "stage_id" in vals:  # BR-CRM-2 / AC-CRM-3: also blocks kanban drag-and-drop that skips steps
            new_stage = self.env["crm.stage"].browse(vals["stage_id"])
            if new_stage.is_won and not self.env.context.get("aecore_win"):  # BR-SAL-7
                raise UserError(self.env._('A lead is won only through "Win (SPK)" on its quotation.'))
            for lead in self:
                if not can_move(LEAD_NEXT, lead.stage_key, new_stage.aecore_key):
                    raise UserError(self.env._("Lead cannot move from %(old)s to %(new)s.",
                                               old=lead.stage_id.name, new=new_stage.name))
        return super().write(vals)

    def action_set_lost(self, **additional_values):
        if not additional_values.get("lost_reason_id"):
            raise UserError(self.env._("Choose a reason."))  # BR-CRM-2
        if any(lead.stage_id.is_won for lead in self):
            raise UserError(self.env._("A won lead cannot be marked lost."))
        reason = self.env["crm.lost.reason"].browse(additional_values["lost_reason_id"])
        if reason.with_context(lang="en_US").name == "Disqualified" and any(l.stage_key != "new" for l in self):
            raise UserError(self.env._("Only a new lead can be disqualified."))  # BR-CRM-2
        return super().action_set_lost(**additional_values)

    def _aecore_move(self, from_key, to_key):
        """Automatic steps (BR-CRM-3/4). sudo: a technician moves the lead without lead write access."""
        stage = self.env["crm.stage"].search([("aecore_key", "=", to_key)], limit=1)
        self.filtered(lambda lead: lead.stage_key == from_key).sudo().write({"stage_id": stage.id})
