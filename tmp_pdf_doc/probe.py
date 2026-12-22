from env import S, dbs
print("dbs:", dbs())
d = S("direktur@unggul.test")
print("leads qualified:", d.call("crm.lead", "search_read", [("stage_id.aecore_key", "=", "qualified")], ["name", "partner_id"], limit=3))
print("projects:", d.call("project.project", "search_read", [("sale_order_id", "!=", False)], ["name", "stage_id", "member_ids"], limit=20))
print("partner:", d.call("res.partner", "search_read", [("name", "ilike", "Medika")], ["name"], limit=3))
print("draft inv:", d.call("account.move", "search_read", [("move_type", "=", "out_invoice")], ["name", "state", "payment_state"], limit=5))
print("tg msgs:", d.call("aecore.telegram.message", "search_count", []))
print("users:", d.call("res.users", "search_read", [("aecore_role", "!=", False)], ["login", "aecore_role"]))
