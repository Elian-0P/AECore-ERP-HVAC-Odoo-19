from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    # BR-FND-5: price changes logged in chatter (who/when/old/new). digits: Odoo 19 gives list_price none, so
    # the log fell back to 2 decimals ("1.600.000,00", DEF-008); whole Rupiah like the other prices (NFR-5)
    list_price = fields.Float(tracking=True, digits="Product Price")
    min_stock = fields.Float("Minimum stock", tracking=True)  # AC-INV-4
    below_min = fields.Boolean("Below minimum", compute="_compute_below_min", search="_search_below_min")

    _list_price_positive = models.Constraint("CHECK(list_price >= 0)", "Price cannot be negative.")  # BR-FND-3

    @api.depends("min_stock", "qty_available")
    def _compute_below_min(self):  # AC-INV-4: total over all warehouses
        for item in self:
            item.below_min = bool(item.min_stock) and item.qty_available < item.min_stock

    def _search_below_min(self, operator, value):
        if operator != "in":  # Odoo 19 turns = True into "in [True]" and derives "not in" itself
            return NotImplemented
        # shortcut: checks every item with a minimum in Python; fine for hundreds of items, use SQL if it grows
        ids = self.search([("min_stock", ">", 0)]).filtered("below_min").ids
        return [("id", "in" if True in value else "not in", ids)]


class ProductProduct(models.Model):
    _inherit = "product.product"

    _default_code_uniq = models.Constraint("UNIQUE(default_code)", "Item code must be unique.")  # BR-FND-3
