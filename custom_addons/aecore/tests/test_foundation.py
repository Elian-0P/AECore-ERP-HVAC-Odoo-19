from lxml import etree
from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged("post_install", "-at_install")
class TestFoundation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        users = cls.env["res.users"].with_context(no_reset_password=True)
        cls.direktur = users.create({"name": "Dir", "login": "dir@test", "aecore_role": "direktur"})
        cls.marketing = users.create({"name": "Mkt", "login": "mkt@test", "aecore_role": "marketing"})

    def test_br_fnd_2_role_sets_groups(self):
        self.assertTrue(self.marketing.has_group("aecore.group_marketing"))
        self.assertFalse(self.marketing.has_group("aecore.group_direktur"))
        self.marketing.aecore_role = "gudang"  # changing role removes the old rights
        self.assertTrue(self.marketing.has_group("stock.group_stock_user"))
        self.assertFalse(self.marketing.has_group("aecore.group_marketing"))

    def test_direktur_cannot_demote_self(self):
        with self.assertRaises(UserError):
            self.direktur.with_user(self.direktur).write({"aecore_role": "marketing"})

    def test_ac_fnd_4_marketing_cannot_change_roles(self):
        with self.assertRaises(AccessError):
            self.direktur.with_user(self.marketing).write({"aecore_role": "teknik"})

    def test_nfr_1_no_self_signup(self):
        self.assertEqual(self.env["ir.config_parameter"].sudo().get_param("auth_signup.invitation_scope"), "b2b")

    def test_no_odoobot_chat_for_staff(self):  # it opens over the phone screen at first login
        self.assertEqual(self.marketing.odoobot_state, "disabled")

    def test_ac_fnd_5_item_code_unique(self):
        self.env["product.product"].create({"name": "A", "default_code": "X-1"})
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):  # Odoo's assertRaises takes no tuple
            self.env["product.product"].create({"name": "B", "default_code": "X-1"})

    def test_ac_fnd_6_price_change_logged(self):
        item = self.env["product.template"].create({"name": "C", "list_price": 100})
        # Odoo writes tracking at commit time, and skips records created in the same pending commit
        self.env.flush_all()
        self.env.cr.precommit.run()
        item.list_price = 150
        self.env.flush_all()
        self.env.cr.precommit.run()
        change = item.message_ids.tracking_value_ids.filtered(lambda v: v.field_id.name == "list_price")
        self.assertEqual((change.old_value_float, change.new_value_float), (100, 150))
        # DEF-008: the log is shown with the price precision (0), not Odoo's default 2 decimals
        self.assertEqual(change._tracking_value_format()[0]["fieldInfo"]["floatPrecision"][1], 0)

    def test_def_008_unit_price_in_rupiah_on_phone(self):
        for model, view, lines in (("sale.order", "sale.view_order_form", "order_line"),
                                   ("account.move", "account.view_move_form", "invoice_line_ids")):
            arch = etree.fromstring(self.env[model].get_view(self.env.ref(view).id)["arch"])
            for sub in ("list", "kanban", "form"):  # desktop list, phone cards, phone line form
                price = arch.xpath(f"//field[@name='{lines}']/{sub}//field[@name='price_unit']")
                self.assertTrue(price, f"{model} {sub}")
                self.assertEqual(price[0].get("widget"), "monetary", f"{model} {sub}")
