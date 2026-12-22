# Isi dokumen. Semua tombol, method, role dan pesan diambil dari custom_addons/ (lihat kolom sumber).
# Pesan error diambil dari i18n/id.po lewat Q(), jadi sama persis dengan teks di layar.
from html import escape
from po import T

PH = {"old": "Baru", "new": "Sudah ditawar", "item": "[DAI-FTKC50] …", "loc": "JKT/Stok", "have": "1",
      "need": "5", "left": "…"}


def Q(msgid):
    text = T(msgid)
    for k, v in PH.items():
        text = text.replace("%%(%s)s" % k, v)
    return "<q>%s</q>" % escape(text)


def B(label):  # tombol di UI
    return '<span class="btn">%s</span>' % label


def C(code):
    return "<code>%s</code>" % code


R_DIR, R_MKT, R_GUD, R_TEK, R_KEU = "Direktur", "Marketing", "Gudang", "Teknik", "Keuangan"

ROLES = [
    ("Direktur", "aecore.group_direktur (mewarisi group_marketing) + admin sistem, manajer penjualan, proyek, stok, akuntansi",
     "AECore → Direktur → Menunggu persetujuan", "Menyetujui penawaran, menentukan tim proyek, memantau proyek berisiko dan rekap prospek."),
    ("Marketing", "aecore.group_marketing + sales (semua prospek) + project user",
     "CRM → Pipeline", "Prospek, jadwal survei, penawaran, Menang (SPK), keluhan klien."),
    ("Gudang", "aecore.group_gudang + stock user", "AECore → Material untuk dikeluarkan",
     "Mengeluarkan material proyek, penerimaan, retur, penyesuaian stok, stok minimum."),
    ("Teknik", "aecore.group_teknik + project user", "AECore → Proyek saya",
     "Mengisi hasil survei, lapor progres dari HP, mencatat BAST dan keluhan di proyek sendiri."),
    ("Keuangan", "aecore.group_keuangan + billing (account invoice)", "AECore → Siap ditagih",
     "Membuat dan memposting tagihan setelah BAST, mencatat pembayaran, memeriksa bukti transfer."),
]

