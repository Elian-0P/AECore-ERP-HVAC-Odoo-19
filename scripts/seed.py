r"""AECore demo data (AS_BUILT section 5.4). All people and companies are fictional.

Run it once on a FRESH database (see docs/BUILD_GUIDE.md, Phase 7), from PowerShell:
    cmd /c "docker compose run --rm -T odoo odoo shell -d aecore_demo --no-http < scripts\seed.py"
(cmd, because PowerShell has no "<" and its own pipe adds a byte-order mark that Python rejects.)

Every record goes through the real buttons as the right user (marketing, direktur, gudang, teknik, keuangan),
so the data obeys every AECore rule and the chatter shows who did what. Only dates are moved back afterwards.
The password comes from DEMO_PASSWORD in .env, never from this file.
"""
import os
from datetime import timedelta

from odoo import fields
from odoo.fields import Command

PASSWORD = os.environ.get("DEMO_PASSWORD")
if not PASSWORD:
    raise SystemExit("DEMO_PASSWORD is empty. Add it to .env and to the odoo service in docker-compose.yml.")
if env["res.users"].search_count([("login", "=", "direktur@unggul.test")]):
    raise SystemExit("This database already has the demo users. Seed a fresh database instead.")

today = fields.Date.today()


def ago(days):
    return today - timedelta(days=days)


# --- company settings (tutorial Step 3.1) -----------------------------------------------------------------
company = env.company
company.write({"name": "PT Unggul Bayu Pratama", "street": "Jl. Raya Bekasi Km 18", "city": "Jakarta Timur",
               "account_sale_tax_id": False, "account_purchase_tax_id": False,  # prices exclude PPN
               # quotation PDF (AS_BUILT section 6.6): no logo, the tagline, and the PPN note as default terms
               "logo": False, "report_header": "Kontraktor HVAC: instalasi, servis dan pengadaan AC",
               "invoice_terms": "Harga belum termasuk PPN."})
env["ir.config_parameter"].set_param("account.use_invoice_terms", True)
env.ref("base.IDR").rounding = 1.0  # Rp in whole numbers
env["res.lang"]._activate_lang("en_US")  # language toggle (AC-FND-3)

jkt = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)
jkt.write({"name": "Gudang Utama Jakarta Timur", "code": "JKT"})
bks = env["stock.warehouse"].create({"name": "Gudang Bekasi", "code": "BKS"})

# --- users -------------------------------------------------------------------------------------------------
Users = env["res.users"].with_context(no_reset_password=True)
USERS = [
    ("direktur", "Bambang Hartono", "direktur"),
    ("marketing", "Sari Wulandari", "marketing"),
    ("gudang", "Agus Setiawan", "gudang"),
    ("dedi", "Dedi Kurniawan", "teknik"),
    ("rizky", "Rizky Pratama", "teknik"),
    ("joko", "Joko Susilo", "teknik"),
    ("keuangan", "Maya Lestari", "keuangan"),
]
u = {key: Users.create({"name": name, "login": f"{key}@unggul.test", "email": f"{key}@unggul.test",
                        "password": PASSWORD, "aecore_role": role, "lang": "id_ID", "tz": "Asia/Jakarta"})
     for key, name, role in USERS}
env.ref("base.user_admin").write({"aecore_role": "direktur", "tz": "Asia/Jakarta"})
direktur, marketing, gudang, keuangan = u["direktur"], u["marketing"], u["gudang"], u["keuangan"]
dedi, rizky, joko = u["dedi"], u["rizky"], u["joko"]

# --- items (30) ----------------------------------------------------------------------------------------------
categories = {name: env["product.category"].create({"name": name}) for name in ("Unit AC", "Material", "Jasa")}
UOM = {"unit": "uom.product_uom_unit", "m": "uom.product_uom_meter", "kg": "uom.product_uom_kgm",
       "m2": "uom.product_uom_square_meter"}  # set / pcs / roll / ls are counted in Units
