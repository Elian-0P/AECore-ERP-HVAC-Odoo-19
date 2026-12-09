from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Command

APPROVAL_FIELDS = {"approval_state", "approved_by", "approved_at"}
LOCKED_LINE_FIELDS = {"product_id", "product_uom_qty", "price_unit", "discount"}
QUOTABLE_LEAD_KEYS = ("surveyed", "quoted", "negotiation")


class SaleOrder(models.Model):
    _inherit = "sale.order"

    approval_state = fields.Selection(
        [("none", "Not submitted"), ("pending", "Waiting approval"), ("approved", "Approved")],
        default="none", required=True, copy=False, readonly=True, tracking=True)
    approved_by = fields.Many2one("res.users", copy=False, readonly=True)
    approved_at = fields.Datetime(copy=False, readonly=True)
    root_id = fields.Many2one("sale.order", copy=False, index=True, readonly=True)  # v1 of this quotation
    version = fields.Integer(default=1, copy=False, readonly=True)
    is_latest = fields.Boolean(compute="_compute_is_latest")
    spk_number = fields.Char("SPK / PO number", copy=False, readonly=True, tracking=True)
    lost_reason = fields.Text(copy=False)

    _spk_number_uniq = models.Constraint("UNIQUE(spk_number)", "This SPK number is already used.")  # BR-SAL-8

    @api.depends("name", "version")
    def _compute_display_name(self):
        for order in self:  # BR-SAL-3: versions share the number, e.g. "UBP/Q/2026/0007 v2"
            order.display_name = f"{order.name} v{order.version}"

    def _compute_is_latest(self):
        for order in self:
            if not order._origin.id:
                order.is_latest = True
                continue
            root = order.root_id or order._origin
            order.is_latest = not self.search_count([
                ("id", "!=", order._origin.id), ("version", ">", order.version),
                "|", ("root_id", "=", root.id), ("id", "=", root.id)])

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:  # BR-CRM-4 (old app: server-only check)
            lead = self.env["crm.lead"].browse(vals.get("opportunity_id"))
            if lead and lead.stage_key not in QUOTABLE_LEAD_KEYS:
                raise UserError(self.env._("Create a quotation only after the survey."))
            if not self.env.su and (vals.get("approval_state", "none") != "none" or {"approved_by", "approved_at"} & set(vals)):
                raise AccessError(self.env._("Use the approval buttons."))  # BR-SAL-6
        orders = super().create(vals_list)
        orders.opportunity_id._aecore_move("surveyed", "quoted")  # BR-CRM-4
        for order in orders.filtered("opportunity_id"):  # AC-CRM-6: the lead's history lists its quotations
            order.opportunity_id.sudo().message_post(body=self.env._("Quotation %s created.", order.display_name))
        return orders

    def write(self, vals):  # BR-SAL-6: approval only through the buttons, which write with sudo
        if APPROVAL_FIELDS & set(vals) and not self.env.su:
            raise AccessError(self.env._("Use the approval buttons."))
        return super().write(vals)

    # --- checks -------------------------------------------------------------
    def _aecore_check_editable(self):
        for order in self.filtered(lambda o: o.state in ("draft", "sent")):
            if order.approval_state != "none" or not order.is_latest:
                raise UserError(self.env._("This quotation is locked. Create a new version to change it."))

    def _get_order_lines_to_report(self):  # AC-SAL-7: the job line only makes the project; the client doesn't see it
        job = self.env.ref("aecore.product_hvac_job").product_variant_id
        return super()._get_order_lines_to_report().filtered(lambda line: line.product_id != job)

    def _aecore_require_approved(self):
        for order in self:
            if order.approval_state != "approved" or not order.is_latest:
                raise UserError(self.env._("Only the latest approved version can be sent or won."))

    # --- buttons ------------------------------------------------------------
    def action_submit_approval(self):
        job = self.env.ref("aecore.product_hvac_job").product_variant_id
        for order in self:
            if not order.order_line.filtered(lambda l: not l.display_type):
                raise UserError(self.env._("Add at least one line first."))  # BR-SAL-5
            if not order.is_latest:
                raise UserError(self.env._("Only the latest version can be submitted."))
            if job not in order.order_line.product_id:  # creates the project on win; marketing needn't add it
                order.order_line = [Command.create({"product_id": job.id, "product_uom_qty": 1})]
        self.sudo().write({"approval_state": "pending"})
        for user in self.env["res.users"].search([("aecore_role", "=", "direktur")]):
            for order in self:
                order.activity_schedule("mail.mail_activity_data_todo", user_id=user.id,
                                        summary=self.env._("Approve quotation"))

    def action_approve(self):
        if not self.env.user.has_group("aecore.group_direktur"):
            raise AccessError(self.env._("Only the direktur can approve."))  # BR-SAL-6, AC-SAL-4
        for order in self:
            if order.approval_state != "pending" or not order.is_latest:
                raise UserError(self.env._("Nothing to approve."))
        self.sudo().write({"approval_state": "approved", "approved_by": self.env.uid,
                    "approved_at": fields.Datetime.now()})
        self.activity_feedback(["mail.mail_activity_data_todo"])

    def action_send_back(self):
        if not self.env.user.has_group("aecore.group_direktur"):
            raise AccessError(self.env._("Only the direktur can send back."))
        pending = self.filtered(lambda o: o.approval_state == "pending")
        pending.sudo().write({"approval_state": "none"})
        pending.activity_unlink(["mail.mail_activity_data_todo"])

    def action_new_version(self):  # US-SAL-2: keeps old versions unchanged
        self.ensure_one()
        if not self.is_latest or self.state not in ("draft", "sent"):
            raise UserError(self.env._("Only the latest open quotation can get a new version."))
        if self.approval_state == "pending":  # old app left it "waiting" on the direktur's list forever
            self.activity_unlink(["mail.mail_activity_data_todo"])
            self.sudo().write({"approval_state": "none"})
        root = self.root_id or self
        new = self.copy({"root_id": root.id, "version": self.version + 1, "name": root.name})
        return {"type": "ir.actions.act_window", "res_model": "sale.order", "res_id": new.id, "view_mode": "form"}

    # --- native actions, gated ------------------------------------------------
    def action_quotation_send(self):
        self._aecore_require_approved()
        return super().action_quotation_send()

    def action_quotation_sent(self):
        self._aecore_require_approved()
        return super().action_quotation_sent()

    def action_confirm(self):
        if not self.env.context.get("aecore_win"):
            raise UserError(self.env._('Use "Win (SPK)" to confirm a quotation.'))  # BR-SAL-7
        self._aecore_require_approved()
        return super().action_confirm()

    def _create_invoices(self, *args, **kwargs):
        projects = self.env["project.project"].sudo().search([("sale_order_id", "in", self.ids)])
        if any(p.stage_key != "bast_signed" for p in projects):
            raise UserError(self.env._("Record the BAST before invoicing."))  # BR-PRJ-9 / AC-PRJ-6
        return super()._create_invoices(*args, **kwargs)

    def _action_cancel(self):
        if any(not order.lost_reason for order in self):
            raise UserError(self.env._("Fill in the lost reason first."))  # US-SAL-6
        return super()._action_cancel()
    # The "no invoice before BAST" gate (BR-PRJ-9) needs project stages: it comes in Phase 5.


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.order_id._aecore_check_editable()  # BR-SAL-4
        return lines

    def write(self, vals):
        if LOCKED_LINE_FIELDS & set(vals):
            self.order_id._aecore_check_editable()
        return super().write(vals)

    def unlink(self):
        self.order_id._aecore_check_editable()
        return super().unlink()
