from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestCrm(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        users = cls.env["res.users"].with_context(no_reset_password=True)
        for role in ("marketing", "teknik", "gudang", "keuangan"):
            setattr(cls, role, users.create({"name": role, "login": f"{role}@crm.test", "aecore_role": role}))
        cls.teknik2 = users.create({"name": "teknik2", "login": "teknik2@crm.test", "aecore_role": "teknik"})
        cls.client = cls.env["res.partner"].create({"name": "PT Klien"})

    def stage(self, key):
        return self.env["crm.stage"].search([("aecore_key", "=", key)])

    def lead(self, key="new"):
        lead = self.env["crm.lead"].with_user(self.marketing).create({"name": "AC 2 PK", "partner_id": self.client.id})
        if key == "qualified":
            lead.stage_id = self.stage("qualified")
        return lead

    def survey(self, lead, tech=None):
        return self.env["aecore.site.survey"].with_user(self.marketing).create({
            "lead_id": lead.id, "technician_id": (tech or self.teknik).id, "schedule_date": date(2026, 12, 10)})

    def commit(self):  # Odoo writes tracking at commit, and skips records created in the same pending commit
        self.env.flush_all()
        self.env.cr.precommit.run()

    def test_ac_crm_6_history(self):
        lead = self.lead()
        self.commit()
        lead.stage_id = self.stage("qualified")
        self.commit()
        survey = self.survey(lead)
        self.commit()
        survey.with_user(self.teknik).result = "2 unit"
        self.commit()
        self.env["sale.order"].with_user(self.marketing).create({"partner_id": self.client.id, "opportunity_id": lead.id})
        self.commit()
        stages = lead.message_ids.sudo().tracking_value_ids.filtered(lambda v: v.field_id.name == "stage_id")
        self.assertEqual(len(stages), 4)  # qualified, survey scheduled, surveyed, quoted; each with who and when
        history = " ".join(lead.message_ids.mapped("body"))
        for text in ("Survey scheduled for 10 Dec 2026", "Survey result: 2 unit", "Quotation UBP/Q/"):
            self.assertIn(text, history)

    def test_new_lead_starts_new(self):
        self.assertEqual(self.lead().stage_key, "new")
        with self.assertRaises(UserError):
            self.env["crm.lead"].with_user(self.marketing).create(
                {"name": "X", "partner_id": self.client.id, "stage_id": self.stage("quoted").id})

    def test_ac_crm_3_no_skipping(self):
        lead = self.lead()
        with self.assertRaises(UserError):
            lead.stage_id = self.stage("quoted")
        lead.stage_id = self.stage("qualified")  # one step is fine
        self.assertEqual(lead.stage_key, "qualified")

    def test_br_crm_2_lost_needs_reason(self):
        lead = self.lead()
        with self.assertRaises(UserError):
            lead.action_set_lost()
        reason = self.env["crm.lost.reason"].with_context(lang="en_US").search([("name", "=", "Disqualified")])
        lead.action_set_lost(lost_reason_id=reason.id)
        self.assertFalse(lead.active)

    def test_br_crm_2_disqualify_only_new(self):
        reason = self.env["crm.lost.reason"].with_context(lang="en_US").search([("name", "=", "Disqualified")])
        lead = self.lead("qualified")
        with self.assertRaises(UserError):
            lead.action_set_lost(lost_reason_id=reason.id)
        other = self.env["crm.lost.reason"].create({"name": "Too expensive"})
        lead.action_set_lost(lost_reason_id=other.id)  # other reasons still work after New
        self.assertFalse(lead.active)

    def test_lost_lead_cannot_get_survey(self):
        lead = self.lead("qualified")
        lead.action_set_lost(lost_reason_id=self.env["crm.lost.reason"].create({"name": "Budget"}).id)
        with self.assertRaises(UserError):
            self.survey(lead)

    def test_br_crm_3_survey_flow(self):
        lead = self.lead("qualified")
        survey = self.survey(lead)
        self.assertEqual(lead.stage_key, "survey_scheduled")
        self.assertEqual(survey.activity_ids.user_id, self.teknik)  # lands in the technician's to-do list
        survey.with_user(self.teknik).result = "2 unit, pipa 10 m"
        self.assertEqual(lead.stage_key, "surveyed")
        self.assertEqual(survey.state, "done")
        self.assertFalse(survey.activity_ids)

    def test_br_crm_3_survey_only_for_qualified_lead(self):
        with self.assertRaises(UserError):
            self.survey(self.lead("new"))

    def test_teknik_can_only_write_result(self):
        survey = self.survey(self.lead("qualified"))
        # DEF-010: the form shows the schedule read-only to the technician, editable to marketing
        self.assertTrue(survey.with_user(self.teknik).result_only)
        self.assertFalse(survey.with_user(self.marketing).result_only)
        with self.assertRaises(AccessError):
            survey.with_user(self.teknik).schedule_date = date(2026, 12, 11)
        with self.assertRaises(AccessError):  # and cannot create surveys at all
            self.env["aecore.site.survey"].with_user(self.teknik).create(
                {"lead_id": survey.lead_id.id, "technician_id": self.teknik.id, "schedule_date": date(2026, 12, 10)})

    def test_ac_crm_4_teknik_sees_only_own(self):
        mine, other = self.survey(self.lead("qualified")), self.survey(self.lead("qualified"), self.teknik2)
        Survey = self.env["aecore.site.survey"].with_user(self.teknik)
        self.assertEqual(Survey.search([]), mine)
        with self.assertRaises(AccessError):
            other.with_user(self.teknik).read(["result"])
        self.assertEqual(self.env["crm.lead"].with_user(self.teknik).search([]), mine.lead_id)

    def test_ac_crm_5_gudang_keuangan_cannot_read_leads(self):
        lead = self.lead()
        for user in (self.gudang, self.keuangan):
            with self.assertRaises(AccessError):
                lead.with_user(user).read(["name"])