ITEMS = [  # code, name, category, unit, price, minimum stock
    ("DAI-FTKC25", "Daikin Split Inverter 1 PK FTKC25", "Unit AC", "unit", 6_350_000, 4),
    ("DAI-FTKC35", "Daikin Split Inverter 1.5 PK FTKC35", "Unit AC", "unit", 7_450_000, 4),
    ("DAI-FTKC50", "Daikin Split Inverter 2 PK FTKC50", "Unit AC", "unit", 10_900_000, 2),
    ("DAI-FCNQ30", "Daikin Cassette 3 PK FCNQ30", "Unit AC", "unit", 21_500_000, 1),
    ("DAI-RXQ10", "Daikin VRV Outdoor 10 HP RXQ10", "Unit AC", "unit", 148_000_000, 0),
    ("DAI-FXFQ50", "Daikin VRV Indoor Cassette 2 PK FXFQ50", "Unit AC", "unit", 14_200_000, 2),
    ("SAM-AR09", "Samsung WindFree Split 1 PK AR09", "Unit AC", "unit", 5_900_000, 2),
    ("SAM-AR18", "Samsung WindFree Split 2 PK AR18", "Unit AC", "unit", 9_800_000, 1),
    ("MEI-MSY10", "Mitsubishi Electric Split 1 PK MSY-JP10", "Unit AC", "unit", 6_100_000, 2),
    ("MEI-PCY5", "Mitsubishi Electric Ceiling Suspended 5 PK", "Unit AC", "unit", 34_500_000, 0),
    ("PIPE-CU-14", 'Pipa tembaga 1/4"', "Material", "m", 85_000, 50),
    ("PIPE-CU-38", 'Pipa tembaga 3/8"', "Material", "m", 110_000, 50),
    ("PIPE-CU-12", 'Pipa tembaga 1/2"', "Material", "m", 145_000, 30),
    ("PIPE-CU-58", 'Pipa tembaga 5/8"', "Material", "m", 185_000, 30),
    ("INS-38", 'Insulasi Armaflex 3/8"', "Material", "m", 25_000, 50),
    ("DRAIN-34", 'Pipa drain PVC 3/4"', "Material", "m", 18_000, 50),
    ("CBL-NYM325", "Kabel NYM 3x2.5 mm", "Material", "m", 21_000, 100),
    ("CBL-NYY44", "Kabel NYY 4x4 mm", "Material", "m", 68_000, 50),
    ("REF-R32", "Freon R32", "Material", "kg", 140_000, 20),  # raised to 145.000 below
    ("REF-R410A", "Freon R410A", "Material", "kg", 165_000, 20),
    ("BRK-OD", "Bracket outdoor unit", "Material", "unit", 175_000, 10),
    ("DUCT-BJLS", "Ducting BJLS", "Material", "m2", 285_000, 20),
    ("DUCT-INS", "Insulasi ducting", "Material", "m2", 95_000, 20),
    ("GRL-600", "Grille supply 600x600", "Material", "unit", 450_000, 10),
    ("TAPE-DUCT", "Duct tape", "Material", "unit", 28_000, 20),
    ("JS-PSG-SPLIT", "Jasa pasang AC split s/d 2 PK", "Jasa", "unit", 450_000, 0),
    ("JS-PSG-CST", "Jasa pasang AC cassette", "Jasa", "unit", 1_250_000, 0),
    ("JS-CUCI", "Jasa cuci AC", "Jasa", "unit", 85_000, 0),
    ("JS-VRV-COMM", "Commissioning sistem VRV", "Jasa", "unit", 7_500_000, 0),
    ("JS-BONGKAR", "Jasa bongkar pasang AC", "Jasa", "unit", 350_000, 0),
]
items = {}
for code, name, categ, unit, price, minimum in ITEMS:
    service = categ == "Jasa"
    tmpl = env["product.template"].create({
        "name": name, "default_code": code, "categ_id": categories[categ].id, "uom_id": env.ref(UOM[unit]).id,
        "type": "service" if service else "consu", "is_storable": not service, "list_price": price,
        "min_stock": minimum, "taxes_id": False, "supplier_taxes_id": False})
    items[code] = tmpl.product_variant_id
