from datetime import date

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged("post_install", "-at_install")
class TestSales(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        users = cls.env["res.users"].with_context(no_reset_password=True)
        for role in ("direktur", "marketing", "gudang", "teknik", "keuangan"):
            setattr(cls, role, users.create({"name": role, "login": f"{role}@sal.test", "aecore_role": role}))
        cls.client = cls.env["res.partner"].create({"name": "PT Demo", "is_company": True})
        # taxes_id cleared: a localisation would otherwise add PPN by default
        product = lambda name, code, price: cls.env["product.product"].create({
            "name": name, "default_code": code, "list_price": price, "is_storable": True, "taxes_id": False})
        cls.ac = product("AC Split 2PK", "AC-2PK-T", 7_500_000)
        cls.pipe = product("Pipa 3/8", "PP-38-T", 1_250_000)
        cls.job = cls.env.ref("aecore.product_hvac_job").product_variant_id

    def make_order(self, lead=None):
        return self.env["sale.order"].with_user(self.marketing).create({
            "partner_id": self.client.id,
            "opportunity_id": lead and lead.id,
            "order_line": [(0, 0, {"product_id": self.ac.id, "product_uom_qty": 2}),
                           (0, 0, {"product_id": self.pipe.id, "product_uom_qty": 3})]})

    def approved_order(self, lead=None):
        order = self.make_order(lead)
        order.with_user(self.marketing).action_submit_approval()
        order.with_user(self.direktur).action_approve()
        return order

    def win(self, order, spk="SPK-001"):
        wizard = self.env["aecore.win.wizard"].with_user(self.marketing).create(
            {"order_id": order.id, "spk_number": spk, "target_days": 10})
        return self.env["project.project"].browse(wizard.action_win()["res_id"])

    def surveyed_lead(self):
        lead = self.env["crm.lead"].create({"name": "AC kantor", "partner_id": self.client.id})
        stage = lambda key: self.env["crm.stage"].search([("aecore_key", "=", key)])
        for key in ("qualified", "survey_scheduled", "surveyed"):
            lead.stage_id = stage(key)
        return lead

    def test_sal1_total(self):
        self.assertEqual(self.make_order().amount_total, 18_750_000)

    def test_br_sal_3_number_with_year(self):
        order = self.make_order()
        self.assertTrue(order.name.startswith(f"UBP/Q/{date.today().year}/"), order.name)
        self.assertEqual(order.display_name, f"{order.name} v1")

    def test_spk_number_filled_in_and_increments(self):
        wizard = lambda: self.env["aecore.win.wizard"].with_user(self.marketing).create(
            {"order_id": self.approved_order().id, "target_days": 10})
        first = wizard()
        shown = first.spk_number
        self.assertTrue(shown.startswith(f"SPK/{date.today().year}/"), shown)
        first.action_win()
        self.assertEqual(first.order_id.spk_number, shown)
        second = wizard()
        second.action_win()
        number = lambda spk: int(spk.rsplit("/", 1)[1])
        self.assertEqual(number(second.order_id.spk_number), number(shown) + 1)

    def test_spk_number_can_be_overwritten(self):  # e.g. the client's own PO number
        wizard = self.env["aecore.win.wizard"].with_user(self.marketing).create(
            {"order_id": self.approved_order().id, "target_days": 10})
        wizard.spk_number = " PO-RSMT/0099 "
        wizard.action_win()
        self.assertEqual(wizard.order_id.spk_number, "PO-RSMT/0099")

    def test_spk_number_skips_one_typed_by_hand(self):
        wizard = lambda **vals: self.env["aecore.win.wizard"].with_user(self.marketing).create(
            {"order_id": self.approved_order().id, "target_days": 10, **vals})
        prefix, n = wizard().spk_number.rsplit("/", 1)
        wizard(spk_number=f"{prefix}/{int(n) + 1:04d}").action_win()  # the number after next, typed by hand
        a, b = wizard(), wizard()
        a.action_win()
        b.action_win()
        self.assertEqual(a.order_id.spk_number, f"{prefix}/{n}")
        self.assertEqual(b.order_id.spk_number, f"{prefix}/{int(n) + 2:04d}")

    def test_quotation_only_after_survey(self):
        lead = self.env["crm.lead"].create({"name": "AC baru", "partner_id": self.client.id})
        with self.assertRaises(UserError):
            self.make_order(lead)
        lead = self.surveyed_lead()
        self.make_order(lead)
        self.assertEqual(lead.stage_key, "quoted")  # BR-CRM-4: first quotation moves the lead

    def test_submit_adds_job_line(self):
        order = self.make_order()
        order.action_submit_approval()
        self.assertIn(self.job, order.order_line.product_id)
        self.assertEqual(order.approval_state, "pending")

    def test_sal7_pdf(self):
        order = self.approved_order(self.surveyed_lead())
        html = self.env["ir.actions.report"]._render_qweb_html("sale.report_saleorder", order.ids)[0].decode()
        for text in (order.name, " v1", "Kebutuhan:", "AC kantor", "Disetujui oleh"):
            self.assertIn(text, html)
        self.assertNotIn(self.job.name, html)  # the job line only makes the project

    def test_sal2_locked_after_submit(self):
        order = self.make_order()
        order.action_submit_approval()
        with self.assertRaises(UserError):
            order.order_line[0].price_unit = 1

    def test_sal3_new_version_keeps_old(self):
        order = self.make_order()
        order.order_line[0].price_unit = 7_000_000  # negotiated price must survive the copy
        order.action_submit_approval()
        new = self.env["sale.order"].browse(order.action_new_version()["res_id"])
        self.assertFalse(order.is_latest)
        self.assertEqual((new.version, new.name), (2, order.name))
        self.assertEqual(new.order_line[0].price_unit, 7_000_000)
        self.assertEqual(order.order_line[0].price_unit, 7_000_000)
        with self.assertRaises(UserError):
            order.order_line[0].price_unit = 1  # old version is read-only

    def test_new_version_clears_stale_approval(self):
        order = self.make_order()
        order.with_user(self.marketing).action_submit_approval()
        self.assertTrue(order.activity_ids.filtered(lambda a: a.user_id == self.direktur))
        order.action_new_version()
        self.assertEqual(order.approval_state, "none")
        self.assertFalse(order.activity_ids)  # gone from the direktur's list

    def test_sal4_marketing_cannot_approve(self):
        order = self.make_order()
        order.action_submit_approval()
        with self.assertRaises(AccessError):
            order.with_user(self.marketing).action_approve()
        with self.assertRaises(AccessError):
            order.with_user(self.marketing).write({"approval_state": "approved"})
        order.with_user(self.direktur).action_approve()
        self.assertEqual((order.approval_state, order.approved_by), ("approved", self.direktur))

    def test_confirm_only_through_win(self):
        order = self.approved_order()
        with self.assertRaises(UserError):
            order.action_confirm()

    def test_sal6_win_creates_project(self):
        lead = self.surveyed_lead()
        order = self.approved_order(lead)
        project = self.win(order)
        self.assertEqual(order.state, "sale")
        project.with_user(self.marketing).read(["name"])  # AC-PRJ-1: the wizard opens it for marketing
        self.assertEqual((project.spk_number, project.partner_id, project.target_days), ("SPK-001", self.client, 10))
        self.assertTrue(lead.stage_id.is_won)
        gudang_todo = order.picking_ids.activity_ids.filtered(lambda a: a.user_id == self.gudang)
        self.assertTrue(gudang_todo)  # on the delivery, which gudang can open
        moves = order.picking_ids.move_ids  # material plan: goods only, no service lines
        self.assertEqual(sorted(moves.mapped("product_uom_qty")), [2, 3])
        self.assertNotIn(self.job, moves.product_id)

    def test_lead_won_only_through_win(self):  # BR-SAL-7
        lead = self.surveyed_lead()
        self.make_order(lead)
        with self.assertRaises(UserError):
            lead.with_user(self.marketing).action_set_won()

    def test_sal5_duplicate_spk_creates_nothing(self):
        self.win(self.approved_order())
        second = self.approved_order()
        projects = self.env["project.project"].search_count([])
        with self.assertRaises(IntegrityError), mute_logger("odoo.sql_db"), self.env.cr.savepoint():
            self.win(second, spk="SPK-001")
        self.assertEqual(self.env["project.project"].search_count([]), projects)

    def test_lost_needs_reason(self):
        order = self.make_order()
        with self.assertRaises(UserError):
            order.action_cancel()
        order.lost_reason = "Harga terlalu tinggi"
        order.action_cancel()
        self.assertEqual(order.state, "cancel")

    def test_sal8_other_roles_cannot_read_quotation(self):
        order = self.make_order()
        for user in (self.teknik, self.gudang, self.keuangan):
            with self.assertRaises(AccessError):
                order.with_user(user).read(["amount_total"])
            with self.assertRaises(AccessError):
                order.order_line.with_user(user).read(["price_unit"])
        order.with_user(self.direktur).read(["amount_total"])
