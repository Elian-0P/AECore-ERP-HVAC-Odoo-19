from datetime import timedelta

from psycopg2 import IntegrityError

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tools import mute_logger

from .common import AecoreCase

FORM = "aecore.project_view_form_aecore"


@tagged("post_install", "-at_install")
class TestProject(AecoreCase):
    # --- tests --------------------------------------------------------------
    def test_ac_prj_1_win_creates_one_visible_project(self):
        project = self.won()
        self.assertEqual(project.stage_key, "created")
        self.assertEqual(self.env["project.project"].search_count([("sale_order_id", "=", project.sale_order_id.id)]), 1)
        for user in (self.direktur, self.marketing, self.gudang):
            self.assertTrue(self.can_see(user, project), user.name)
            Form(project.with_user(user), view=FORM)  # the AECore form opens for every role that sees it
        self.assertFalse(self.can_see(self.teknik, project))  # not assigned yet
        self.assertFalse(self.can_see(self.keuangan, project))  # no BAST yet
        project.with_user(self.direktur).member_ids = self.teknik
        self.assertTrue(self.can_see(self.teknik, project))
        Form(project.with_user(self.teknik), view=FORM)

    def test_us_prj_2_only_direktur_assigns(self):
        project = self.won()
        with self.assertRaises(AccessError):
            project.with_user(self.marketing).member_ids = self.teknik
        with self.assertRaises(AccessError):
            project.with_user(self.teknik).action_material_ready()  # first steps: office roles only

    def test_br_prj_4_start_needs_technician(self):
        project = self.won()
        project.with_user(self.gudang).action_material_ready()
        with self.assertRaises(UserError):
            project.with_user(self.gudang).action_start()
        project.with_user(self.direktur).member_ids = self.teknik
        project.with_user(self.gudang).action_start()
        self.assertEqual((project.stage_key, project.start_date), ("in_progress", fields.Date.today()))

    def test_steps_only_forward(self):
        project = self.won()
        with self.assertRaises(UserError) as err:  # skipping material prep, e.g. by kanban drag
            project.with_user(self.direktur).stage_id = self.env["project.project.stage"].search(
                [("aecore_key", "=", "in_progress")])
        self.assertNotIn("in_progress", str(err.exception))  # the stage name, not its internal key

    def test_ac_prj_2_overdue(self):
        project = self.started()
        project.start_date = fields.Date.today() - timedelta(days=11)  # day 12 of 10
        self.assertEqual((project.actual_days, project.overdue_days), (12, 2))
        self.assertIn(project, self.env["project.project"].search([("is_overdue", "=", True)]))

    def test_ac_prj_3_only_assigned_technician_reports(self):
        project = self.started()
        with self.assertRaises(AccessError):
            self.report(project, self.teknik2)
        update = self.report(project, self.teknik)
        self.assertEqual(project.last_update_id, update)
        with self.assertRaises(AccessError):  # someone else's report
            update.with_user(self.marketing).progress = 50
        update.with_user(self.teknik).progress = 50  # own report, within 24 h
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            update.with_user(self.teknik).progress = 150
            update.flush_recordset()

    def test_br_prj_5_edit_only_within_24h(self):
        update = self.report(self.started(), self.teknik)
        self.env.cr.execute("UPDATE project_update SET create_date = %s WHERE id = %s",
                            (fields.Datetime.now() - timedelta(hours=25), update.id))
        update.invalidate_recordset()
        with self.assertRaises(AccessError):
            update.with_user(self.teknik).progress = 60

    def test_complaints(self):
        project = self.started()
        Complaint = self.env["aecore.complaint"]
        with self.assertRaises(AccessError):
            Complaint.with_user(self.teknik2).create({"project_id": project.id, "source": "client", "description": "x"})
        complaint = Complaint.with_user(self.teknik).create(
            {"project_id": project.id, "source": "third_party", "description": "Kabel dipotong", "cause": "Sipil"})
        self.assertEqual(complaint.handled_by, self.teknik)
        complaint.with_user(self.teknik).action_resolve()
        self.assertEqual(complaint.state, "resolved")
        self.assertTrue(complaint.resolved_at)

    def test_ac_prj_5_bast_then_ready_to_invoice(self):
        project = self.started()
        with self.assertRaises(AccessError):
            self.bast(project, self.teknik2)
        self.bast(project)
        self.assertEqual((project.stage_key, project.bast_date), ("bast_signed", fields.Date.today()))
        ready = self.env["project.project"].with_user(self.keuangan).search([("stage_id.aecore_key", "=", "bast_signed")])
        self.assertIn(project, ready)
        self.assertIn(self.keuangan, project.activity_ids.user_id)
        Form(project.with_user(self.keuangan), view=FORM)

    def test_br_prj_1_no_project_by_hand(self):  # DEF-004: not from Odoo's Project app, not by Duplicate
        project = self.won()
        with self.assertRaises(UserError):
            self.env["project.project"].with_user(self.direktur).create({"name": "Proyek tanpa SPK"})
        with self.assertRaises(UserError):
            project.with_user(self.direktur).copy()

    def test_bast_not_in_future(self):  # DEF-006
        project = self.started()
        with self.assertRaises(UserError):
            self.env["aecore.bast.wizard"].with_user(self.teknik).create({
                "project_id": project.id, "number": "BAST-FUTURE",
                "signed_date": fields.Date.today() + timedelta(days=1)}).action_record()
        self.assertEqual(project.stage_key, "in_progress")

    def test_bast_number_filled_in_and_can_be_overwritten(self):
        first, second = self.started(), self.started()
        wizard = self.env["aecore.bast.wizard"].with_user(self.teknik).create({"project_id": first.id})
        shown = wizard.number
        self.assertTrue(shown.startswith(f"BAST/{fields.Date.today().year}/"), shown)
        wizard.action_record()
        self.assertEqual(first.bast_number, shown)
        self.env["aecore.bast.wizard"].with_user(self.teknik).create(
            {"project_id": second.id, "number": "BAST-KLIEN-07"}).action_record()
        self.assertEqual(second.bast_number, "BAST-KLIEN-07")

    def test_spk_name_in_every_language(self):  # DEF-005: the name was saved in the winner's language only
        self.env["res.lang"]._activate_lang("id_ID")
        project = self.won()
        names = {project.with_context(lang=code).name for code in ("en_US", "id_ID")}
        self.assertEqual(len(names), 1)
        self.assertTrue(names.pop().startswith("SPK"))

    def test_ac_prj_6_no_invoice_before_bast(self):
        project = self.started()
        self.assertFalse(project.invoice_info)  # was the text "account.move()" before the fix
        with self.assertRaises(UserError):
            project.with_user(self.direktur).action_create_invoice()
        with self.assertRaises(UserError):  # also not from the sales order
            project.sale_order_id.with_user(self.direktur)._create_invoices()

    def test_br_prj_9_invoice_then_paid_closes(self):
        project = self.started()
        self.bast(project)
        action = project.with_user(self.keuangan).action_create_invoice()
        invoice = self.env["account.move"].with_user(self.keuangan).browse(action["res_id"])
        Form(invoice)  # keuangan can open the invoice though quotations are hidden from them
        self.assertEqual(invoice.amount_total, 15_000_000)
        invoice.action_post()
        self.assertEqual(project.stage_key, "invoiced")
        self.env["account.payment.register"].with_user(self.keuangan).with_context(
            active_model="account.move", active_ids=invoice.ids).create({})._create_payments()
        self.assertEqual(project.stage_key, "closed")
        self.assertIn("Paid", project.invoice_info)

    def test_ac_prj_7_materials(self):
        project = self.started()
        delivery = project.sale_order_id.picking_ids.with_user(self.gudang)
        delivery.move_ids.quantity = 2
        delivery.button_validate()
        html = project.with_user(self.teknik).materials_html  # teknik sees quantities, not prices
        self.assertIn("100% used", html)
        self.assertIn("AC Split 2 PK", html)
        self.assertIn("<th>Difference</th>", html)  # DEF-007: planned - used per item
        self.assertNotIn("2.0", html)  # quantities as "2", not "2.0"

    def test_ac_prj_8_keuangan_sees_no_reports_or_quotation(self):
        project = self.started()
        self.report(project, self.teknik)
        self.bast(project)
        self.assertFalse(self.env["project.update"].with_user(self.keuangan).search([("project_id", "=", project.id)]))
        self.assertFalse(self.env["sale.order"].with_user(self.keuangan).search([("id", "=", project.sale_order_id.id)]))
        with self.assertRaises(AccessError):
            self.env["aecore.complaint"].with_user(self.keuangan).search([])
