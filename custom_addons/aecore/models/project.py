from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..rules import PROJECT_NEXT, SERVICE_TYPES, can_move, overdue_days
from .stock import fmt_qty

# (key, Odoo's own stage to reuse, EN name, ID name). Order = sequence. Labels from AS_BUILT §6.2.
STAGES = [
    ("created", "project.project_project_stage_0", "New", "Baru"),
    ("material_prep", "project.project_project_stage_1", "Preparing material", "Persiapan material"),
    ("in_progress", None, "In progress", "Dikerjakan"),
    ("bast_signed", None, "BAST signed", "BAST ditandatangani"),
    ("invoiced", None, "Invoiced", "Ditagih"),
    ("closed", "project.project_project_stage_2", "Closed", "Selesai"),
]


class ProjectStage(models.Model):
    _inherit = "project.project.stage"

    aecore_key = fields.Char(index=True)

    @api.model
    def _aecore_setup(self):
        """Run from data/project_data.xml on every install/upgrade, like the lead stages."""
        has_id = self.env["res.lang"].search_count([("code", "=", "id_ID")])
        for seq, (key, xmlid, en, idn) in enumerate(STAGES, 1):
            stage = (self.search([("aecore_key", "=", key)], limit=1)
                     or (xmlid and self.env.ref(xmlid, raise_if_not_found=False))
                     or self.create({"name": en}))
            stage.with_context(lang="en_US").write(
                {"aecore_key": key, "sequence": seq, "name": en, "fold": key == "closed"})
            if has_id:
                stage.with_context(lang="id_ID").name = idn
        self.search([("aecore_key", "=", False)]).active = False  # Odoo's "Cancelled" has no AECore meaning