# Odoo skips change tracking on records created in the same transaction, so close that step first
env.flush_all()
env.cr.precommit.run()
items["REF-R32"].product_tmpl_id.with_user(direktur).list_price = 145_000  # BR-FND-5: shows in the chatter

# --- clients (8), each with one contact --------------------------------------------------------------------
sources = {name: env["utm.source"].create({"name": name}) for name in (
    "Jaringan Daikin Applied", "Website", "Klien lama (sejak 2008)", "Referensi klien")}
CLIENTS = [  # key, name, street, city, contact, job, source
    ("gms", "PT Graha Mandiri Sejahtera", "Jl. Pemuda No. 21", "Jakarta Timur", "Hendra Wijaya", "Building Manager", "Jaringan Daikin Applied"),
    ("pk", "Plaza Kalimalang", "Jl. Kalimalang Raya No. 8", "Jakarta Timur", "Rina Marlina", "Engineering Manager", "Klien lama (sejak 2008)"),
    ("rsmt", "RS Medika Timur", "Jl. Raya Bekasi No. 120", "Jakarta Timur", "dr. Yusuf Hakim", "Kepala Sarana", "Referensi klien"),
    ("hcj", "Hotel Cahaya Jatinegara", "Jl. Jatinegara Barat No. 45", "Jakarta Timur", "Andi Saputra", "Chief Engineer", "Website"),
    ("bsn", "PT Bank Sentosa Nusantara", "Jl. Pramuka No. 3", "Jakarta Timur", "Lestari Handayani", "General Affairs", "Jaringan Daikin Applied"),
    ("unr", "Universitas Nusantara Raya", "Jl. Pendidikan No. 1", "Bekasi", "Ir. Bambang Sutrisno", "Kepala Biro Umum", "Website"),
    ("sli", "PT Sinar Logistik Indonesia", "Kawasan Industri Pulogadung Blok F", "Jakarta Timur", "Fajar Nugroho", "Facility Supervisor", "Referensi klien"),
    ("atr", "Apartemen Taman Rawamangun", "Jl. Pegambiran No. 9", "Jakarta Timur", "Wulan Sari", "Building Manager", "Klien lama (sejak 2008)"),
]
clients, client_source = {}, {}
for key, name, street, city, contact, job, source in CLIENTS:
    clients[key] = env["res.partner"].create({"name": name, "is_company": True, "street": street, "city": city,
                                              "country_id": env.ref("base.id").id})
    env["res.partner"].create({"name": contact, "parent_id": clients[key].id, "function": job})
    client_source[key] = sources[source]

# --- stock: goods received 50 days ago, supplier note in Source Document (US-INV-1) ----------------------
supplier = env["res.partner"].create({"name": "PT Distributor Sejuk Makmur", "is_company": True})
RECEIVED = {  # code: (JKT, BKS)
    "DAI-FTKC25": (8, 0), "DAI-FTKC35": (10, 0), "DAI-FTKC50": (3, 0), "DAI-FCNQ30": (3, 0), "DAI-RXQ10": (1, 0),
    "DAI-FXFQ50": (6, 0), "SAM-AR09": (0, 4), "SAM-AR18": (4, 0), "MEI-MSY10": (8, 0), "MEI-PCY5": (1, 0),
    "PIPE-CU-14": (200, 60), "PIPE-CU-38": (150, 40), "PIPE-CU-12": (100, 0), "PIPE-CU-58": (60, 0),
    "INS-38": (150, 50), "DRAIN-34": (120, 0), "CBL-NYM325": (300, 0), "CBL-NYY44": (80, 0), "REF-R32": (40, 0),
    "REF-R410A": (20, 0), "BRK-OD": (30, 0), "DUCT-BJLS": (80, 0), "DUCT-INS": (80, 0), "GRL-600": (20, 0),
    "TAPE-DUCT": (30, 0),
}
vendor_loc = env.ref("stock.stock_location_suppliers")