# ---------------------------------------------------------------------------------------------------------
# BAGIAN 1 — KATALOG TOMBOL
# kolom tombol: (label, jenis, role, fungsi & method, hasil / validasi)
# ---------------------------------------------------------------------------------------------------------
CATALOG = [
  {"group": "A. CRM & Survei", "title": "Pipeline & Form Prospek",
   "path": "CRM → Pipeline → buka kartu prospek",
   "access": "Marketing dan Direktur. Teknik hanya bisa membaca prospek yang punya survei miliknya (tanpa menu CRM). "
             "Gudang dan Keuangan tidak punya akses.",
   "src": "aecore/views/crm_views.xml · aecore/models/crm.py · aecore/rules.py (LEAD_NEXT)",
   "shots": [("07-crm-pipeline-prospek.png", "CRM → Pipeline (kanban tahap prospek)", "d"),
             ("08-crm-form-prospek-riwayat.png", "Form prospek: tombol header, statusbar tahap, chatter riwayat", "d")],
   "buttons": [
     (B("Baru"), "Header (bawaan)", "Marketing, Direktur",
      "Membuat prospek. Override " + C("CrmLead.create()") + ": pelanggan dan <i>Tanggal kontak</i> wajib.",
      "Prospek masuk tahap <b>Baru</b>. Jika dibuat di tahap lain: " + Q("A new lead must start in stage New.")),
     ("Statusbar tahap / seret kartu kanban", "Form / Kanban", "Marketing, Direktur",
      C("CrmLead.write()") + " memeriksa urutan " + C("LEAD_NEXT") + ": Baru → Layak → Survei dijadwalkan → Sudah disurvei → "
      "Sudah ditawar → Negosiasi → Menang.",
      "Lompat tahap ditolak: " + Q("Lead cannot move from %(old)s to %(new)s.") + " Ke Menang ditolak kecuali lewat Menang (SPK)."),
     (B("Jadwalkan survei"), "Header", "Marketing, Direktur (group_marketing)",
      "Tampil jika tahap <b>Layak</b> dan prospek aktif. Membuka popup " + C("action_schedule_survey") +
      " (form survei, prospek terisi otomatis). Simpan menjalankan " + C("SiteSurvey.create()") + ".",
      "Survei <b>Terjadwal</b>; prospek otomatis <b>Survei dijadwalkan</b>; activity " + Q("Site survey") +
      " untuk teknisi; catatan jadwal di chatter. Jika prospek belum Layak: " + Q("A survey can only be scheduled for a qualified lead.")),
     (B("Penawaran Baru"), "Header (bawaan, dibatasi)", "Marketing, Direktur",
      "Visibilitas diubah: hanya untuk peluang aktif di tahap Sudah disurvei / Sudah ditawar / Negosiasi. "
      + C("SaleOrder.create()") + " memeriksa tahap prospek.",
      "Penawaran v1 dibuat; prospek Sudah disurvei → <b>Sudah ditawar</b>; chatter prospek mencatat penawaran. "
      "Sebelum survei: " + Q("Create a quotation only after the survey.")),
     (B("Gagal"), "Header (bawaan, divalidasi)", "Marketing, Direktur",
      "Menandai prospek kalah/tidak layak. Override " + C("action_set_lost()") + ".",
      "Alasan wajib: " + Q("Choose a reason.") + " Prospek Menang: " + Q("A won lead cannot be marked lost.") +
      " Alasan <i>Tidak layak</i> hanya untuk tahap Baru: " + Q("Only a new lead can be disqualified.")),
     ("Tandai Menang (bawaan)", "Header", "— (disembunyikan)",
      "Tombol bawaan " + C("action_set_won_rainbowman") + " diberi " + C('invisible="1"') + ".",
      "Prospek hanya menang lewat " + B("Menang (SPK)") + " di penawarannya (BR-SAL-7)."),
     ("Penawaran (smart button)", "Smart (bawaan)", "Marketing, Direktur",
      "Membuka daftar penawaran milik prospek.", "Navigasi saja."),
   ],
   "notes": "Tab <b>Surveys/Survei</b> di form prospek menampilkan daftar survei (read-only): tanggal, teknisi, status, hasil."},

  {"group": "A. CRM & Survei", "title": "Survei Lokasi (daftar, form, kartu HP)",
   "path": "AECore → Survei (Marketing/Direktur) · AECore → Survei saya (Teknik)",
   "access": "Marketing/Direktur: baca, buat, ubah, hapus. Teknik: hanya survei miliknya (record rule), tidak bisa membuat, "
             "dan hanya boleh mengisi <i>Hasil</i>.",
   "src": "aecore/views/site_survey_views.xml · aecore/models/site_survey.py · security/ir.model.access.csv, rules.xml",
   "shots": [("09-survei-daftar.png", "AECore → Survei (daftar)", "d"),
             ("10-survei-form.png", "Form survei: statusbar Terjadwal/Selesai, kolom Hasil survei", "d"),
             ("R2-TC-CRM-02.png", "Tampilan HP teknisi (Survei saya): hanya Hasil yang bisa diisi", "p")],
   "buttons": [
     (B("Baru"), "Header (bawaan)", "Marketing, Direktur",
      "Sama dengan Jadwalkan survei: " + C("create()") + " memeriksa prospek Layak.",
      "Teknik tidak punya hak create (ACL)."),
     (B("Simpan") + " (isi Hasil survei)", "Form", "Teknik (pemilik survei), Marketing, Direktur",
      C("SiteSurvey.write()") + ": jika <i>Hasil</i> terisi, status dihitung ulang (" + C("_compute_state") + ").",
      "Status <b>Selesai</b>; prospek otomatis <b>Sudah disurvei</b>; activity survei ditandai selesai; chatter prospek "
      "berisi hasil survei. Teknisi yang mengubah kolom lain: " + Q("Technicians can only fill in the survey result.")),
   ],
   "notes": "Kolom Prospek, Teknisi dan Tanggal tampil read-only untuk teknisi (" + C("result_only") + ", DEF-010)."},

  {"group": "B. Penjualan", "title": "Form Penawaran",
   "path": "Penjualan → Penawaran → buka penawaran (atau dari prospek)",
   "access": "Hanya Direktur dan Marketing. Record rule global menyembunyikan penawaran dan barisnya dari Gudang, Teknik, Keuangan.",
   "src": "aecore/views/sale_views.xml · aecore/models/sale.py · aecore/report/sale_report.xml",
   "shots": [("11-penawaran-daftar.png", "Penjualan → Penawaran (kolom versi dan status persetujuan)", "d"),
             ("12-penawaran-menunggu-persetujuan.png", "Penawaran berstatus Menunggu persetujuan (tombol Setujui / Kembalikan ke draf)", "d"),
             ("13-penawaran-disetujui.png", "Penawaran Disetujui (tombol Menang (SPK) / Buat versi baru)", "d"),
             ("15-penawaran-cetak-pdf.png", "PDF penawaran untuk klien (baris Pekerjaan HVAC tidak dicetak)", "d")],
   "buttons": [
     (B("Ajukan persetujuan"), "Header", "Marketing, Direktur",
      C("action_submit_approval()") + ". Tampil bila draf/terkirim, belum diajukan, dan versi terbaru.",
      "Status <b>Menunggu persetujuan</b>; baris <i>Pekerjaan HVAC (jasa)</i> Rp 0 ditambahkan otomatis; activity "
      + Q("Approve quotation") + " ke setiap direktur (diteruskan ke Telegram bila terhubung). Tanpa baris: "
      + Q("Add at least one line first.")),
     (B("Setujui"), "Header", "Direktur",
      C("action_approve()") + ": cek grup direktur, status menunggu, versi terbaru; tulis sebagai sudo.",
      "Status <b>Disetujui</b>, tercatat <i>Disetujui oleh</i> dan waktunya; activity persetujuan selesai. "
      "Non-direktur: " + Q("Only the direktur can approve.")),
     (B("Kembalikan ke draf"), "Header", "Direktur",
      C("action_send_back()") + ".",
      "Status kembali <i>Belum diajukan</i>; activity persetujuan dihapus. Non-direktur: " + Q("Only the direktur can send back.")),
     (B("Tandai terkirim"), "Header", "Marketing, Direktur",
      C("action_quotation_sent()") + " (bawaan) dijaga " + C("_aecore_require_approved()") + ".",
      "Penawaran berstatus terkirim. Belum disetujui: " + Q("Only the latest approved version can be sent or won.")),
     (B("Kirim"), "Header (bawaan, dibatasi)", "Marketing, Direktur",
      "Kirim email penawaran " + C("action_quotation_send()") + "; hanya tampil setelah disetujui.",
      "Dijaga aturan yang sama dengan Tandai terkirim."),
     (B("Menang (SPK)"), "Header", "Marketing, Direktur",
      "Membuka wizard " + C("action_win_wizard") + " (lihat halaman Wizard Menang). Tampil bila disetujui, draf/terkirim, versi terbaru.",
      "Lihat wizard."),
     (B("Buat versi baru"), "Header", "Marketing, Direktur",
      C("action_new_version()") + ": salin penawaran dengan " + C("root_id") + ", versi +1, nomor sama.",
      "Form <i>… v2</i> terbuka dan bisa diedit; v1 tetap utuh dan menampilkan " + Q("This is an old version and can only be viewed.") +
      " Jika v1 sedang menunggu, activity direktur dihapus."),
     ("Edit baris barang", "Form", "Marketing, Direktur",
      "Baris read-only setelah diajukan; " + C("SaleOrderLine.write/create/unlink") + " memanggil " + C("_aecore_check_editable()") + ".",
      Q("This quotation is locked. Create a new version to change it.")),
     ("Konfirmasi (bawaan)", "Header", "— (disembunyikan)",
      "Kedua tombol " + C("action_confirm") + " disembunyikan; Python menolak tanpa konteks Menang (SPK).",
      Q('Use "Win (SPK)" to confirm a quotation.')),
     (B("Batal"), "Header (bawaan, divalidasi)", "Marketing, Direktur",
      C("_action_cancel()") + ": kolom <i>Alasan kalah</i> wajib diisi.", Q("Fill in the lost reason first.")),
     (B("Cetak"), "Header (bawaan)", "Marketing, Direktur",
      "PDF penawaran; " + C("_get_order_lines_to_report()") + " membuang baris Pekerjaan HVAC.",
      "PDF berisi versi, harga Rupiah, dan <i>Disetujui oleh …</i>."),
   ]},

  {"group": "B. Penjualan", "title": "Wizard Menang (SPK)",
   "path": "Form penawaran yang Disetujui → " + "Menang (SPK)",
   "access": "Marketing dan Direktur (ACL " + "aecore.win.wizard" + " untuk group_marketing).",
   "src": "aecore/wizards/win_wizard.py · win_wizard_views.xml",
   "shots": [("14-penawaran-wizard-menang-spk.png", "Dialog Menang (SPK): Nomor SPK / PO, Target hari, Jenis layanan", "d")],
   "buttons": [
     (B("Simpan SPK dan buat proyek"), "Wizard", "Marketing, Direktur",
      C("WinWizard.action_win()") + " dalam <b>satu transaksi</b>: isi SPK → " + C("action_confirm(aecore_win)") +
      " → atur proyek → prospek Menang → activity.",
      "Penawaran jadi pesanan; proyek <i>SPK · Klien</i> tahap <b>Baru</b> (privasi: pengikut saja); pengiriman barang "
      "JKT/OUT/… dibuat; prospek <b>Menang</b>; activity " + Q("Assign the project team") + " ke direktur dan "
      + Q("Prepare material") + " ke gudang; form proyek terbuka. SPK ganda: " + Q("This SPK number is already used.") +
      " (semua dibatalkan). Target di luar 1–3650: " + Q("Target days must be between 1 and 3650.")),
     (B("Batal"), "Wizard", "Marketing, Direktur", "Menutup dialog.", "Tidak ada perubahan."),
   ]},

  {"group": "B. Penjualan", "title": "Menunggu Persetujuan (beranda Direktur)",
   "path": "AECore → Direktur → Menunggu persetujuan",
   "access": "Menu hanya untuk Direktur; halaman pertama direktur setelah login. Daftar " + "approval_state = pending" + ".",
   "src": "aecore/views/menus.xml (sale_order_view_list_approval, sale_order_view_kanban_approval) · models/sale.py",
   "shots": [("01-direktur-menunggu-persetujuan.png", "Daftar desktop: tombol Tolak dan Setujui per baris", "d"),
             ("31-hp-beranda-direktur.png", "Kartu HP: tombol Tolak dan Setujui besar (≥ 44 px)", "p")],
   "buttons": [
     (B("Setujui"), "Baris daftar / kartu", "Direktur", C("action_approve()") + " — sama dengan tombol di form.",
      "Penawaran hilang dari daftar, status Disetujui."),
     (B("Tolak"), "Baris daftar / kartu", "Direktur", C("action_send_back()") + " — sama dengan <i>Kembalikan ke draf</i>.",
      "Penawaran kembali ke marketing sebagai belum diajukan."),
   ]},

  {"group": "C. Proyek", "title": "Daftar Proyek (semua varian menu)",
   "path": "AECore → Proyek · Proyek saya · Direktur → Proyek berisiko / aktif / selesai · Siap ditagih",
   "access": "Marketing, Direktur, Gudang: semua proyek. Teknik: hanya proyek tempat ia anggota tim (pengikut). "
             "Keuangan: hanya proyek dari BAST ditandatangani ke atas.",
   "src": "aecore/views/project_views.xml (list, kanban, search) · menus.xml · security/rules.xml",
   "shots": [("16-proyek-daftar.png", "AECore → Proyek (baris merah = terlambat)", "d"),
             ("02-direktur-proyek-berisiko.png", "Direktur → Proyek berisiko (terlambat atau ada keluhan terbuka)", "d"),
             ("28-keuangan-siap-ditagih.png", "AECore → Siap ditagih (Keuangan)", "d"),
             ("32-hp-proyek-kartu.png", "Kartu proyek di HP dengan lencana Terlambat", "p")],
   "buttons": [
     ("(tidak ada tombol buat)", "List / Kanban", "Semua", "View memakai " + C('create="0"') +
      ". Proyek hanya lahir dari Menang (SPK); " + C("Project.create()") + " menolak cara lain.",
      Q('A project is created only through "Win (SPK)" on a quotation, not by hand.')),
     ("Filter: Proyek saya, Terlambat, Siap ditagih, Belum selesai, Aktif, Berisiko, Selesai; kelompok Status", "Pencarian",
      "Semua (Berisiko hanya Direktur)", "Domain di " + C("project_view_search_aecore") + "; terlambat dihitung " +
      C("rules.overdue_days()") + " (hari kalender, hari mulai dihitung 1).", "Menu-menu di atas adalah view yang sama dengan filter awal berbeda."),
   ]},

  {"group": "C. Proyek", "title": "Form Proyek",
   "path": "AECore → Proyek → buka proyek",
   "access": "Tombol dibatasi per grup (lihat kolom role). Tab Tim & Material: Marketing/Direktur/Gudang/Teknik; tab Laporan progres "
             "& Keluhan: Marketing/Direktur/Teknik; tab BAST dan tagihan: semua (Keuangan hanya melihat tab ini).",
   "src": "aecore/views/project_views.xml (project_view_form_aecore) · models/project.py · models/complaint.py",
   "shots": [("17-proyek-form.png", "Form proyek (akun direktur): statusbar 6 tahap, peringatan terlambat, tab Tim", "d"),
             ("18-proyek-material.png", "Tab Material: Rencana / Dikeluarkan / Terpakai / Selisih", "d"),
             ("20-proyek-keluhan.png", "Tab Keluhan dengan tombol Tandai selesai", "d"),
             ("22-proyek-bast-dan-tagihan.png", "Tab BAST dan tagihan", "d")],
   "buttons": [
     (B("Mulai persiapan material"), "Header", "Marketing, Direktur, Gudang",
      C("action_material_ready()") + " → " + C("_aecore_check_actor()") + " lalu " + C("_aecore_set_stage('material_prep')") + ". Tampil di tahap Baru.",
      "Tahap <b>Persiapan material</b>; pesan Telegram perubahan tahap ke PIC klien yang terhubung."),
     (B("Mulai pekerjaan"), "Header", "Marketing, Direktur, Gudang",
      C("action_start()") + " → tahap in_progress. Tampil di tahap Persiapan material.",
      "Tahap <b>Dikerjakan</b>, <i>Tanggal mulai</i> = hari ini. Tanpa tim: " + Q("Add at least one technician to the team first.")),
     (B("Lapor progres"), "Header", "Teknik (anggota tim)",
      "Membuka popup " + C("action_quick_update") + ". Tampil di tahap Dikerjakan; <b>tidak tampil untuk direktur</b>.",
      "Lihat halaman Popup Lapor progres."),
     (B("Isi BAST"), "Header", "Direktur, Teknik (anggota tim)",
      "Membuka wizard " + C("action_bast_wizard") + ". Tampil di tahap Dikerjakan.", "Lihat halaman Wizard BAST."),
     (B("Catat tagihan"), "Header", "Keuangan, Direktur",
      C("action_create_invoice()") + " → " + C("sale_order._create_invoices()") + " (gerbang BAST).",
      "Draf faktur terbuka. Sebelum BAST: " + Q("Record the BAST before invoicing.")),
     (B("Catat keluhan"), "Header", "Marketing, Direktur, Teknik (proyek sendiri)",
      "Membuka popup " + C("action_complaint_new") + ". Tampil selama proyek belum Selesai.", "Lihat halaman Popup Catat keluhan."),
     (B("Tandai selesai"), "Baris di tab Keluhan", "Marketing, Direktur, Teknik",
      C("Complaint.action_resolve()") + ". Tampil untuk keluhan berstatus Terbuka.",
      "Status <b>Selesai</b>, waktu penyelesaian tercatat; proyek keluar dari <i>Proyek berisiko</i> bila tidak terlambat."),
     ("Kolom Pengawas & Teknisi (tab Tim)", "Form", "Direktur (lainnya read-only)",
      C("Project.write()") + " menolak perubahan tim oleh non-direktur; anggota otomatis jadi pengikut.",
      Q("Only the direktur assigns the team.")),
     ("Statusbar tahap", "Header", "— (read-only)",
      "Tahap hanya berubah lewat tombol; " + C("_aecore_check_stage()") + " memeriksa " + C("PROJECT_NEXT") + ".",
      "Contoh: ke Ditagih tanpa faktur terposting → " + Q("Post the invoice first.")),
   ]},

  {"group": "C. Proyek", "title": "Popup Lapor progres (HP teknisi)",
   "path": "AECore → Proyek saya → buka proyek → Lapor progres",
   "access": "Teknik yang menjadi anggota tim proyek.",
   "src": "aecore/views/project_views.xml (project_update_view_form_quick) · models/project_update.py",
   "shots": [("R2-TC-PRJ-02.png", "Form proyek di HP teknisi: tombol Lapor progres di header", "p"),
             ("19-proyek-laporan-progres.png", "Hasilnya di tab Laporan progres (tanggal, oleh, progres, catatan, foto)", "d")],
   "buttons": [
     (B("Kirim laporan"), "Popup (footer)", "Teknik (anggota tim)",
      "Simpan " + C("project.update") + ": foto (diperkecil ke maks. 1600 px), progres %, catatan. " + C("ProjectUpdate.create()") + ".",
      "Laporan muncul di tab proyek. Bukan anggota: " + Q("Only technicians on this project can report on it.") +
      " Progres di luar 0–100: " + Q("Progress must be 0 to 100.") + " Ubah/hapus setelah 24 jam atau milik orang lain: "
      + Q("You can only change your own report within 24 hours.")),
   ],
   "notes": "Screenshot popup itu sendiri belum ada; BBT AC-PRJ-4 mencatat form ini lulus di HP."},

  {"group": "C. Proyek", "title": "Popup Catat keluhan",
   "path": "Form proyek → Catat keluhan",
   "access": "Marketing, Direktur, Teknik (hanya proyek tempat ia anggota, record rule).",
   "src": "aecore/views/project_views.xml (complaint_view_form) · models/complaint.py",
   "shots": [],
   "buttons": [
     (B("Catat keluhan"), "Popup (footer)", "Marketing, Direktur, Teknik",
      "Simpan " + C("aecore.complaint") + ": <i>Sumber</i> (Klien / Pihak ketiga / Internal) dan <i>Apa yang terjadi</i> wajib; <i>Penyebab</i> opsional.",
      "Keluhan berstatus <b>Terbuka</b> di tab Keluhan; proyek masuk <i>Proyek berisiko</i> milik direktur."),
     (B("Batal"), "Popup (footer)", "—", "Menutup popup.", "Tidak ada yang disimpan."),
   ],
   "notes": "Belum ada screenshot popup; hasilnya terlihat pada screenshot tab Keluhan di halaman Form Proyek."},

  {"group": "C. Proyek", "title": "Wizard Isi BAST",
   "path": "Form proyek (tahap Dikerjakan) → Isi BAST",
   "access": "Direktur atau teknisi anggota tim (" + "_aecore_check_actor(members=True)" + ").",
   "src": "aecore/wizards/bast_wizard.py · bast_wizard_views.xml",
   "shots": [("21-proyek-wizard-bast.png", "Dialog Isi BAST: Nomor BAST, Ditandatangani pada, Scan / foto (opsional)", "d")],
   "buttons": [
     (B("Simpan BAST"), "Wizard", "Direktur, Teknik (anggota)",
      C("BastWizard.action_record()") + ": cek pelaku, tahap, tanggal; simpan nomor/tanggal/scan; " + C("_aecore_set_stage('bast_signed')") + ".",
      "Tahap <b>BAST ditandatangani</b>; activity " + Q("Ready to invoice") + " ke keuangan; proyek muncul di <i>Siap ditagih</i>. "
      "Tanggal besok: " + Q("BAST date cannot be later than today.") + " Sebelum mulai: " + Q("BAST date cannot be before the start date.") +
      " Nomor ganda: " + Q("This BAST number is already used.")),
     (B("Batal"), "Wizard", "—", "Menutup dialog.", "Tidak ada perubahan."),
   ]},

  {"group": "D. Gudang & Barang", "title": "Material untuk dikeluarkan & Form Transfer",
   "path": "AECore → Material untuk dikeluarkan → buka JKT/OUT/… (Gudang) · Inventaris → Operasi (Direktur)",
   "access": "Gudang dan Direktur mengubah. Marketing hanya membaca (rule tanpa tulis). Keuangan tidak melihat pengiriman.",
   "src": "aecore/views/menus.xml (action_aecore_to_issue) · models/stock.py · security/rules.xml",
   "shots": [("23-gudang-material-untuk-dikeluarkan.png", "AECore → Material untuk dikeluarkan (pengiriman belum selesai)", "d"),
             ("24-gudang-pengeluaran-material.png", "Form transfer: Periksa Ketersediaan, Validasi, Retur, Batal", "d"),
             ("25-gudang-penerimaan-barang.png", "Penerimaan barang JKT/IN/…", "d")],
   "buttons": [
     (B("Validasi"), "Header (bawaan, divalidasi)", "Gudang, Direktur",
      "Override " + C("StockMove._action_done()") + ": jumlahkan kebutuhan per barang & lokasi, bandingkan dengan stok, tolak sebelum ada yang bergerak. "
      "Cadangan: " + C("StockQuant._check_not_negative") + ".",
      "Stok cukup: barang keluar, kolom Dikeluarkan/Terpakai di proyek bertambah. Kurang: " +
      Q("Not enough stock of %(item)s in %(loc)s: %(have)s available, %(need)s requested.")),
     (B("Retur"), "Header (bawaan, divalidasi)", "Gudang, Direktur",
      "Override " + C("StockReturnPicking._create_return()") + ".",
      "Material kembali ke gudang. Melebihi yang dipegang proyek: " + Q("Cannot return more than the project holds (%(left)s).")),
     ("Ubah transfer yang sudah selesai", "Form", "— (ditolak)",
      C("StockMoveLine.write/create") + " mengunci jumlah, barang, lokasi pada transfer selesai.",
      Q("A finished stock move cannot be changed. Record a return or a stock adjustment instead.")),
     (B("Periksa Ketersediaan") + " · " + B("Batal"), "Header (bawaan)", "Gudang, Direktur", "Perilaku standar Odoo, tidak diubah.", "—"),
   ],
   "notes": "Activity " + Q("Prepare material") + " dari Menang (SPK) ditempel di pengiriman ini, karena gudang tidak bisa membuka proyek berprivasi pengikut."},

  {"group": "D. Gudang & Barang", "title": "Inventaris Fisik (penyesuaian stok)",
   "path": "Inventaris → Operasi → Inventaris Fisik",
   "access": "Gudang dan Direktur (hak stok).",
   "src": "aecore/views/stock_views.xml · models/stock.py (StockQuant, StockInventoryAdjustmentName)",
   "shots": [("R2-TC-INV-01.png", "Tombol Terapkan per baris membuka dialog Penyesuaian Stok dengan alasan wajib", "d")],
   "buttons": [
     (B("Terapkan") + " (per baris)", "Baris daftar", "Gudang, Direktur",
      "Tombol bawaan disembunyikan, diganti " + C("action_aecore_apply_with_reason()") + " yang membuka dialog alasan.",
      "Dialog <i>Penyesuaian Stok</i> terbuka; kolom alasan kosong dan wajib (" + C("inventory_adjustment_name") + ")."),
     (B("Terapkan") + " (dialog)", "Popup", "Gudang, Direktur",
      C("StockQuant._apply_inventory()") + " memeriksa alasan untuk semua jalur penyesuaian (baris, header, form produk).",
      "Stok disesuaikan dengan alasan tercatat. Tanpa alasan: " + Q("Write the reason for this stock adjustment first.")),
   ]},

  {"group": "D. Gudang & Barang", "title": "Barang di bawah stok minimum & Daftar Barang",
   "path": "AECore → Barang di bawah stok minimum (Gudang) · AECore → Direktur → Barang di bawah stok minimum",
   "access": "Gudang dan Direktur.",
   "src": "aecore/views/product_views.xml · models/product.py",
   "shots": [("26-gudang-stok-di-bawah-minimum.png", "Barang di bawah stok minimum (baris merah)", "d"),
             ("27-barang-daftar.png", "Daftar barang dengan kolom Stok minimum", "d")],
   "buttons": [
     ("Filter <i>Di bawah minimum</i>", "Pencarian", "Gudang, Direktur",
      "Field hitung " + C("below_min") + " = stok total < " + C("min_stock") + " (" + C("_search_below_min") + ").",
      "Hanya barang yang kurang dari minimum, ditandai merah."),
     ("Kolom Stok minimum / Harga jual (form barang)", "Form", "Gudang, Direktur",
      "Perubahan dicatat di chatter (tracking).",
      "Harga negatif: " + Q("Price cannot be negative.") + " Kode ganda: " + Q("Item code must be unique.")),
   ]},

  {"group": "E. Keuangan", "title": "Form Faktur (Tagihan)",
   "path": "Form proyek → Catat tagihan → form faktur (aplikasi Penagihan)",
   "access": "Keuangan dan Direktur.",
   "src": "aecore/models/account_move.py · aecore_billing/models/account_move.py · aecore/views/account_views.xml",
   "shots": [("29-keuangan-faktur-lunas.png", "Faktur berstatus Lunas (tombol Kirim, Cetak, Nota Kredit, Reset ke Draft)", "d")],
   "buttons": [
     (B("Konfirmasi"), "Header (bawaan + override)", "Keuangan, Direktur",
      C("AccountMove.action_post()") + " (aecore): proyek BAST ditandatangani → Ditagih. aecore_billing: simpan PDF resmi, kirim tagihan ke PIC klien via Telegram.",
      "Nomor INV/…; proyek <b>Ditagih</b>; PIC menerima nomor, total, jatuh tempo, rekening, dan tautan PDF. Tanpa rekening bank penerima: "
      "tidak dikirim, keuangan mendapat activity untuk mengisi rekening lalu memposting ulang."),
     (B("Bayar"), "Header (bawaan + hook)", "Keuangan, Direktur",
      "Catat pembayaran standar Odoo; saat lunas " + C("_invoice_paid_hook()") + " berjalan.",
      "Faktur <b>Lunas</b>; proyek otomatis <b>Selesai</b>; pesan Telegram <i>lunas & proyek selesai</i> ke PIC klien dan keuangan."),
     ("Harga satuan", "Form / PDF", "—", "Widget monetary di baris dan PDF (DEF-008).", "Harga satuan tampil dalam Rupiah."),
   ]},

  {"group": "F. Administrasi", "title": "Pengguna & Peran AECore",
   "path": "Pengaturan → Pengguna & Perusahaan → Pengguna → buka pengguna",
   "access": "Direktur (admin sistem). Marketing/Gudang hanya membaca.",
   "src": "aecore/views/res_users_views.xml · models/res_users.py (ROLE_GROUPS, HOME_ACTION)",
   "shots": [("30-pengguna-peran-aecore.png", "Form pengguna: kolom Peran AECore", "d")],
   "buttons": [
     (B("Simpan") + " (ubah Peran AECore)", "Form", "Direktur",
      C("_aecore_sync_role()") + ": ganti seluruh grup sesuai peran (" + C("Command.set") + "), atur halaman pertama, matikan OdooBot.",
      "Menu dan hak akses berubah sesuai peran. Direktur yang mengubah perannya sendiri: " + Q("You cannot remove your own direktur role.")),
   ]},

  {"group": "G. Integrasi Telegram & Billing", "title": "Telegram: Preferensi, Kontak, Pengaturan, Antrean",
   "path": "Avatar → Preferensi saya · Kontak → tab Telegram · Pengaturan → Telegram · AECore → Direktur → Antrean Telegram",
   "access": "Preferensi: setiap peran untuk akunnya sendiri. Tab Kontak: Direktur, Marketing. Pengaturan: admin sistem. Antrean: Direktur (baca saja).",
   "src": "aecore_telegram/views/*.xml · aecore_telegram/models/*.py · aecore_billing/models/telegram.py",
   "shots": [],
   "buttons": [
     (B("Hubungkan Telegram"), "Form (Preferensi saya)", "Semua peran (akun sendiri)",
      C("ResUsers.action_telegram_link()") + ": buat token sekali pakai lalu buka t.me/&lt;bot&gt;?start=&lt;token&gt;.",
      "Setelah menekan Start di Telegram, akun terhubung dan activity AECore dikirim ke chat. Akun orang lain ditolak."),
     (B("Putuskan"), "Form (Preferensi saya)", "Semua peran (akun sendiri)",
      C("action_telegram_unlink()") + " dengan konfirmasi " + Q("Stop receiving AECore messages on Telegram?"),
      "Chat ID dan token dihapus; pesan tidak dikirim lagi."),
     (B("Buat link Telegram"), "Tab Telegram (form kontak)", "Direktur, Marketing",
      C("ResPartner.action_telegram_invite()") + ": token sekali pakai untuk PIC klien; link tampil untuk disalin ke WhatsApp.",
      "PIC menerima perubahan tahap proyek, tagihan, dan bisa /status. Peran lain: " +
      Q("Only direktur and marketing can create Telegram links for contacts.") + " Username bot kosong: " + Q("Fill in the bot username in Settings first.")),
     (B("Tes kirim"), "Pengaturan (blok Telegram)", "Admin sistem (Direktur)",
      C("action_aecore_telegram_test()") + ": simpan isian, antrekan dan langsung kirim satu pesan tes.",
      "Notifikasi hijau <i>terkirim</i> atau merah dengan alasan gagal."),
     ("Antrean Telegram (daftar)", "List read-only", "Direktur",
      "Model " + C("aecore.telegram.message") + "; cron kirim tiap 1 menit, maks. 5 percobaan.",
      "Status Antre / Terkirim / Gagal beserta errornya. Telegram mati tidak menggagalkan transaksi Odoo."),
     ("Bot: /start, /status [SPK], kirim foto/PDF bukti transfer", "Chat Telegram", "PIC klien & staf terhubung",
      "Cron baca pesan tiap 1 menit (" + C("_cron_poll") + "). Bukti transfer: " + C("aecore_billing _receive_proof()") +
      " — JPG/PNG/PDF ≤ 10 MB, tipe dibaca dari isi file, faktur dipilih lewat caption atau tombol.",
      "Bukti dilampirkan ke faktur dan keuangan mendapat activity " + Q("Check transfer proof") + "; <b>tidak pernah melunasi otomatis</b>."),
   ],
   "notes": "Screenshot halaman Telegram tidak disertakan: belum ada di repo, dan halaman Pengaturan menampilkan field token bot."},
]

