from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import formatLang


def fmt_qty(env, qty):
    """Quantity in the user's language, no decimals for whole numbers: 3 / 2,5 (not 3.0)."""
    return formatLang(env, qty, digits=0 if float(qty).is_integer() else 2)


class StockMove(models.Model):
    _inherit = "stock.move"

    def _action_done(self, *args, **kwargs):
        # BR-INV-3: refuse before moving anything, and say how much there is (the quant check only knows "not enough")
        need = defaultdict(float)
        for ml in self.move_line_ids:
            if ml.location_id.usage == "internal" and ml.product_id.is_storable and ml.quantity:
                need[ml.product_id, ml.location_id] += ml.product_uom_id._compute_quantity(
                    ml.quantity, ml.product_id.uom_id)
        for (product, loc), qty in need.items():
            have = sum(self.env["stock.quant"].sudo().search(
                [("product_id", "=", product.id), ("location_id", "=", loc.id)]).mapped("quantity"))
            if product.uom_id.compare(qty, have) > 0:
                raise ValidationError(self.env._(
                    "Not enough stock of %(item)s in %(loc)s: %(have)s available, %(need)s requested.",
                    item=product.display_name, loc=loc.display_name,
                    have=fmt_qty(self.env, have), need=fmt_qty(self.env, qty)))
        return super()._action_done(*args, **kwargs)


class StockQuant(models.Model):
    _inherit = "stock.quant"

    @api.constrains("quantity")
    def _check_not_negative(self):  # BR-INV-3 / AC-INV-2: Odoo allows negative stock by default
        for quant in self:
            if (quant.location_id.usage == "internal" and quant.product_id.is_storable
                    and quant.product_uom_id.compare(quant.quantity, 0) < 0):
                raise ValidationError(self.env._(
                    "Not enough stock of %(item)s in %(loc)s.",
                    item=quant.product_id.display_name, loc=quant.location_id.display_name))

    def _apply_inventory(self, date=None):
        # Every path that adjusts stock ends here (row Apply, header Apply, editing on hand, product form).
        # BR-INV: each adjustment carries a reason; superuser jobs (seed, module install) are exempt.
        if self and not self.env.su and not (self.env.context.get("inventory_name") or "").strip():
            raise UserError(self.env._("Write the reason for this stock adjustment first."))
        return super()._apply_inventory(date)

    def action_aecore_apply_with_reason(self):  # the row "Apply" asks for the reason, like the header button
        return {"name": self.env._("Inventory Adjustment"), "type": "ir.actions.act_window",
                "res_model": "stock.inventory.adjustment.name", "target": "new",
                "views": [(self.env.ref("stock.stock_inventory_adjustment_name_form_view").id, "form")],
                "context": dict(self.env.context, default_quant_ids=self.ids)}


class StockInventoryAdjustmentName(models.TransientModel):
    _inherit = "stock.inventory.adjustment.name"

    inventory_adjustment_name = fields.Char(default=False, required=True)  # Odoo prefills "Physical Inventory"


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    _AECORE_LOCKED = {"quantity", "product_id", "product_uom_id", "location_id", "location_dest_id", "lot_id"}

    def _aecore_check_not_done(self, done):
        if done and not self.env.su:  # the screen hides "Unlock"; this closes the API route too
            raise UserError(self.env._(
                "A finished stock move cannot be changed. Record a return or a stock adjustment instead."))

    @api.model_create_multi
    def create(self, vals_list):
        moves = self.env["stock.move"].browse({v["move_id"] for v in vals_list if v.get("move_id")})
        pickings = self.env["stock.picking"].browse({v["picking_id"] for v in vals_list if v.get("picking_id")})
        self._aecore_check_not_done("done" in moves.mapped("state") + pickings.mapped("state"))
        return super().create(vals_list)

    def write(self, vals):
        self._aecore_check_not_done(self._AECORE_LOCKED & set(vals) and "done" in self.mapped("state"))
        return super().write(vals)


class StockReturnPicking(models.TransientModel):
    _inherit = "stock.return.picking"

    def _create_return(self):
        # Odoo lets you return more than was delivered; the project can only give back what it holds
        for line in self.product_return_moves.filtered("move_id"):
            move = line.move_id
            returned = sum(move.move_dest_ids.filtered(
                lambda m: m.origin_returned_move_id == move and m.state != "cancel").mapped("product_uom_qty"))
            left = move.quantity - returned
            if move.product_uom.compare(line.quantity, left) > 0:
                raise UserError(self.env._("Cannot return more than the project holds (%(left)s).", left=left))
        return super()._create_return()
