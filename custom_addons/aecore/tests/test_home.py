from odoo.tests import TransactionCase, tagged

from ..models.res_users import HOME_ACTION

# AS_BUILT §2.1: each role sees a short menu. Discuss stays for everyone (chatter, activities).
APPS = {
    "marketing": {"mail.menu_root_discuss", "calendar.mail_menu_calendar", "contacts.menu_contacts",
                  "aecore.menu_aecore_root", "crm.crm_menu_root", "sale.sale_menu_root"},
    "gudang": {"mail.menu_root_discuss", "aecore.menu_aecore_root", "stock.menu_stock_root"},
    "teknik": {"mail.menu_root_discuss", "aecore.menu_aecore_root"},
    "keuangan": {"mail.menu_root_discuss", "aecore.menu_aecore_root", "account.menu_finance"},
}


@tagged("post_install", "-at_install")
class TestHome(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        users = cls.env["res.users"].with_context(no_reset_password=True)
        cls.users = {role: users.create({"name": role, "login": f"{role}@home.test", "aecore_role": role})
                     for role in HOME_ACTION}

    def apps(self, user):
        menus = self.env["ir.ui.menu"].with_user(user).load_menus(False)
        roots = self.env["ir.ui.menu"].browse(menus["root"]["children"])
        return set(roots.get_external_id().values())

    def test_fnd_apps_per_role(self):
        for role, expected in APPS.items():
            self.assertEqual(self.apps(self.users[role]), expected, role)
        direktur = self.apps(self.users["direktur"])  # the direktur keeps every app, AECore included
        self.assertTrue({"aecore.menu_aecore_root", "project.menu_main_pm", "base.menu_administration"} <= direktur)

    def test_fnd2_home_action_per_role(self):
        for role, xmlid in HOME_ACTION.items():
            self.assertEqual(self.users[role].action_id.id, self.env.ref(xmlid).id, role)

    def test_fnd2_role_change_moves_home(self):
        user = self.users["teknik"]
        user.aecore_role = "keuangan"
        self.assertEqual(user.action_id.id, self.env.ref(HOME_ACTION["keuangan"]).id)
