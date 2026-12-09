from odoo import models


class AccountMove(models.Model):
    _inherit = "account.move"

    def _aecore_projects(self, from_key):
        # a search, not line_ids.sale_line_ids: that read is filtered by the keuangan user's (hidden) sales access
        orders = self.env["sale.order.line"].sudo().search([("invoice_lines.move_id", "in", self.ids)]).order_id
        return self.env["project.project"].sudo().search(
            [("sale_order_id", "in", orders.ids), ("stage_id.aecore_key", "=", from_key)])

    def action_post(self):  # BR-PRJ-9: posting the invoice moves the project to invoiced
        res = super().action_post()
        self.filtered(lambda m: m.move_type == "out_invoice")._aecore_projects("bast_signed")._aecore_set_stage("invoiced")
        return res

    def _invoice_paid_hook(self):  # paid -> closed
        # sudo: Odoo's sale hook posts "Invoice paid" on the quotation, which keuangan may not read
        res = super(AccountMove, self.sudo())._invoice_paid_hook()
        self._aecore_projects("invoiced")._aecore_set_stage("closed")
        return res
