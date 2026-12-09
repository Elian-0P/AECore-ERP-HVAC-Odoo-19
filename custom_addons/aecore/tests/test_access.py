from datetime import date

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import AecoreCase

ROLES = ("direktur", "marketing", "gudang", "teknik", "keuangan")


@tagged("post_install", "-at_install")
class TestAccess(AecoreCase):
    """NFR-1 / AS_BUILT §4.6: who may read and change each kind of record, one row per record, one column per role.
    Field-level and step rules (only direktur approves or assigns the team, teknik writes only the survey result,
    which step comes next, ...) have their own tests in the other files."""

    @mute_logger("odoo.models")
    def access(self, record, user):
        record = record.with_user(user)
        try:
            record.check_access("read")
        except AccessError:
            return "-"
        try:
            record.check_access("write")  # access rights and record rules
            with self.env.cr.savepoint():
                record.write({})  # AECore's own checks at the top of write(); some Odoo models skip empty writes
        except AccessError:
            return "r"
        return "rw"

    def test_matrix(self):
        project = self.started()  # teknik is a member
        lead = self.env["crm.lead"].create({"name": "AC kantor", "partner_id": self.client.id})
        lead.stage_id = self.env["crm.stage"].search([("aecore_key", "=", "qualified")])
        survey = self.env["aecore.site.survey"].create(
            {"lead_id": lead.id, "technician_id": self.teknik.id, "schedule_date": date(2026, 12, 10)})
        report = self.report(project, self.teknik)
        complaint = self.env["aecore.complaint"].with_user(self.teknik).create(
            {"project_id": project.id, "source": "client", "description": "Bocor"})
        delivery = project.sale_order_id.picking_ids.with_user(self.gudang)
        delivery.move_ids.quantity = 2
        delivery.button_validate()
        wizard = self.env["stock.return.picking"].with_user(self.gudang).with_context(
            active_id=delivery.id, active_model="stock.picking").create({})
        wizard.product_return_moves.quantity = 1
        back = self.env["stock.picking"].with_user(self.gudang).browse(wizard.action_create_returns()["res_id"])
        back.move_ids.quantity = 1
        back.button_validate()
        self.bast(project)
        invoice = self.env["account.move"].browse(
            project.with_user(self.keuangan).action_create_invoice()["res_id"])
        invoice.with_user(self.keuangan).action_post()  # Odoo values the returned unit as keuangan here
        other = self.won()  # no members, before BAST
        quant = self.env["stock.quant"].search([("product_id", "=", self.ac.id)], limit=1)

        # Differences from §4.6, on purpose:
        # - projects: only the direktur edits project fields. The other roles move a project on with buttons,
        #   which check the role in Python (test_project), so here they are "r".
        # - progress reports: the direktur may correct a report (§4.6: read only).
        # - deliveries: teknik sees the materials on the project's Materials tab, not the delivery itself.
        # - delivery lines: keuangan keeps Odoo's access. Posting an invoice writes the value of returned goods
        #   on them as the posting user. They have no menu to reach them, and the deliveries are hidden.
        # - stock levels: Odoo lets every internal user read quantities (no prices); keuangan included.
        matrix = [  # record, direktur, marketing, gudang, teknik, keuangan
            ("client", self.client, "rw", "rw", "r", "r", "r"),
            ("item", self.ac, "rw", "r", "r", "r", "r"),
            ("lead with teknik's survey", lead, "rw", "rw", "-", "r", "-"),
            ("teknik's survey", survey, "rw", "rw", "-", "rw", "-"),
            ("quotation", project.sale_order_id, "rw", "rw", "-", "-", "-"),
            ("quotation line", project.sale_order_id.order_line, "rw", "rw", "-", "-", "-"),
            ("project, BAST signed, teknik member", project, "rw", "r", "r", "r", "r"),
            ("project, new, no members", other, "rw", "r", "r", "-", "-"),
            ("teknik's progress report", report, "rw", "r", "-", "rw", "-"),
            ("complaint", complaint, "rw", "rw", "-", "rw", "-"),
            ("invoice", invoice, "rw", "r", "-", "-", "rw"),
            ("material delivery", delivery, "rw", "r", "rw", "-", "-"),
            ("delivery line", delivery.move_ids, "rw", "r", "rw", "-", "rw"),
            ("stock level", quant, "rw", "r", "rw", "r", "r"),
        ]
        wrong = []
        for name, record, *expected in matrix:
            for role, want in zip(ROLES, expected):
                got = self.access(record, getattr(self, role))
                if got != want:
                    wrong.append(f"{name} / {role}: expected {want}, got {got}")
        self.assertEqual(wrong, [], "\n" + "\n".join(wrong))
