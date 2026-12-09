from odoo.fields import Command
from odoo.tests import TransactionCase


class AecoreCase(TransactionCase):
    """Five role users and an item in stock, plus helpers that walk a project through the flow."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        users = cls.env["res.users"].with_context(no_reset_password=True)
        for role in ("direktur", "marketing", "gudang", "teknik", "keuangan"):
            setattr(cls, role, users.create({"name": role, "login": f"{role}@prj.test", "aecore_role": role}))
        cls.teknik2 = users.create({"name": "teknik2", "login": "teknik2@prj.test", "aecore_role": "teknik"})
        cls.client = cls.env["res.partner"].create({"name": "PT Proyek"})
        cls.ac = cls.env["product.product"].create({
            "name": "AC Split 2 PK", "default_code": "AC-2PK-P", "is_storable": True,
            "list_price": 7_500_000, "taxes_id": False})
        wh = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.env["stock.quant"]._update_available_quantity(cls.ac, wh.lot_stock_id, 10)

    def won(self):
        lead = self.env["crm.lead"].create({"name": "AC gedung", "partner_id": self.client.id})
        for key in ("qualified", "survey_scheduled", "surveyed"):
            lead.stage_id = self.env["crm.stage"].search([("aecore_key", "=", key)])
        order = self.env["sale.order"].with_user(self.marketing).create({
            "partner_id": self.client.id, "opportunity_id": lead.id,
            "order_line": [Command.create({"product_id": self.ac.id, "product_uom_qty": 2})]})
        order.with_user(self.marketing).action_submit_approval()
        order.with_user(self.direktur).action_approve()
        action = self.env["aecore.win.wizard"].with_user(self.marketing).create(
            {"order_id": order.id, "spk_number": f"SPK-P-{order.id}", "target_days": 10}).action_win()
        return self.env["project.project"].browse(action["res_id"])

    def started(self):
        project = self.won()
        project.with_user(self.gudang).action_material_ready()
        project.with_user(self.direktur).member_ids = self.teknik
        project.with_user(self.gudang).action_start()
        return project

    def report(self, project, user, progress=40):
        return self.env["project.update"].with_user(user).create(
            {"project_id": project.id, "progress": progress, "description": "Pipa terpasang"})

    def bast(self, project, user=None):
        self.env["aecore.bast.wizard"].with_user(user or self.teknik).create(
            {"project_id": project.id, "number": f"BAST-{project.id}"}).action_record()

    def can_see(self, user, project):
        return bool(self.env["project.project"].with_user(user).search([("id", "=", project.id)]))
