from odoo import api, models
from odoo.exceptions import UserError, ValidationError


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
