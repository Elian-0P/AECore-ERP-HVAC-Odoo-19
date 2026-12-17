from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.aecore.tests.common import AecoreCase

from ..models.telegram_message import TelegramError


@tagged("post_install", "-at_install")
class TestLink(AecoreCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        params = cls.env["ir.config_parameter"].sudo()
        params.set_param("aecore_telegram.bot_token", "123:SECRET")
        params.set_param("aecore_telegram.bot_username", "aecore_ubp_bot")
        cls.Msg = cls.env["aecore.telegram.message"]
        cls.pic = cls.env["res.partner"].create({"name": "Bu Rina", "parent_id": cls.client.id})
        cls.next_update = 100

    def poll(self, *messages):
        """Run the poll cron once with these incoming messages; return what the bot sent."""
        updates = []
        for chat_id, text, chat_type in messages:
            self.next_update += 1
            updates.append({"update_id": self.next_update,
                            "message": {"chat": {"id": chat_id, "type": chat_type}, "text": text}})
        sent = []

        def call(method, **payload):
            if method == "getUpdates":
                return [u for u in updates if u["update_id"] >= payload["offset"]]
            sent.append((payload["chat_id"], payload["text"]))
            return {}

        with patch.object(type(self.Msg), "_call", side_effect=call):
            self.Msg._cron_poll()
        return sent

    def token(self, partner):
        return partner.sudo().telegram_link_token

    def test_staff_links_own_account(self):  # US-INT-2, AC-INT-2
        action = self.teknik.with_user(self.teknik).action_telegram_link()
        token = self.token(self.teknik.partner_id)
        self.assertEqual(action["url"], f"https://t.me/aecore_ubp_bot?start={token}")
        sent = self.poll((555, f"/start {token}", "private"))
        self.assertEqual(self.teknik.partner_id.sudo().telegram_chat_id, "555")
        self.assertFalse(self.token(self.teknik.partner_id))
        self.assertTrue(self.teknik.with_user(self.teknik).telegram_linked)
        self.assertEqual(sent[0][0], "555")
        self.assertIn("teknik", sent[0][1])

    def test_link_works_once(self):  # BR-INT-2, AC-INT-2
        self.pic.with_user(self.marketing).action_telegram_invite()
        token = self.token(self.pic)
        self.poll((555, f"/start {token}", "private"))
        sent = self.poll((777, f"/start {token}", "private"))
        self.assertEqual(self.pic.sudo().telegram_chat_id, "555")
        self.assertEqual(len(sent), 1)
        self.assertIn("not valid", sent[0][1])

    def test_same_update_handled_once(self):
        self.pic.with_user(self.marketing).action_telegram_invite()
        token = self.token(self.pic)
        self.poll((555, f"/start {token}", "private"))
        offset = int(self.env["ir.config_parameter"].sudo().get_param("aecore_telegram.update_offset"))
        self.assertEqual(offset, self.next_update + 1)
        with patch.object(type(self.Msg), "_call", return_value=[]) as call:
            self.Msg._cron_poll()
        self.assertEqual(call.call_args.kwargs["offset"], offset)

    def test_group_chat_ignored(self):
        self.pic.with_user(self.marketing).action_telegram_invite()
        token = self.token(self.pic)
        sent = self.poll((-100, f"/start {token}", "group"))
        self.assertEqual(sent, [])
        self.assertFalse(self.pic.sudo().telegram_chat_id)
        self.assertEqual(self.token(self.pic), token)

    def test_one_chat_one_person(self):  # one phone testing several roles: the last link wins
        self.teknik.with_user(self.teknik).action_telegram_link()
        self.poll((555, f"/start {self.token(self.teknik.partner_id)}", "private"))
        self.gudang.with_user(self.gudang).action_telegram_link()
        self.poll((555, f"/start {self.token(self.gudang.partner_id)}", "private"))
        self.assertFalse(self.teknik.partner_id.sudo().telegram_chat_id)
        self.assertEqual(self.gudang.partner_id.sudo().telegram_chat_id, "555")

    def test_unknown_chat_and_bad_message(self):
        sent = self.poll((888, "halo", "private"))
        self.assertIn("not linked", sent[0][1])
        with patch.object(type(self.Msg), "_handle_message", side_effect=ValueError("boom")):
            sent = self.poll((888, "halo", "private"))
        self.assertEqual(sent, [])  # logged, skipped, and the offset still moves on
        self.assertEqual(int(self.env["ir.config_parameter"].sudo().get_param("aecore_telegram.update_offset")),
                         self.next_update + 1)

    def test_poll_error_does_not_raise(self):  # BR-INT-1
        with patch.object(type(self.Msg), "_call", side_effect=TelegramError("Unauthorized")):
            self.Msg._cron_poll()

    def test_who_can_invite(self):  # Task 13
        for user in (self.direktur, self.marketing):
            self.pic.with_user(user).action_telegram_invite()
            self.assertIn("start=", self.pic.with_user(user).telegram_invite_url)
        for user in (self.gudang, self.teknik, self.keuangan):
            with self.subTest(user=user.name), self.assertRaises(AccessError):
                self.pic.with_user(user).action_telegram_invite()

    def test_chat_id_hidden_from_staff(self):  # Task 12: another person's chat_id is not readable
        self.pic.sudo().telegram_chat_id = "555"
        for user in (self.marketing, self.gudang, self.teknik, self.keuangan):
            with self.subTest(user=user.name), self.assertRaises(AccessError):
                self.pic.with_user(user).read(["telegram_chat_id"])
            self.assertTrue(self.pic.with_user(user).telegram_linked)

    def test_cannot_link_someone_else(self):
        with self.assertRaises(AccessError):
            self.gudang.with_user(self.teknik).action_telegram_link()
        with self.assertRaises(AccessError):
            self.gudang.with_user(self.teknik).action_telegram_unlink()

    def test_unlink_own(self):
        self.teknik.partner_id.sudo().telegram_chat_id = "555"
        self.teknik.with_user(self.teknik).action_telegram_unlink()
        self.assertFalse(self.teknik.partner_id.sudo().telegram_chat_id)
