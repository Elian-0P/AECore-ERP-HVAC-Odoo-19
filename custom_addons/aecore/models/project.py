from odoo import fields, models

from ..rules import SERVICE_TYPES


class Project(models.Model):
    _inherit = "project.project"

    # Filled by the Win (SPK) wizard. Phase 5 adds the deadline and overdue logic on top.
    spk_number = fields.Char(related="sale_order_id.spk_number")  # related = read as sudo, no price access needed
    service_type = fields.Selection(SERVICE_TYPES)
    target_days = fields.Integer("Target hari (kalender)", tracking=True)