# ---------------------------------------------------------------------------------------------------------
# BAGIAN 2 — ALUR DEMO (urutan dan data dari docs/laporan/DEMO_SIDANG.md)
# ---------------------------------------------------------------------------------------------------------
FLOW = [
  {"title": "Buat prospek", "shots": [("07-crm-pipeline-prospek.png", "CRM → Pipeline", "d")],
   "pelaku": "<b>Marketing</b> (didemokan dengan akun direktur). Belum ada role lain yang terdampak.",
   "apa": "Mencatat calon proyek <i>Pemasangan AC ruang ICU baru</i> untuk RS Medika Timur.",
   "untuk": "Semua peluang tercatat di satu pipeline dengan riwayat yang bisa ditelusuri, bukan di chat atau buku catatan.",
   "klik": ["CRM → Pipeline → " + B("Baru") + ", isi judul dan pelanggan, lalu simpan.",
            "Demo aturan: seret kartu ke <i>Sudah ditawar</i>, lalu ke <i>Menang</i>.",
            "Seret kartu ke <i>Layak</i>."],
   "hasil": ["Prospek di tahap <b>Baru</b>; Tanggal kontak terisi otomatis.",
             "Lompat tahap ditolak: " + Q("Lead cannot move from %(old)s to %(new)s."),
             "Tahap <b>Layak</b> berhasil (" + C("crm.py write()") + ", " + C("rules.LEAD_NEXT") + ")."]},
  {"title": "Jadwalkan survei", "shots": [("08-crm-form-prospek-riwayat.png", "Form prospek dengan chatter riwayat", "d")],
   "pelaku": "<b>Marketing</b> menjadwalkan; <b>Teknik</b> (Dedi) menerima activity.",
   "apa": "Menugaskan teknisi untuk survei lokasi.",
   "untuk": "Penawaran dibuat dari kondisi lapangan nyata (BR-CRM-3/4).",
   "klik": ["Buka prospek → " + B("Jadwalkan survei") + ".", "Pilih teknisi <i>Dedi Kurniawan</i> (hanya user teknik yang muncul) dan tanggal → " + B("Simpan") + "."],
   "hasil": ["Survei <b>Terjadwal</b>; prospek otomatis <b>Survei dijadwalkan</b>.",
             "Activity " + Q("Site survey") + " untuk Dedi (diteruskan ke Telegram bila terhubung); chatter prospek mencatat jadwal."]},
  {"title": "Isi hasil survei", "shots": [("R2-TC-CRM-02.png", "Survei saya di HP teknisi", "p"), ("10-survei-form.png", "Form survei setelah hasil diisi", "d")],
   "pelaku": "<b>Teknik</b> (Dedi, dari HP). Marketing melihat hasilnya di prospek.",
   "apa": "Mengisi hasil survei lokasi.",
   "untuk": "Kebutuhan teknis tercatat sebagai dasar penawaran, dan teknisi tidak bisa mengubah jadwal atau penugasan.",
   "klik": ["AECore → Survei saya → buka survei.", "Isi <i>Hasil survei</i> → " + B("Simpan") + ".", "Demo: coba ubah Teknisi atau Tanggal."],
   "hasil": ["Status <b>Selesai</b>; prospek otomatis <b>Sudah disurvei</b>; activity survei selesai; chatter prospek berisi hasil.",
             "Kolom lain terkunci; via API ditolak: " + Q("Technicians can only fill in the survey result.")]},
  {"title": "Buat penawaran dan ajukan persetujuan", "shots": [("12-penawaran-menunggu-persetujuan.png", "Penawaran Menunggu persetujuan", "d")],
   "pelaku": "<b>Marketing</b> membuat dan mengajukan; <b>Direktur</b> menerima activity persetujuan.",
   "apa": "Menyusun penawaran harga dan mengirimkannya ke direktur.",
   "untuk": "Harga ke klien selalu melewati persetujuan direktur (BR-SAL-5/6).",
   "klik": ["Di prospek → " + B("Penawaran Baru") + ".", "Demo: " + B("Ajukan persetujuan") + " tanpa baris.",
            "Tambah DAI-FTKC35 × 2 dan JS-PSG-SPLIT × 2 → " + B("Ajukan persetujuan") + "."],
   "hasil": ["Penawaran <i>UBP/Q/2026/… v1</i>; prospek otomatis <b>Sudah ditawar</b>.",
             "Tanpa baris: " + Q("Add at least one line first."),
             "Status <b>Menunggu persetujuan</b>; baris <i>Pekerjaan HVAC (jasa)</i> Rp 0 ditambahkan; activity " + Q("Approve quotation") + " ke direktur."]},
  {"title": "Persetujuan direktur dan versi penawaran",
   "shots": [("01-direktur-menunggu-persetujuan.png", "AECore → Direktur → Menunggu persetujuan", "d"), ("13-penawaran-disetujui.png", "Penawaran Disetujui", "d")],
   "pelaku": "<b>Direktur</b> menyetujui; <b>Marketing</b> membuat versi baru dan menandai terkirim.",
   "apa": "Memeriksa harga, merevisi lewat versi baru, lalu menyetujui.",
   "untuk": "Revisi tidak menimpa dokumen lama; jejak harga tiap versi tetap ada (US-SAL-2).",
   "klik": ["Buka <i>Menunggu persetujuan</i> → penawaran.", "Demo: ubah jumlah baris.",
            B("Buat versi baru") + " → ubah harga → " + B("Ajukan persetujuan") + ".",
            "Menunggu persetujuan → v2 → " + B("Setujui") + " (atau " + B("Tolak") + " / " + B("Kembalikan ke draf") + ").",
            B("Tandai terkirim") + "."],
   "hasil": ["Baris terkunci: " + Q("This quotation is locked. Create a new version to change it."),
             "v2 dibuat, v1 tetap utuh dan read-only.",
             "Status <b>Disetujui</b>, tercatat oleh siapa dan kapan; activity persetujuan selesai.",
             "Marketing tidak melihat tombol Setujui; lewat API: " + Q("Only the direktur can approve.")]},
  {"title": "Menang (SPK)", "shots": [("14-penawaran-wizard-menang-spk.png", "Wizard Menang (SPK)", "d")],
   "pelaku": "<b>Marketing</b> menjalankan; <b>Direktur</b> mendapat tugas tim; <b>Gudang</b> mendapat tugas material.",
   "apa": "Mencatat SPK/PO dari klien dan mengubah penawaran menjadi proyek.",
   "untuk": "Satu klik menggantikan banyak entri manual; semua dokumen lahir konsisten dalam satu transaksi (BR-SAL-7, AC-SAL-5).",
   "klik": ["Form penawaran v2 → " + B("Menang (SPK)") + ".",
            "Isi Nomor SPK <i>SPK/RSMT/2026/007</i> (sudah dipakai), Target hari 7, Jenis layanan Instalasi → " + B("Simpan SPK dan buat proyek") + ".",
            "Ganti ke <i>SPK/RSMT/2026/012</i> → " + B("Simpan SPK dan buat proyek") + "."],
   "hasil": ["SPK ganda: " + Q("This SPK number is already used.") + " Semua dibatalkan.",
             "Penawaran jadi pesanan; prospek <b>Menang</b>; proyek <i>SPK/RSMT/2026/012 · RS Medika Timur</i> tahap <b>Baru</b>; pengiriman JKT/OUT/… dibuat.",
             "Activity " + Q("Assign the project team") + " (direktur) dan " + Q("Prepare material") + " (gudang)."]},
  {"title": "Tim proyek dan persiapan material", "shots": [("17-proyek-form.png", "Form proyek, tab Tim", "d")],
   "pelaku": "<b>Direktur</b> mengisi tim; <b>Marketing/Gudang</b> memulai persiapan; <b>Teknik</b> (Dedi, Rizky) mendapat akses proyek; PIC klien menerima pesan tahap.",
   "apa": "Menentukan teknisi dan masuk ke persiapan material.",
   "untuk": "Teknisi hanya melihat proyek tempat mereka ditugaskan (AC-PRJ-1, US-PRJ-2).",
   "klik": ["Tab <i>Tim</i>: isi Teknisi Dedi Kurniawan dan Rizky Pratama → " + B("Simpan") + ".", B("Mulai persiapan material") + "."],
   "hasil": ["Anggota otomatis jadi pengikut, proyek muncul di <i>Proyek saya</i> mereka. Non-direktur: " + Q("Only the direktur assigns the team."),
             "Tahap <b>Persiapan material</b>; pesan Telegram perubahan tahap ke PIC klien yang terhubung."]},
  {"title": "Material keluar dan aturan stok",
   "shots": [("24-gudang-pengeluaran-material.png", "Form transfer pengeluaran material", "d"),
             ("R2-TC-INV-01.png", "Dialog alasan penyesuaian stok", "d"), ("26-gudang-stok-di-bawah-minimum.png", "Barang di bawah stok minimum", "d")],
   "pelaku": "<b>Gudang</b> (didemokan oleh direktur lewat Inventaris). Teknik melihat hasilnya di tab Material.",
   "apa": "Mengeluarkan material proyek dan menunjukkan pencegahan stok minus.",
   "untuk": "Stok di sistem selalu sama dengan fisik; tidak ada pengeluaran melebihi stok (BR-INV-3).",
   "klik": ["Buka JKT/OUT/… proyek baru → " + B("Validasi") + ".",
            "Demo: buka JKT/OUT/00007 (DAI-FTKC50 × 5, stok 1) → " + B("Validasi") + ".",
            "Buka <i>Barang di bawah stok minimum</i>.",
            "Demo: Inventaris Fisik → ubah jumlah → " + B("Terapkan") + " tanpa alasan."],
   "hasil": ["DAI-FTKC35 keluar 2 (stok 10 → 8); kolom Dikeluarkan di proyek bertambah.",
             "Ditolak sebelum ada yang bergerak: " + Q("Not enough stock of %(item)s in %(loc)s: %(have)s available, %(need)s requested."),
             "DAI-FTKC50 (1 < 2) dan REF-R410A (19 < 20) tampil merah.",
             Q("Write the reason for this stock adjustment first.") + " Sumber: " + C("aecore/models/stock.py") + " (bukan modul OCA)."]},
  {"title": "Mulai pekerjaan dan laporan lapangan",
   "shots": [("R2-TC-PRJ-02.png", "HP teknisi: tombol Lapor progres", "p"), ("19-proyek-laporan-progres.png", "Tab Laporan progres", "d"),
             ("18-proyek-material.png", "Tab Material", "d")],
   "pelaku": "<b>Marketing/Gudang</b> memulai; <b>Teknik</b> melapor dari HP; <b>Direktur</b> memantau (proyek berisiko bila terlambat atau ada keluhan).",
   "apa": "Memulai pekerjaan, melaporkan progres dengan foto, dan mencatat keluhan.",
   "untuk": "Kemajuan lapangan terlihat real-time tanpa telepon; keterlambatan dihitung otomatis.",
   "klik": [B("Mulai pekerjaan") + " (akun direktur).",
            "Akun Dedi (HP): Proyek saya → proyek → " + B("Lapor progres") + ": 60%, catatan, foto → " + B("Kirim laporan") + ".",
            "Tab <i>Material</i>.", B("Catat keluhan") + ": sumber Klien, deskripsi → " + B("Catat keluhan") + "."],
   "hasil": ["Tahap <b>Dikerjakan</b>, tanggal mulai hari ini. Tanpa tim: " + Q("Add at least one technician to the team first."),
             "Laporan muncul di tab Laporan progres. Tombol ini tidak ada di akun direktur.",
             "Tabel Rencana / Dikeluarkan / Terpakai / Selisih dan % material terpakai.",
             "Keluhan <b>Terbuka</b>; proyek masuk <i>Proyek berisiko</i>."]},
  {"title": "BAST", "shots": [("21-proyek-wizard-bast.png", "Wizard Isi BAST", "d")],
   "pelaku": "<b>Teknik</b> (anggota tim) atau <b>Direktur</b>; <b>Keuangan</b> menerima activity.",
   "apa": "Mencatat Berita Acara Serah Terima yang sudah ditandatangani klien.",
   "untuk": "Penagihan hanya boleh setelah pekerjaan diserahterimakan (BR-PRJ-8/9).",
   "klik": ["Form proyek → " + B("Isi BAST") + ".", "Nomor <i>BAST/RSMT/2026/012</i>, tanggal besok → " + B("Simpan BAST") + ".",
            "Tanggal hari ini, lampirkan scan → " + B("Simpan BAST") + "."],
   "hasil": [Q("BAST date cannot be later than today."),
             "Tahap <b>BAST ditandatangani</b>; activity " + Q("Ready to invoice") + " ke keuangan; proyek tampil di <i>Siap ditagih</i>."]},
  {"title": "Tagihan, Telegram, dan pembayaran",
   "shots": [("28-keuangan-siap-ditagih.png", "AECore → Siap ditagih", "d"), ("22-proyek-bast-dan-tagihan.png", "Tab BAST dan tagihan", "d"),
             ("29-keuangan-faktur-lunas.png", "Faktur Lunas", "d")],
   "pelaku": "<b>Keuangan</b> (atau Direktur); <b>PIC klien</b> lewat Telegram; proyek ditutup otomatis.",
   "apa": "Membuat dan memposting tagihan, menerima bukti transfer, mencatat pembayaran.",
   "untuk": "Tagihan sampai ke klien seketika; status proyek mengikuti status pembayaran tanpa input ganda.",
   "klik": ["Form proyek → " + B("Catat tagihan") + ".", "Form faktur → " + B("Konfirmasi") + ".",
            "PIC mengirim foto bukti transfer di Telegram (memilih faktur bila ada beberapa yang terbuka).",
            "Periksa activity <i>Cek bukti transfer</i> dan lampirannya → " + B("Bayar") + "."],
   "hasil": ["Draf faktur terbuka (gerbang BAST: " + Q("Record the BAST before invoicing.") + ").",
             "Nomor INV/…; proyek <b>Ditagih</b>; PIC menerima nomor, total, jatuh tempo, rekening dan tautan PDF.",
             "Bukti terlampir di faktur; activity " + Q("Check transfer proof") + " ke keuangan; faktur <b>tidak</b> dilunasi otomatis.",
             "Faktur <b>Lunas</b>; proyek otomatis <b>Selesai</b>; pesan lunas ke PIC dan keuangan."]},
  {"title": "/status dari klien", "shots": [],
   "pelaku": "<b>PIC klien</b> di Telegram (bukan akun Odoo).",
   "apa": "Menanyakan status proyek lewat bot.",
   "untuk": "Klien tidak perlu menelepon untuk tahu posisi pekerjaan; data dibatasi ke perusahaannya sendiri (BR-INT-3).",
   "klik": ["Di chat bot ketik <i>/status</i> atau <i>/status SPK/RSMT/2026/012</i>."],
   "hasil": ["Daftar proyek aktif perusahaan PIC beserta tahapnya (dan keterlambatan bila ada). SPK perusahaan lain dijawab tidak ditemukan."]},
  {"title": "Rekap direktur",
   "shots": [("02-direktur-proyek-berisiko.png", "Proyek berisiko", "d"), ("04-direktur-proyek-selesai.png", "Proyek selesai", "d"),
             ("05-direktur-prospek-per-status.png", "Prospek per status (pivot)", "d")],
   "pelaku": "<b>Direktur</b>.",
   "apa": "Meninjau proyek berisiko, aktif, selesai, dan rekap prospek.",
   "untuk": "Keputusan berbasis data: proyek mana yang perlu perhatian, sumber prospek mana yang menghasilkan.",
   "klik": ["AECore → Direktur → Proyek berisiko / Proyek aktif / Proyek selesai.", "Prospek per status / Prospek per sumber referensi.",
            "Buka proyek demo → chatter."],
   "hasil": ["Proyek GMS terlambat 8 hari dengan keluhan terbuka.", "Pivot dan grafik prospek per tahap/sumber, termasuk yang gagal.",
             "Jejak lengkap: SPK, tim, material, progres, BAST, tagihan, lunas."]},
]

