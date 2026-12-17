from datetime import date, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import tagged

from odoo.addons.aecore.tests.common import AecoreCase


@tagged("post_install", "-at_install")
class TestNotify(AecoreCase):
    """US-INT-1, US-INT-3, US-INT-4: who gets which message. Every person has their own chat id."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ir.config_parameter"].sudo().set_param("aecore_telegram.bot_token", "123:SECRET")
        cls.Msg = cls.env["aecore.telegram.message"]
        cls.pic = cls.env["res.partner"].create({"name": "Bu Rina", "parent_id": cls.client.id})
        other_client = cls.env["res.partner"].create({"name": "PT Lain", "is_company": True})
        cls.other_pic = cls.env["res.partner"].create({"name": "Pak Budi", "parent_id": other_client.id})
        cls.chat = {}
        for name in ("direktur", "marketing", "gudang", "teknik", "teknik2", "keuangan", "pic", "other_pic"):
            record = getattr(cls, name)
            partner = record.partner_id if record._name == "res.users" else record
            partner.sudo().telegram_chat_id = cls.chat[name] = f"chat-{name}"
        cls.who = {v: k for k, v in cls.chat.items()}

    def setUp(self):
        super().setUp()
        self.mark = self.Msg.sudo().search([], limit=1).id or 0

    def sent(self):
        """{person: [texts]} queued since the last mark."""
        out = {}
        for msg in self.Msg.sudo().search([("id", ">", self.mark)], order="id"):
            out.setdefault(self.who[msg.chat_id], []).append(msg.text)
        self.mark = self.Msg.sudo().search([], limit=1).id or self.mark
        return out

    def lead(self, key="qualified"):
        lead = self.env["crm.lead"].create({"name": "AC kantor", "partner_id": self.client.id})
        for k in ("qualified", "survey_scheduled", "surveyed")[:("qualified", "survey_scheduled", "surveyed").index(key) + 1]:
            lead.stage_id = self.env["crm.stage"].search([("aecore_key", "=", k)])
        return lead

    def test_survey_to_its_technician(self):  # US-INT-1 teknik
        self.env["aecore.site.survey"].with_user(self.marketing).create({
            "lead_id": self.lead().id, "technician_id": self.teknik.id, "schedule_date": date(2026, 12, 10)})
        sent = self.sent()
        self.assertEqual(list(sent), ["teknik"])
        self.assertIn("Site survey", sent["teknik"][0])
        self.assertIn("10 Dec 2026", sent["teknik"][0])

    def test_won_goes_to_direktur_and_gudang(self):  # US-INT-1 approval + SPK, AC-INT-3
        project = self.won()
        sent = self.sent()
        self.assertEqual(set(sent), {"direktur", "gudang"})
        self.assertEqual(len(sent["direktur"]), 2)  # approve the quotation, then assign the team
        self.assertTrue(any("Approve quotation" in t for t in sent["direktur"]))
        self.assertTrue(any("Assign the project team" in t for t in sent["direktur"]))
        self.assertIn("Prepare material", sent["gudang"][0])
        self.assertIn(f"model=project.project&res_id={project.id}", sent["direktur"][1])

    def test_stage_changes_go_to_the_client_pic_only(self):  # US-INT-3, BR-INT-3
        project = self.won()
        self.sent()
        project.with_user(self.gudang).action_material_ready()
        project.with_user(self.direktur).member_ids = self.teknik
        project.with_user(self.gudang).action_start()
        sent = self.sent()
        self.assertEqual(set(sent), {"pic"})
        self.assertEqual(len(sent["pic"]), 2)
        self.assertIn(project.name, sent["pic"][1])
        self.assertIn("In progress", sent["pic"][1])

    def test_bast_goes_to_keuangan(self):  # US-INT-1 keuangan
        project = self.started()
        self.report(project, self.teknik)
        self.sent()
        self.bast(project)
        sent = self.sent()
        self.assertEqual(set(sent), {"keuangan", "pic"})  # task for keuangan, stage message for the client
        self.assertIn("Ready to invoice", sent["keuangan"][0])

    def test_overdue_once(self):  # AC-INT-4, BR-INT-5
        project = self.started()
        project.sudo().write({"start_date": fields.Date.today() - timedelta(days=12), "target_days": 10})
        self.sent()
        self.env["project.project"]._cron_aecore_overdue()
        sent = self.sent()
        self.assertEqual(set(sent), {"direktur", "teknik"})
        self.assertIn("3 days late", sent["teknik"][0])
        self.env["project.project"]._cron_aecore_overdue()  # the next day
        self.assertEqual(self.sent(), {})
        project.sudo().target_days = 30  # target moved: on time again, may be reported again later
        self.env["project.project"]._cron_aecore_overdue()
        self.assertFalse(project.aecore_overdue_notified)

    def status(self, who, text):
        with patch.object(type(self.Msg), "_call", return_value={}):
            return self.Msg._handle_message(self.chat[who], {"text": text})

    def test_status_pic_sees_only_own_company(self):  # AC-INT-5, BR-INT-3
        project = self.won()
        spk = project.spk_number
        self.assertIn(project.name, self.status("pic", "/status"))
        self.assertIn(project.name, self.status("pic", f"/status {spk.lower()}"))
        self.assertIn("No project found", self.status("other_pic", f"/status {spk}"))
        self.assertNotIn(project.name, self.status("other_pic", "/status"))

    def test_status_staff_follows_record_rules(self):  # AC-INT-5, BR-INT-4
        project = self.started()  # teknik is in the team, teknik2 is not
        spk = project.spk_number
        self.assertIn(project.name, self.status("teknik", f"/status {spk}"))
        self.assertIn("No project found", self.status("teknik2", f"/status {spk}"))
        self.assertIn(project.name, self.status("direktur", "/status@aecore_ubp_bot"))

    def test_other_activities_are_not_sent(self):
        self.pic.activity_schedule("mail.mail_activity_data_todo", user_id=self.keuangan.id, summary="Telepon")
        self.assertEqual(self.sent(), {})

    def test_unlinked_people_get_nothing(self):
        self.teknik.partner_id.sudo().telegram_chat_id = False
        self.env["aecore.site.survey"].with_user(self.marketing).create({
            "lead_id": self.lead().id, "technician_id": self.teknik.id, "schedule_date": date(2026, 12, 10)})
        self.assertEqual(self.sent(), {})
