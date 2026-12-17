from unittest.mock import MagicMock, patch

from odoo.tests import TransactionCase, tagged

from odoo.addons.aecore.tests.common import AecoreCase

POST = "odoo.addons.aecore_telegram.models.telegram_message.requests.post"
TOKEN = "123:SECRET"


@tagged("post_install", "-at_install")
class TestQueue(TransactionCase):
    def setUp(self):
        super().setUp()
        self.env["ir.config_parameter"].sudo().set_param("aecore_telegram.bot_token", TOKEN)
        self.Msg = self.env["aecore.telegram.message"]

    def _resp(self, ok=True):
        return MagicMock(json=lambda: {"ok": ok, "description": "Unauthorized", "result": {}}, status_code=200)

    def test_sent(self):
        msg = self.Msg.queue("123", "halo")
        with patch(POST, return_value=self._resp()) as post:
            self.Msg._cron_send()
        self.assertEqual(msg.state, "sent")
        self.assertEqual(post.call_args.kwargs["json"], {"chat_id": "123", "text": "halo"})

    def test_bad_token_is_recorded_not_raised(self):  # BR-INT-1
        msg = self.Msg.queue("123", "halo")
        with patch(POST, return_value=self._resp(ok=False)):
            self.Msg._cron_send()
        self.assertEqual((msg.state, msg.tries, msg.error), ("queued", 1, "Unauthorized"))

    def test_gives_up_after_max_tries(self):
        msg = self.Msg.queue("123", "halo")
        with patch(POST, side_effect=ConnectionError("down")):
            for _ in range(5):
                self.Msg._cron_send()
        self.assertEqual((msg.state, msg.tries), ("failed", 5))

    def test_token_never_stored_in_error(self):
        msg = self.Msg.queue("123", "halo")
        with patch(POST, side_effect=ConnectionError(f"Max retries exceeded with url: /bot{TOKEN}/sendMessage")):
            self.Msg._cron_send()
        self.assertNotIn(TOKEN, msg.error)
        self.assertIn("/bot***/sendMessage", msg.error)

    def test_no_chat_id_queues_nothing(self):
        self.assertFalse(self.Msg.queue(False, "halo"))

    def test_no_token_sends_nothing(self):
        self.env["ir.config_parameter"].sudo().set_param("aecore_telegram.bot_token", False)
        msg = self.Msg.queue("123", "halo")
        with patch(POST) as post:
            self.Msg._cron_send()
        post.assert_not_called()
        self.assertEqual((msg.state, msg.tries), ("queued", 0))

    def test_send_test_button_sends_only_its_message(self):  # AC-INT-1
        waiting = self.Msg.queue("999", "notifikasi lain")
        settings = self.env["res.config.settings"].create({"aecore_telegram_test_chat_id": "123"})
        with patch(POST, return_value=self._resp()) as post:
            action = settings.action_aecore_telegram_test()
        self.assertEqual(action["params"]["type"], "success")
        self.assertEqual(post.call_count, 1)
        self.assertEqual(post.call_args.kwargs["json"]["chat_id"], "123")
        self.assertEqual(waiting.state, "queued")

    def test_send_test_button_shows_error(self):
        settings = self.env["res.config.settings"].create({"aecore_telegram_test_chat_id": "123"})
        with patch(POST, return_value=self._resp(ok=False)):
            action = settings.action_aecore_telegram_test()
        self.assertEqual(action["params"]["type"], "danger")
        self.assertIn("Unauthorized", action["params"]["message"])


@tagged("post_install", "-at_install")
class TestQueueAccess(AecoreCase):
    def test_only_direktur_reads_queue(self):
        Msg = self.env["aecore.telegram.message"]
        self.assertTrue(Msg.with_user(self.direktur).has_access("read"))
        self.assertFalse(Msg.with_user(self.direktur).has_access("write"))
        for user in (self.marketing, self.gudang, self.teknik, self.keuangan):
            self.assertFalse(Msg.with_user(user).has_access("read"), user.name)
