from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError


class ProjectUpdate(models.Model):
    _inherit = "project.update"

    name = fields.Char(default=lambda self: self.env._("Progress report"))
    status = fields.Selection(default="on_track")  # Odoo fills it only in the form, not on create
    photo = fields.Image(max_width=1600, max_height=1600)  # resized on upload: phone photos stay small

    _progress_range = models.Constraint("CHECK(progress BETWEEN 0 AND 100)", "Progress must be 0 to 100.")  # BR-PRJ-5

    @api.model_create_multi
    def create(self, vals_list):
        updates = super().create(vals_list)
        user = self.env.user
        if not self.env.su and not user.has_group("aecore.group_direktur"):
            for update in updates:  # AC-PRJ-3: Odoo's own rule lets any author write on any project
                if user not in update.project_id.member_ids or update.user_id != user:
                    raise AccessError(self.env._("Only technicians on this project can report on it."))
        return updates

    def write(self, vals):
        self._aecore_check_author()
        return super().write(vals)

    def unlink(self):
        self._aecore_check_author()
        return super().unlink()

    def _aecore_check_author(self):  # BR-PRJ-5: the author may change their report for 24 hours
        user = self.env.user
        if self.env.su or user.has_group("aecore.group_direktur"):
            return
        limit = fields.Datetime.now() - timedelta(hours=24)
        if any(u.user_id != user or u.create_date < limit for u in self):
            raise AccessError(self.env._("You can only change your own report within 24 hours."))