def backdate(pickings, day):
    when = fields.Datetime.to_datetime(day) + timedelta(hours=9)
    pickings.sudo().write({"date_done": when, "scheduled_date": when})
    pickings.move_ids.sudo().write({"date": when})
    pickings.move_ids.move_line_ids.sudo().write({"date": when})


def validate(picking, quantities=None):
    """quantities: {code: qty}; missing items get their full demand."""
    picking = picking.with_user(gudang)
    for move in picking.move_ids:
        move.quantity = (quantities or {}).get(move.product_id.default_code, move.product_uom_qty)
    picking.button_validate()
    assert picking.state == "done", picking.name


for wh, col, note in ((jkt, 0, "SJ/DSM/2026/0412"), (bks, 1, "SJ/DSM/2026/0413")):
    lines = [(code, qty[col]) for code, qty in RECEIVED.items() if qty[col]]
    receipt = env["stock.picking"].with_user(gudang).create({
        "picking_type_id": wh.in_type_id.id, "partner_id": supplier.id, "origin": note,
        "location_id": vendor_loc.id, "location_dest_id": wh.lot_stock_id.id,
        "move_ids": [Command.create({"product_id": items[code].id, "product_uom_qty": qty,
                                     "location_id": vendor_loc.id, "location_dest_id": wh.lot_stock_id.id})
                     for code, qty in lines]})
    receipt.action_confirm()
    validate(receipt)
    backdate(receipt, ago(50))

# --- CRM + sales helpers (the same steps a user clicks) ---------------------------------------------------
def stage(key):
    return env["crm.stage"].search([("aecore_key", "=", key)], limit=1)


def step():
    """Close one step, as a real click would. Odoo writes tracking at commit and keeps only the first and last
    value of a pending commit, so without this a lead's history would skip its stages (AC-CRM-6)."""
    env.flush_all()
    env.cr.precommit.run()


def new_lead(client, title, days_ago, revenue):
    lead = env["crm.lead"].with_user(marketing).create({
        "name": title, "partner_id": clients[client].id, "contact_date": ago(days_ago), "type": "opportunity",
        "user_id": marketing.id, "source_id": client_source[client].id, "expected_revenue": revenue})
    step()
    return lead


def surveyed(lead, tech, days_ago, result):
    lead.with_user(marketing).stage_id = stage("qualified")
    step()
    survey = env["aecore.site.survey"].with_user(marketing).create(
        {"lead_id": lead.id, "technician_id": tech.id, "schedule_date": ago(days_ago)})
    step()
    if result:
        survey.with_user(tech).result = result
        step()
    return survey


def quotation(lead, lines):
    """lines: [(code, qty)] or [(code, qty, price)]"""
    order = env["sale.order"].with_user(marketing).create({
        "partner_id": lead.partner_id.id, "opportunity_id": lead.id,
        "order_line": [Command.create({"product_id": items[line[0]].id, "product_uom_qty": line[1],
                                       **({"price_unit": line[2]} if len(line) > 2 else {})}) for line in lines]})
    step()
    return order


def approved(order):
    order.with_user(marketing).action_submit_approval()
    order.with_user(direktur).action_approve()
    return order


def won(client, title, days_ago, lines, spk, target, service="installation"):
    lead = new_lead(client, title, days_ago, 0)
    surveyed(lead, rizky, days_ago - 2, "Survei selesai, kebutuhan sesuai penawaran.")
    order = approved(quotation(lead, lines))
    action = env["aecore.win.wizard"].with_user(marketing).create(
        {"order_id": order.id, "spk_number": spk, "target_days": target, "service_type": service}).action_win()
    return env["project.project"].browse(action["res_id"])


