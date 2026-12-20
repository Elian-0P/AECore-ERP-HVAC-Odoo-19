from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command
from odoo.tests import Form, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestStock(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        users = cls.env["res.users"].with_context(no_reset_password=True)
        for role in ("direktur", "marketing", "gudang"):
            setattr(cls, role, users.create({"name": role, "login": f"{role}@inv.test", "aecore_role": role}))
        cls.client = cls.env["res.partner"].create({"name": "PT Stok"})
        cls.ac = cls.env["product.product"].create({
            "name": "AC Split 1 PK", "default_code": "AC-1PK-T", "is_storable": True,
            "list_price": 5_000_000, "taxes_id": False, "min_stock": 10})
        cls.wh = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)

    def validate(self, picking, qty):
        picking.move_ids.quantity = qty
        picking.button_validate()
        self.assertEqual(picking.state, "done")

    def receive(self, qty):  # US-INV-1: goods received, supplier note in Source Document
        picking = self.env["stock.picking"].with_user(self.gudang).create({
            "picking_type_id": self.wh.in_type_id.id, "origin": "SJ-001",
            "location_id": self.env.ref("stock.stock_location_suppliers").id,
            "location_dest_id": self.wh.lot_stock_id.id,
            "move_ids": [Command.create({"product_id": self.ac.id, "product_uom_qty": qty,
                                         "location_id": self.env.ref("stock.stock_location_suppliers").id,
                                         "location_dest_id": self.wh.lot_stock_id.id})]})
        picking.action_confirm()
        self.validate(picking, qty)

    def won_order(self, qty):
        """Phase 3 flow: surveyed lead -> quotation -> approve -> Win (SPK) -> delivery for gudang."""
        lead = self.env["crm.lead"].create({"name": "AC gudang", "partner_id": self.client.id})
        for key in ("qualified", "survey_scheduled", "surveyed"):
            lead.stage_id = self.env["crm.stage"].search([("aecore_key", "=", key)])
        order = self.env["sale.order"].with_user(self.marketing).create({
            "partner_id": self.client.id, "opportunity_id": lead.id,
            "order_line": [Command.create({"product_id": self.ac.id, "product_uom_qty": qty})]})
        order.with_user(self.marketing).action_submit_approval()
        order.with_user(self.direktur).action_approve()
        self.env["aecore.win.wizard"].with_user(self.marketing).create(
            {"order_id": order.id, "spk_number": f"SPK-INV-{order.id}", "target_days": 5}).action_win()
        return order

    def return_from(self, picking, qty):
        wizard = self.env["stock.return.picking"].with_user(self.gudang).with_context(
            active_id=picking.id, active_model="stock.picking").create({})
        wizard.product_return_moves.quantity = qty
        return self.env["stock.picking"].browse(wizard.action_create_returns()["res_id"])

    def test_ac_inv_1_receive_issue_return(self):
        self.receive(10)
        order = self.won_order(4)
        delivery = order.picking_ids.with_user(self.gudang)
        Form(delivery)  # gudang can open the delivery although quotations are hidden from them
        self.validate(delivery, 4)
        back = self.return_from(delivery, 1).with_user(self.gudang)
        self.validate(back, 1)
        self.assertEqual(self.ac.qty_available, 7)
        line = order.order_line.filtered(lambda l: l.product_id == self.ac)
        self.assertEqual(line.qty_delivered, 3)  # BR-PRJ-6: used = issued - returned

    def test_ac_inv_2_no_negative_stock(self):
        self.receive(7)
        delivery = self.won_order(8).picking_ids.with_user(self.gudang)
        with self.assertRaisesRegex(ValidationError, "7 available, 8 requested"):  # DEF-003: says how much
            self.validate(delivery, 8)
        self.assertEqual(self.ac.qty_available, 7)

    def test_return_not_more_than_issued(self):
        self.receive(10)
        delivery = self.won_order(4).picking_ids.with_user(self.gudang)
        self.validate(delivery, 4)
        self.validate(self.return_from(delivery, 3).with_user(self.gudang), 3)
        with self.assertRaises(UserError):
            self.return_from(delivery, 2)  # only 1 left at the project

    def test_ac_inv_4_below_minimum(self):
        self.receive(7)
        item = self.ac.product_tmpl_id
        Item = self.env["product.template"]
        self.assertTrue(item.below_min)
        self.assertIn(item, Item.search([("below_min", "=", True)]))
        item.min_stock = 5
        self.assertNotIn(item, Item.search([("below_min", "=", True)]))
        self.assertIn(item, Item.search([("below_min", "=", False)]))

    def test_adjustment_needs_reason(self):  # DEF-001: every route to an adjustment asks for a reason
        self.receive(10)
        quant = self.env["stock.quant"].search([("product_id", "=", self.ac.id), ("location_id", "=", self.wh.lot_stock_id.id)])
        quant = quant.with_user(self.gudang).with_context(inventory_mode=True)
        quant.inventory_quantity = 8
        with self.assertRaises(UserError):
            quant.action_apply_inventory()  # row "Apply" from the API, no reason
        with self.assertRaises(UserError):
            quant.inventory_quantity_auto_apply = 8  # editing on hand directly
        action = quant.action_aecore_apply_with_reason()  # what the row button now opens
        self.assertEqual(action["res_model"], "stock.inventory.adjustment.name")
        wizard = self.env["stock.inventory.adjustment.name"].with_user(self.gudang).with_context(action["context"])
        wizard.create({"inventory_adjustment_name": "Stock opname: 2 rusak"}).action_apply()
        self.assertEqual(self.ac.qty_available, 8)

    def test_done_move_is_locked(self):  # DEF-002: the server refuses edits of a finished receipt
        self.receive(10)
        move = self.env["stock.move"].search([("product_id", "=", self.ac.id), ("state", "=", "done")])
        for user in (self.gudang, self.direktur):
            with self.assertRaises(UserError):
                move.move_line_ids.with_user(user).quantity = 198
            with self.assertRaises(UserError):
                move.with_user(user).quantity = 198
        self.assertEqual(self.ac.qty_available, 10)