# ---------------------------------------------------------------------------------------------------------
# LAMPIRAN
# ---------------------------------------------------------------------------------------------------------
Y, N, M = "✔", "–", "✔*"
MATRIX_HEAD = ["Tombol / aksi", "Direktur", "Marketing", "Gudang", "Teknik", "Keuangan"]
MATRIX = [
  ("Jadwalkan survei", Y, Y, N, N, N), ("Isi hasil survei", Y, Y, N, M, N),
  ("Penawaran Baru / Ajukan persetujuan", Y, Y, N, N, N), ("Setujui / Tolak / Kembalikan ke draf", Y, N, N, N, N),
  ("Buat versi baru / Tandai terkirim / Menang (SPK)", Y, Y, N, N, N), ("Isi tim proyek", Y, N, N, N, N),
  ("Mulai persiapan material / Mulai pekerjaan", Y, Y, Y, N, N), ("Validasi / Retur pengiriman", Y, "baca", Y, N, N),
  ("Terapkan penyesuaian stok (dengan alasan)", Y, N, Y, N, N), ("Lapor progres", N, N, N, M, N),
  ("Isi BAST", Y, N, N, M, N), ("Catat keluhan / Tandai selesai", Y, Y, N, M, N),
  ("Catat tagihan / Konfirmasi / Bayar", Y, N, N, N, Y), ("Ubah Peran AECore pengguna", Y, N, N, N, N),
  ("Buat link Telegram (kontak)", Y, Y, N, N, N), ("Hubungkan / Putuskan Telegram (akun sendiri)", Y, Y, Y, Y, Y),
  ("Lihat penawaran & harga", Y, Y, N, N, N), ("Lihat proyek", "semua", "semua", "semua", "anggota", "dari BAST"),
]

