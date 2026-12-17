from odoo import api, models
from odoo.tools import format_date

# Where AECore schedules its tasks (US-INT-1): survey -> teknik, quotation approval -> direktur,
# SPK won -> direktur (project team) and gudang (delivery), BAST -> keuangan (project)
AECORE_MODELS = ("aecore.site.survey", "sale.order", "project.project", "stock.picking")


class MailActivity(models.Model):
    _inherit = "mail.activity"

    @api.model_create_multi
    def create(self, vals_list):
        activities = super().create(vals_list)
        Msg = self.env["aecore.telegram.message"]
        for act in activities.sudo().filtered(lambda a: a.res_model in self._aecore_telegram_models() and a.user_id):
            Msg.queue_to(act.user_id.partner_id, act._aecore_telegram_text, self.env[act.res_model].browse(act.res_id))
        return activities

    @api.model
    def _aecore_telegram_models(self):
        return AECORE_MODELS

    def _aecore_telegram_text(self, env):
        act = self.with_env(env)
        base = env["ir.config_parameter"].sudo().get_param("web.base.url")
        return env._("New task: %(task)s\n%(record)s\nDue: %(date)s\n%(url)s",
                     task=act.summary or act.activity_type_id.name, record=act.res_name,
                     date=format_date(env, act.date_deadline, date_format="dd MMM yyyy"),  # NFR-5: 17 Des 2026
                     url=f"{base}/mail/view?model={act.res_model}&res_id={act.res_id}")
