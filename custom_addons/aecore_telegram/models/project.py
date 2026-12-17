from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import format_date


class Project(models.Model):
    _inherit = "project.project"

    aecore_overdue_notified = fields.Boolean(copy=False)  # BR-INT-5: "overdue" goes out once per project

    def write(self, vals):
        old = {p.id: p.stage_id for p in self} if "stage_id" in vals else {}  # read before super() changes it
        res = super().write(vals)
        for project in self.filtered(lambda p: p.id in old and p.stage_id != old[p.id] and p._aecore_stage_is_sent()):
            self.env["aecore.telegram.message"].queue_to(
                project._aecore_pic_partners(), project._aecore_stage_text, project)  # US-INT-3
        return res

    def _aecore_stage_is_sent(self):
        return True

    def _aecore_pic_partners(self):
        """Linked contacts of this project's client company, never staff (BR-INT-3)."""
        client = self.sudo().partner_id.commercial_partner_id
        if not client:
            return self.env["res.partner"]
        return self.env["res.partner"].sudo().search([
            ("commercial_partner_id", "=", client.id), ("telegram_chat_id", "!=", False), ("user_ids", "=", False)])

    def _aecore_stage_text(self, env):
        project = self.with_env(env).sudo()
        return env._("Project %(project)s is now at stage: %(stage)s.", project=project.name, stage=project.stage_id.name)

    @api.model
    def _cron_aecore_overdue(self):
        """Daily: tell the direktur and the team once when a project in progress passes its target (AC-INT-4)."""
        projects = self.sudo().search([("stage_id.aecore_key", "=", "in_progress")])
        late = projects.filtered("is_overdue")
        # the target was moved and the project is on time again: it may be reported again later
        (projects - late).filtered("aecore_overdue_notified").aecore_overdue_notified = False
        direktur = self.env["res.users"].sudo().search([("aecore_role", "=", "direktur")])
        for project in late.filtered(lambda p: not p.aecore_overdue_notified):
            self.env["aecore.telegram.message"].queue_to(
                (direktur | project.member_ids).partner_id, project._aecore_overdue_text, project)
            project.aecore_overdue_notified = True

    def _aecore_overdue_text(self, env):
        project = self.with_env(env).sudo()
        return env._("Project %(project)s is %(days)s days late (target %(date)s).",
                     project=project.name, days=project.overdue_days,
                     date=format_date(env, project.deadline, date_format="dd MMM yyyy"))

    @api.model
    def _aecore_status_text(self, partner, spk=None):
        """/status for one linked person. Staff see what their AECore screens show (record rules, BR-INT-4);
        a client contact sees only their own company's projects (BR-INT-3). Not allowed = not found (AC-INT-5)."""
        user = partner.sudo().user_ids.filtered(lambda u: not u.share)[:1]
        if user:
            try:
                projects = self.with_user(user).search([("sale_order_id", "!=", False)])
            except AccessError:
                projects = self.browse()
        else:
            projects = self.sudo().search([("partner_id", "child_of", partner.sudo().commercial_partner_id.id),
                                           ("sale_order_id", "!=", False)])
        projects = projects.sudo()  # spk_number and stage read as sudo; the list itself was filtered above
        if spk:
            projects = projects.filtered(lambda p: (p.spk_number or "").strip().lower() == spk.strip().lower())
            if not projects:
                return self.env._("No project found for %s.", spk)
        else:
            projects = projects.filtered(lambda p: p.stage_key != "closed")[:10]
            if not projects:
                return self.env._("You have no active projects.")
        lines = [self.env._("Project status:")]
        for project in projects:
            line = f"• {project.name}: {project.stage_id.name}"
            if project.stage_key == "in_progress" and project.is_overdue:
                line += " " + self.env._("(%s days late)", project.overdue_days)
            lines.append(line)
        return "\n".join(lines)