# --- leads in every status (AS_BUILT section 5.4) ------------------------------------------------------------------
new_lead("unr", "AC ruang kuliah Gedung C", 1, 180_000_000)  # new
new_lead("rsmt", "Perawatan rutin AC rawat inap", 4, 25_000_000).with_user(marketing).stage_id = stage("qualified")
small = new_lead("atr", "Cuci 1 unit AC unit hunian", 6, 85_000)
small.with_user(marketing).action_set_lost(  # disqualified: only from New (BR-CRM-2)
    lost_reason_id=env["crm.lost.reason"].with_context(lang="en_US").search([("name", "=", "Disqualified")]).id)

lead = new_lead("bsn", "Ganti AC lantai 2 kantor cabang", 5, 60_000_000)
lead.with_user(marketing).stage_id = stage("qualified")
env["aecore.site.survey"].with_user(marketing).create(  # upcoming survey for Dedi: on his to-do list
    {"lead_id": lead.id, "technician_id": dedi.id, "schedule_date": today + timedelta(days=2)})

surveyed(new_lead("sli", "AC kantor gudang Pulogadung", 9, 75_000_000), rizky, 5,
         "4 ruang kantor, total beban 9 PK. Jalur pipa lewat plafon, perlu bracket outdoor di atap.")  # surveyed

lead = new_lead("atr", "AC ruang pengelola dan lobby", 14, 45_000_000)  # quoted, approved
surveyed(lead, dedi, 11, "Lobby 2 unit, kantor pengelola 4 unit.")
approved(quotation(lead, [("MEI-MSY10", 6), ("PIPE-CU-14", 36), ("INS-38", 36), ("JS-PSG-SPLIT", 6)]))

lead = new_lead("pk", "AC area food court lantai 3", 10, 20_000_000)  # quoted, waiting for the direktur
surveyed(lead, rizky, 8, "Food court 2 unit split 1.5 PK.")
quotation(lead, [("DAI-FTKC35", 2), ("PIPE-CU-38", 16), ("JS-PSG-SPLIT", 2)]).with_user(marketing).action_submit_approval()

lead = new_lead("gms", "AC Gedung B lantai 5", 20, 50_000_000)  # negotiation: v1 sent, v2 with a discount
surveyed(lead, dedi, 17, "6 ruang rapat, unit 1.5 PK per ruang.")
v1 = approved(quotation(lead, [("DAI-FTKC35", 6), ("PIPE-CU-38", 48), ("JS-PSG-SPLIT", 6)]))
v1.with_user(marketing).action_quotation_sent()
lead.with_user(marketing).stage_id = stage("negotiation")
v2 = env["sale.order"].browse(v1.with_user(marketing).action_new_version()["res_id"])
v2.order_line.filtered(lambda l: l.product_id == items["DAI-FTKC35"]).with_user(marketing).price_unit = 7_200_000

lead = new_lead("sli", "AC ruang server", 16, 30_000_000)  # second negotiation lead
surveyed(lead, joko, 13, "Ruang server 2 unit, butuh redundansi.")
approved(quotation(lead, [("DAI-FTKC50", 2), ("JS-PSG-SPLIT", 2)])).with_user(marketing).action_quotation_sent()
lead.with_user(marketing).stage_id = stage("negotiation")

lead = new_lead("hcj", "AC ballroom", 30, 120_000_000)  # lost, with reason
surveyed(lead, rizky, 27, "Ballroom butuh 4 unit cassette 3 PK.")
order = approved(quotation(lead, [("DAI-FCNQ30", 4), ("JS-PSG-CST", 4)]))
order.with_user(marketing).lost_reason = "Klien memilih penawaran lain yang lebih murah."
order.with_user(marketing)._action_cancel()
lead.with_user(marketing).action_set_lost(lost_reason_id=env.ref("crm.lost_reason_1").id)