class Project(models.Model):
    _inherit = "project.project"

    stage_key = fields.Char(related="stage_id.aecore_key")
    spk_number = fields.Char(related="sale_order_id.spk_number")  # related = read as sudo, no price access needed
    service_type = fields.Selection(SERVICE_TYPES)
    target_days = fields.Integer("Target hari (kalender)", tracking=True)
    member_ids = fields.Many2many("res.users", "aecore_project_member_rel", "project_id", "user_id",
                                  string="Technicians", domain=[("aecore_role", "=", "teknik")])
    # Odoo's own date_start is dropped when written without an end date, so AECore keeps its own start date
    start_date = fields.Date("Started on", readonly=True, copy=False, tracking=True)
    deadline = fields.Date("Target finish", compute="_compute_days")
    actual_days = fields.Integer("Days", compute="_compute_days")
    overdue_days = fields.Integer(compute="_compute_days")
    is_overdue = fields.Boolean("Overdue", compute="_compute_days", search="_search_is_overdue")
    bast_number = fields.Char("BAST number", readonly=True, copy=False, tracking=True)
    bast_date = fields.Date("BAST signed on", readonly=True, copy=False, tracking=True)
    bast_scan = fields.Binary("BAST scan", attachment=True, readonly=True, copy=False)
    complaint_ids = fields.One2many("aecore.complaint", "project_id")
    materials_html = fields.Html("Materials", compute="_compute_materials_html", sanitize=False)
    invoice_info = fields.Char("Invoice", compute="_compute_invoice_info")

    _bast_number_uniq = models.Constraint("UNIQUE(bast_number)", "This BAST number is already used.")  # BR-PRJ-8

    @api.depends("start_date", "bast_date", "target_days")
    def _compute_days(self):
        today = fields.Date.context_today(self)
        for p in self:
            end = p.bast_date or today  # BR-PRJ-2: end = BAST date once finished
            p.deadline = p.start_date and p.target_days and p.start_date + timedelta(days=p.target_days - 1)
            p.actual_days = (end - p.start_date).days + 1 if p.start_date else 0
            p.overdue_days = overdue_days(p.start_date, end, p.target_days)  # BR-PRJ-3
            p.is_overdue = p.overdue_days > 0

    def _search_is_overdue(self, operator, value):
        if operator != "in":
            return NotImplemented
        # shortcut: filters in Python; fine for a few hundred projects, switch to SQL if it grows
        ids = self.search([("start_date", "!=", False)]).filtered("is_overdue").ids
        return [("id", "in" if True in value else "not in", ids)]

    def _compute_materials_html(self):
        # AC-PRJ-7 / BR-PRJ-6: planned vs issued vs used (issued - returned), read with sudo so teknik and
        # gudang never get access to quotation prices. Material % weighted by the quotation line price.
        _ = self.env._
        for p in self:
            lines = p.sudo().sale_order_id.order_line.filtered(lambda l: l.product_id.is_storable)
            if not lines:
                p.materials_html = False
                continue
            q = lambda n: fmt_qty(self.env, n)  # "3", not "3.0"
            rows = Markup().join(
                Markup("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td class='%s'>%s</td></tr>") % (
                    l.product_id.display_name, q(l.product_uom_qty),
                    q(sum(m.quantity for m in l.move_ids if m.state == "done" and m.location_dest_usage == "customer")),
                    q(l.qty_delivered),
                    # difference = planned - used: left over is positive, over plan is negative (red)
                    "text-danger" if l.qty_delivered > l.product_uom_qty else "",
                    q(l.product_uom_qty - l.qty_delivered))
                for l in lines)
            planned = sum(l.product_uom_qty * l.price_unit for l in lines)
            used = sum(l.qty_delivered * l.price_unit for l in lines)
            over = len(lines.filtered(lambda l: l.qty_delivered > l.product_uom_qty))
            note = _("%(n)s item(s) over plan", n=over) if over else _("Within plan")
            p.materials_html = Markup(
                "<p><b>%s</b> · %s</p><table class='table table-sm'><tr><th>%s</th><th>%s</th><th>%s</th>"
                "<th>%s</th><th>%s</th></tr>%s</table>") % (
                _("%(p)s%% used", p=round(used * 100 / planned) if planned else 0), note,
                _("Item"), _("Planned"), _("Issued"), _("Used"), _("Difference"), rows)

    def _aecore_set_name(self, name):
        # project names are translatable: written once, they exist only in the writer's language (DEF-005)
        for code, _name in self.env["res.lang"].get_installed():
            self.with_context(lang=code).name = name

    @api.model
    def _aecore_sync_names(self):
        """Upgrade step: projects won before the fix show the quotation name in the other language."""
        langs = [code for code, _name in self.env["res.lang"].get_installed()]
        for p in self.with_context(active_test=False).search([("sale_order_id.spk_number", "!=", False)]):
            names = {p.with_context(lang=code).name for code in langs}
            right = [n for n in names if n.startswith(p.sale_order_id.spk_number)]
            if len(names) > 1 and right:
                p._aecore_set_name(right[0])

    def _aecore_invoices(self):
        return self.sudo().sale_order_id.invoice_ids.filtered(
            lambda m: m.move_type == "out_invoice" and m.state != "cancel")

    def _compute_invoice_info(self):
        for p in self:
            inv = p._aecore_invoices()[:1]
            paid = inv.payment_state in ("paid", "in_payment")
            p.invoice_info = inv and "%s · %s · %s" % (
                inv.name, inv.currency_id.format(inv.amount_total), self.env._("Paid") if paid else self.env._("Unpaid")) or False

    # --- writes -------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        # BR-PRJ-1: a project only comes from Won (SPK); this also closes Odoo's own Project app and Duplicate
        if not (self.env.su or self.env.context.get("aecore_win")):
            raise UserError(self.env._("A project is created only through \"Win (SPK)\" on a quotation, not by hand."))
        return super().create(vals_list)

    def write(self, vals):
        if {"member_ids", "user_id"} & set(vals) and not (
                self.env.su or self.env.user.has_group("aecore.group_direktur")):
            raise AccessError(self.env._("Only the direktur assigns the team."))  # US-PRJ-2
        if "stage_id" in vals:
            new_key = self.env["project.project.stage"].browse(vals["stage_id"]).aecore_key
            for p in self:
                p._aecore_check_stage(new_key)
        res = super().write(vals)
        if "member_ids" in vals:  # followers-only projects: members must follow to see it
            for p in self:
                p.message_subscribe(partner_ids=p.member_ids.partner_id.ids)
        if "stage_id" in vals:
            self.filtered(lambda p: p.stage_key == "in_progress" and not p.start_date).write(
                {"start_date": fields.Date.context_today(self)})  # BR-PRJ-2
        return res

    def _aecore_check_stage(self, new_key):
        self.ensure_one()
        if not can_move(PROJECT_NEXT, self.stage_key, new_key):
            raise UserError(self.env._("Project cannot move from %(old)s to %(new)s.",
                                       old=self.stage_id.name, new=self.env["project.project.stage"].search(
                                           [("aecore_key", "=", new_key)], limit=1).name))
        if new_key == self.stage_key:
            return
        if new_key == "in_progress" and not self.member_ids:
            raise UserError(self.env._("Add at least one technician to the team first."))  # BR-PRJ-4
        if new_key == "bast_signed" and not (self.bast_number and self.bast_date):
            raise UserError(self.env._("Record the BAST first."))  # BR-PRJ-8
        if new_key == "invoiced" and not self._aecore_invoices().filtered(lambda m: m.state == "posted"):
            raise UserError(self.env._("Post the invoice first."))  # BR-PRJ-9
        if new_key == "closed" and not self._aecore_invoices().filtered(
                lambda m: m.payment_state in ("paid", "in_payment")):
            raise UserError(self.env._("The invoice is not paid yet."))

    def _aecore_set_stage(self, key):
        stage = self.env["project.project.stage"].search([("aecore_key", "=", key)], limit=1)
        self.sudo().write({"stage_id": stage.id})  # the checks in write() still run

    def _aecore_check_actor(self, groups, members=False):
        """Project users only read projects (Odoo ACL), so buttons check the role here and then write as sudo."""
        user = self.env.user
        if self.env.su or any(user.has_group(g) for g in groups):
            return
        if members and user.has_group("aecore.group_teknik") and all(user in p.member_ids for p in self):
            return
        raise AccessError(self.env._("You are not allowed to do this on this project."))

    # --- buttons ------------------------------------------------------------
    def action_material_ready(self):  # AS_BUILT step 12: direktur / marketing / gudang
        self._aecore_check_actor(("aecore.group_marketing", "aecore.group_gudang"))
        self._aecore_set_stage("material_prep")

    def action_start(self):  # step 14
        self._aecore_check_actor(("aecore.group_marketing", "aecore.group_gudang"))
        self._aecore_set_stage("in_progress")

    def action_create_invoice(self):  # US-PRJ-7: keuangan (and direktur)
        self.ensure_one()
        self._aecore_check_actor(("aecore.group_keuangan", "aecore.group_direktur"))
        invoice = self.sale_order_id.sudo()._create_invoices()  # the BAST gate is in sale.order._create_invoices
        return {"type": "ir.actions.act_window", "res_model": "account.move", "res_id": invoice.id,
                "view_mode": "form"}