SCENARIOS = [
  ("Lompat tahap prospek", "Marketing", "Seret kartu Baru → Sudah ditawar", Q("Lead cannot move from %(old)s to %(new)s."), "crm.py write()"),
  ("Menang tanpa SPK", "Marketing", "Seret kartu ke Menang", Q('A lead is won only through "Win (SPK)" on its quotation.'), "crm.py write()"),
  ("Survei sebelum Layak", "Marketing", "Jadwalkan survei untuk prospek Baru (form Survei → Baru)", Q("A survey can only be scheduled for a qualified lead."), "site_survey.py create()"),
  ("Teknisi ubah jadwal", "Teknik", "Ubah Teknisi/Tanggal di survei", Q("Technicians can only fill in the survey result."), "site_survey.py write()"),
  ("Ajukan tanpa barang", "Marketing", "Ajukan persetujuan pada penawaran kosong", Q("Add at least one line first."), "sale.py action_submit_approval()"),
  ("Edit setelah diajukan", "Marketing", "Ubah jumlah baris penawaran yang menunggu", Q("This quotation is locked. Create a new version to change it."), "sale.py _aecore_check_editable()"),
  ("Marketing menyetujui", "Marketing", "Cari tombol Setujui", "Tombol tidak tampil; via API " + Q("Only the direktur can approve."), "sale_views.xml groups, sale.py"),
  ("Batal tanpa alasan", "Marketing", "Batal penawaran dengan Alasan kalah kosong", Q("Fill in the lost reason first."), "sale.py _action_cancel()"),
  ("SPK ganda", "Marketing", "Menang (SPK) dengan nomor yang sudah dipakai", Q("This SPK number is already used.") + " (semua rollback)", "win_wizard.py, sale.py constraint"),
  ("Buat proyek manual", "Direktur", "Project → Baru", Q('A project is created only through "Win (SPK)" on a quotation, not by hand.'), "project.py create()"),
  ("Mulai tanpa tim", "Direktur", "Mulai pekerjaan sebelum tim diisi", Q("Add at least one technician to the team first."), "project.py _aecore_check_stage()"),
  ("Stok minus", "Gudang", "Validasi JKT/OUT/00007 (perlu 5, stok 1)", Q("Not enough stock of %(item)s in %(loc)s: %(have)s available, %(need)s requested."), "stock.py _action_done()"),
  ("Penyesuaian tanpa alasan", "Gudang", "Inventaris Fisik → Terapkan, alasan kosong", Q("Write the reason for this stock adjustment first."), "stock.py _apply_inventory()"),
  ("Retur berlebih", "Gudang", "Retur melebihi jumlah yang dikeluarkan", Q("Cannot return more than the project holds (%(left)s)."), "stock.py _create_return()"),
  ("Teknisi bukan anggota", "Teknik", "Lapor progres di proyek orang lain", "Proyek tidak terlihat; via API " + Q("Only technicians on this project can report on it."), "project_update.py create(), rules.xml"),
  ("BAST tanggal besok", "Teknik/Direktur", "Isi BAST dengan tanggal setelah hari ini", Q("BAST date cannot be later than today."), "bast_wizard.py"),
  ("Tagih sebelum BAST", "Keuangan", "Catat tagihan sebelum BAST", "Proyek belum terlihat; via API " + Q("Record the BAST before invoicing."), "sale.py _create_invoices(), rules.xml"),
  ("Akses lintas peran", "Gudang/Teknik/Keuangan", "Buka /odoo/sales lewat URL", "Tidak ada aplikasi Penjualan; data penawaran kosong (Akses Eror)", "rules.xml rule_sale_order_roles"),
  ("Cabut peran sendiri", "Direktur", "Ubah Peran AECore akun sendiri", Q("You cannot remove your own direktur role."), "res_users.py write()"),
]
EXTRA_SHOTS = [("R2-TC-PRJ-01.png", "Bukti BBT: membuat proyek manual ditolak (Operasi Tidak Valid)"),
               ("TC-SAL-02.png", "Bukti BBT: peran lain membuka penawaran → Akses Eror")]