# --- the six won projects (AS_BUILT section 5.4) ------------------------------------------------------------------
def team(project, supervisor, members):
    project.with_user(direktur).write({"user_id": supervisor.id, "member_ids": [Command.set(members.ids)]})


def start(project, days_ago, issue=None):
    project.with_user(gudang).action_material_ready()
    delivery = project.sale_order_id.sudo().picking_ids.filtered(lambda p: p.state not in ("done", "cancel"))
    validate(delivery, issue)
    backdate(delivery, ago(days_ago + 1))
    project.with_user(gudang).action_start()
    project.sudo().start_date = ago(days_ago)
    return delivery


def report(project, tech, days_ago, progress, text):
    env["project.update"].with_user(tech).create(
        {"project_id": project.id, "date": ago(days_ago), "progress": progress, "description": text})


def bast(project, tech, days_ago, number):
    env["aecore.bast.wizard"].with_user(tech).create(
        {"project_id": project.id, "number": number, "signed_date": ago(days_ago)}).action_record()


def invoice(project, days_ago, paid_days_ago=None):
    move = env["account.move"].browse(project.with_user(keuangan).action_create_invoice()["res_id"])
    move.with_user(keuangan).invoice_date = ago(days_ago)
    move.with_user(keuangan).action_post()
    if paid_days_ago:
        env["account.payment.register"].with_user(keuangan).with_context(
            active_model="account.move", active_ids=move.ids).create({"payment_date": ago(paid_days_ago)})._create_payments()


# SPK/HCJ: material prep, nothing issued yet
hcj = won("hcj", "AC kamar lantai 4", 25, [("DAI-FTKC35", 4), ("PIPE-CU-14", 40), ("PIPE-CU-38", 40), ("INS-38", 40),
                                          ("JS-PSG-SPLIT", 4)], "SPK/HCJ/2026/031", 7)
team(hcj, joko, joko)
hcj.with_user(gudang).action_material_ready()

# SPK/GMS: in progress, started 14 days ago on a 10-day target (overdue), 4 m pipe over plan, open complaint
gms = won("gms", "AC kantor lantai 2-3", 35, [("DAI-FTKC50", 2), ("DAI-FTKC25", 3), ("PIPE-CU-12", 30), ("PIPE-CU-14", 30),
                                             ("CBL-NYM325", 60), ("REF-R32", 6), ("BRK-OD", 5), ("JS-PSG-SPLIT", 5)],
          "SPK/GMS/2026/014", 10)
team(gms, dedi, dedi | rizky)
start(gms, 14, issue={"PIPE-CU-14": 34})
report(gms, dedi, 12, 25, "Bracket outdoor dan jalur pipa lantai 2 terpasang.")
report(gms, rizky, 8, 50, "Unit indoor lantai 2 terpasang, mulai lantai 3.")
report(gms, dedi, 3, 70, "Pemasangan lantai 3 tertunda: kabel listrik dipotong pekerja sipil.")
env["aecore.complaint"].with_user(dedi).create({
    "project_id": gms.id, "source": "third_party", "description": "Kabel daya lantai 3 terpotong saat pekerjaan sipil.",
    "cause": "Kontraktor sipil membongkar plafon tanpa koordinasi."})

# SPK/RSMT: BAST signed, ready to invoice; complaint resolved
rsmt = won("rsmt", "AC cassette ruang tunggu", 40, [("DAI-FCNQ30", 2), ("PIPE-CU-58", 20), ("PIPE-CU-38", 20), ("DRAIN-34", 30),
                                                   ("CBL-NYY44", 30), ("JS-PSG-CST", 2)], "SPK/RSMT/2026/007", 14)
