from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    list_price = fields.Float(tracking=True)  # BR-FND-5: price changes logged in chatter (who/when/old/new)
    min_stock = fields.Float("Minimum stock", tracking=True)  # AC-INV-4, used in Phase 4

    _list_price_positive = models.Constraint("CHECK(list_price >= 0)", "Price cannot be negative.")  # BR-FND-3


class ProductProduct(models.Model):
    _inherit = "product.product"

    _default_code_uniq = models.Constraint("UNIQUE(default_code)", "Item code must be unique.")  # BR-FND-3