team(rsmt, rizky, rizky | joko)
start(rsmt, 18)
report(rsmt, rizky, 12, 50, "Unit cassette 1 terpasang.")
report(rsmt, joko, 6, 100, "Kedua unit terpasang dan diuji, suhu ruang 23 derajat.")
complaint = env["aecore.complaint"].with_user(rizky).create({
    "project_id": rsmt.id, "source": "client", "description": "Air menetes dari unit cassette 2.",
    "cause": "Kemiringan pipa drain kurang."})
complaint.with_user(rizky).action_resolve()
bast(rsmt, rizky, 5, "BAST/RSMT/2026/007")

# SPK/PK: closed, invoice paid, leftover duct tape returned
pk = won("pk", "Sistem VRV lantai dasar", 60, [("DAI-RXQ10", 1), ("DAI-FXFQ50", 4), ("DUCT-BJLS", 40), ("DUCT-INS", 40),
                                              ("GRL-600", 8), ("TAPE-DUCT", 10), ("JS-VRV-COMM", 1)], "SPK/PK/2026/003", 10)
team(pk, dedi, dedi | joko)
delivery = start(pk, 45)
wizard = env["stock.return.picking"].with_user(gudang).with_context(
    active_id=delivery.id, active_model="stock.picking").create({})
for line in wizard.product_return_moves:
    line.quantity = 3 if line.product_id == items["TAPE-DUCT"] else 0
back = env["stock.picking"].browse(wizard.action_create_returns()["res_id"])
validate(back)
backdate(back, ago(37))
report(pk, dedi, 40, 60, "Outdoor VRV terpasang, ducting 60%.")
report(pk, joko, 37, 100, "Commissioning selesai.")
bast(pk, dedi, 36, "BAST/PK/2026/003")
invoice(pk, 35, paid_days_ago=20)

# SPK/UNR: invoiced, not paid yet
unr = won("unr", "AC laboratorium komputer", 45, [("SAM-AR18", 3), ("MEI-MSY10", 4), ("PIPE-CU-14", 50), ("INS-38", 50),
                                                 ("JS-PSG-SPLIT", 7)], "SPK/UNR/2026/011", 12)
team(unr, rizky, rizky)
start(unr, 30)
report(unr, rizky, 20, 100, "7 unit terpasang di 2 laboratorium.")
bast(unr, rizky, 19, "BAST/UNR/2026/011")
invoice(unr, 17)

# SPK/BSN: just created, waiting for the direktur to pick a team
won("bsn", "Cuci dan relokasi AC kantor", 7, [("SAM-AR09", 2), ("JS-CUCI", 10), ("JS-BONGKAR", 2)],
    "SPK/BSN/2026/052", 5, service="maintenance")

# --- stock adjustment with a reason (US-INV-4) ------------------------------------------------------------
quant = env["stock.quant"].search([("product_id", "=", items["REF-R410A"].id), ("location_id", "=", jkt.lot_stock_id.id)])
quant.with_context(inventory_mode=True).inventory_quantity = quant.quantity - 1
quant.with_context(inventory_name="Stock opname: 1 tabung bocor").action_apply_inventory()

# --- to-dos for steps that are already behind us are marked done -------------------------------------------
Activity = env["mail.activity"]
done = Activity.search([("res_model", "=", "project.project"), ("res_id", "in", (hcj | gms | rsmt | pk | unr).ids),
                        ("user_id.aecore_role", "=", "direktur")])  # team assigned
done |= Activity.search([("res_model", "=", "project.project"), ("res_id", "in", (pk | unr).ids),
                         ("user_id.aecore_role", "=", "keuangan")])  # invoiced
done |= Activity.search([("res_model", "=", "stock.picking"), ("res_id", "in", env["stock.picking"].search(
    [("state", "=", "done")]).ids)])  # issued
done.action_feedback()

env.cr.commit()
print("Seed done: %d users, %d items, %d leads, %d quotations, %d projects." % (
    len(u), len(items), env["crm.lead"].with_context(active_test=False).search_count([]),
    env["sale.order"].search_count([]), env["project.project"].search_count([("sale_order_id", "!=", False)])))
