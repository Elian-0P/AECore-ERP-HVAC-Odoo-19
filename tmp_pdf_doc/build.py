import pathlib, sys, re
from datetime import date

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "lib"))
from PIL import Image
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

from content import CATALOG, FLOW, ROLES, MATRIX_HEAD, MATRIX, SCENARIOS, EXTRA_SHOTS

ROOT = HERE.parent
BULAN = 'Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember'.split()
OUT = ROOT / "docs" / "AECore_Panduan_Tombol_dan_Alur_Demo.pdf"
IMG = HERE / "img"
IMG.mkdir(exist_ok=True)
SRC_DIRS = [ROOT / "docs" / "screenshots", ROOT / "docs" / "bbt_evidence"]


def img(name):
    """PNG -> JPEG (q88) for a smaller PDF; returns the relative path."""
    src = next(d / name for d in SRC_DIRS if (d / name).exists())
    dst = IMG / (src.stem + ".jpg")
    if not dst.exists():
        Image.open(src).convert("RGB").save(dst, quality=88, optimize=True)
    return "img/" + dst.name


def figure(name, caption, kind, label):
    src_dir = "docs/screenshots" if (ROOT / "docs/screenshots" / name).exists() else "docs/bbt_evidence"
    return (f'<figure class="{kind}"><img src="{img(name)}"><figcaption><b>{label}.</b> {caption} '
            f'<span class="src">({src_dir}/{name})</span></figcaption></figure>')


def figures(shots, prefix):
    if not shots:
        return '<div class="noshot">Belum ada screenshot untuk halaman ini (lihat catatan).</div>'
    phones = [s for s in shots if s[2] == "p"]
    desks = [s for s in shots if s[2] == "d"]
    html, n = "", 0
    for s in desks:
        n += 1
        html += figure(*s, f"Gambar {prefix}.{n}")
    if phones:
        html += '<div class="phones">'
        for s in phones:
            n += 1
            html += figure(*s, f"Gambar {prefix}.{n}")
        html += "</div>"
    return html


toc = []  # (level, anchor, text)


def h(level, anchor, text):
    toc.append((level, anchor, text))
    return f'<h{level} id="{anchor}">{text}</h{level}>'


def build_html(pages):
    toc.clear()
    body = []
    # ---- sampul
    body.append(f"""
<section class="cover">
  <div class="kicker">Dokumentasi Capstone · Persiapan Sidang &amp; Demo</div>
  <h1 class="title">Panduan Fungsi Tombol &amp; Alur Demo</h1>
  <div class="subtitle">Sistem AECore (Odoo 19 Community)</div>
  <div class="obj">PT Unggul Bayu Pratama — kontraktor HVAC (instalasi, servis, pengadaan AC)</div>
  <table class="meta">
    <tr><th>Modul kustom</th><td><code>aecore</code> (prospek → survei → penawaran → proyek → BAST → tagihan, stok),
      <code>aecore_telegram</code> (notifikasi &amp; bot), <code>aecore_billing</code> (tagihan &amp; bukti transfer via Telegram)</td></tr>
    <tr><th>Sumber isi</th><td>Kode di <code>custom_addons/</code> (views, models, wizards, security) dan terjemahan
      <code>i18n/id.po</code>; urutan demo dari <code>docs/laporan/DEMO_SIDANG.md</code></td></tr>
    <tr><th>Screenshot</th><td><code>docs/screenshots/</code> dan <code>docs/bbt_evidence/</code> (database demo, UI bahasa Indonesia)</td></tr>
    <tr><th>Tanggal</th><td>{date.today().day} {BULAN[date.today().month - 1]} {date.today().year}</td></tr>
  </table>
</section>""")
    # ---- daftar isi (diisi dari pass pertama)
    body.append('<section class="toc"><h2 class="notoc">Daftar Isi</h2><table>' + "".join(
        f'<tr class="l{lv}"><td><a href="#{a}">{t}</a></td><td class="pg">{pages.get(a, "…")}</td></tr>'
        for lv, a, t in TOC_SKELETON) + "</table></section>")

    # ---- ringkasan
    body.append('<section class="brk">' + h(2, "ringkasan", "Ringkasan Objek dan Peran Pengguna") + """
<p>PT Unggul Bayu Pratama mengerjakan instalasi, perawatan, perbaikan, dan pengadaan sistem AC untuk rumah sakit, bank,
dan gedung perkantoran. AECore menyatukan seluruh alur kerja dalam satu sistem: prospek dicatat marketing, disurvei
teknisi, ditawarkan setelah disetujui direktur, dimenangkan dengan SPK menjadi proyek, material dikeluarkan gudang,
pekerjaan dilaporkan teknisi dari HP, diserahterimakan dengan BAST, lalu ditagih dan dilunasi oleh keuangan.
Klien menerima status proyek dan tagihan lewat Telegram.</p>
<p>Setiap pengguna punya satu <b>Peran AECore</b>. Saat peran disimpan, <code>res_users._aecore_sync_role()</code>
mengganti seluruh grup Odoo pengguna sesuai peran dan menentukan halaman pertama setelah login.</p>
<table class="grid"><tr><th>Peran</th><th>Grup Odoo (security/groups.xml, res_users.py)</th><th>Halaman pertama</th><th>Tugas utama</th></tr>"""
        + "".join(f"<tr><td><b>{r}</b></td><td class='small'>{g}</td><td>{hm}</td><td>{t}</td></tr>" for r, g, hm, t in ROLES)
        + """</table>
<h3 class="notoc">Alur status yang dijaga sistem (aecore/rules.py)</h3>
<div class="flowline"><b>Prospek:</b> Baru → Layak → Survei dijadwalkan → Sudah disurvei → Sudah ditawar → (Negosiasi) → Menang<br>
<b>Penawaran:</b> Belum diajukan → Menunggu persetujuan → Disetujui → (Terkirim) → Pesanan lewat Menang (SPK)<br>
<b>Proyek:</b> Baru → Persiapan material → Dikerjakan → BAST ditandatangani → Ditagih → Selesai</div>
<p class="small">Cara membaca tabel tombol: <b>Jenis</b> = Header (tombol di bar atas form), Smart (tombol statistik),
Form (di dalam sheet/kolom), Baris (tombol di baris daftar atau kartu), Wizard/Popup (dialog). <i>Bawaan</i> berarti
tombol standar Odoo yang perilakunya diubah atau dibatasi oleh AECore. Teks dalam tanda kutip adalah pesan persis di
layar (dari <code>id.po</code>). Direktur mewarisi semua hak Marketing (<code>group_direktur</code> mengimplikasikan
<code>group_marketing</code>).</p>
</section>""")

    # ---- bagian 1
    part1 = ('<div class="part">' + h(1, "bagian1", "Bagian 1 — Katalog Fungsi Tombol per Halaman") +
                f"<p>{len(CATALOG)} halaman, dikelompokkan per modul. Setiap halaman berisi screenshot, akses, sumber kode, dan tabel tombol.</p></div>")
    group = None
    for i, pg in enumerate(CATALOG, 1):
        html = ['<section class="brk page">' + (part1 if i == 1 else "")]
        if pg["group"] != group:
            group = pg["group"]
            html.append(f'<div class="group">{group}</div>')
        html.append(h(2, f"k{i}", f"1.{i} {pg['title']}"))
        html.append(f'<table class="info"><tr><th>Menu / path</th><td>{pg["path"]}</td></tr>'
                    f'<tr><th>Akses</th><td>{pg["access"]}</td></tr>'
                    f'<tr><th>Sumber kode</th><td><code>{pg["src"]}</code></td></tr></table>')
        html.append(figures(pg["shots"], f"1.{i}"))
        html.append('<table class="grid btns"><thead><tr><th>No</th><th>Label Tombol</th><th>Jenis</th><th>Role yang Berhak</th>'
                    '<th>Fungsi &amp; Cara Kerja (Method)</th><th>Hasil / Validasi</th></tr></thead>')
        for n, (lbl, kind, role, fn, res) in enumerate(pg["buttons"], 1):
            html.append(f"<tr><td>{n}</td><td>{lbl}</td><td>{kind}</td><td>{role}</td><td>{fn}</td><td>{res}</td></tr>")
        html.append("</table>")
        if pg.get("notes"):
            html.append(f'<p class="note">Catatan: {pg["notes"]}</p>')
        html.append("</section>")
        body.append("".join(html))

    # ---- bagian 2
    part2 = ('<div class="part">' + h(1, "bagian2", "Bagian 2 — Alur Demo End-to-End") + """
<p>Satu kasus baru dari prospek sampai lunas, mengikuti <code>docs/laporan/DEMO_SIDANG.md</code>. Data kasus:
klien <b>RS Medika Timur</b> (PIC dr. Yusuf Hakim), prospek <i>Pemasangan AC ruang ICU baru</i>, barang DAI-FTKC35 × 2
dan JS-PSG-SPLIT × 2 (total Rp 15.800.000 sebelum pajak), SPK <i>SPK/RSMT/2026/012</i>, target 7 hari, teknisi
Dedi + Rizky, BAST <i>BAST/RSMT/2026/012</i>. Hampir semua langkah bisa dilakukan akun direktur; <b>Lapor progres</b>
harus dari akun teknisi (jendela HP 375 px).</p>
<p class="small">Screenshot berasal dari data demo yang sudah ada, sehingga nomor dokumen di gambar bisa berbeda dari data kasus di atas;
yang ditunjukkan adalah halaman dan tombolnya.</p></div>""")
    for i, st in enumerate(FLOW, 1):
        html = ['<section class="brk step">' + (part2 if i == 1 else ""), h(2, f"f{i}", f"Langkah {i} — {st['title']}"), figures(st["shots"], f"2.{i}")]
        html.append('<table class="five">')
        html.append(f'<tr><th>1. Pelaku</th><td>{st["pelaku"]}</td></tr>')
        html.append(f'<tr><th>2. Melakukan apa</th><td>{st["apa"]}</td></tr>')
        html.append(f'<tr><th>3. Untuk apa</th><td>{st["untuk"]}</td></tr>')
        html.append('<tr><th>4. Langkah klik</th><td><ol>' + "".join(f"<li>{k}</li>" for k in st["klik"]) + "</ol></td></tr>")
        html.append('<tr><th>5. Menghasilkan apa</th><td><ul>' + "".join(f"<li>{k}</li>" for k in st["hasil"]) + "</ul></td></tr>")
        html.append("</table></section>")
        body.append("".join(html))

    # ---- lampiran
    body.append('<section class="brk">' + '<div class="part">' + h(1, "lampiran", "Lampiran") + "</div>" + h(2, "lamp-a", "A. Matriks Peran vs Hak Akses Tombol Penting") +
                '<table class="grid matrix"><tr>' + "".join(f"<th>{c}</th>" for c in MATRIX_HEAD) + "</tr>" +
                "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in MATRIX) +
                '</table><p class="small">✔ = boleh · – = tidak tampil / ditolak · ✔* = hanya untuk record miliknya '
                '(survei sendiri atau proyek tempat ia anggota tim) · <i>baca</i> = bisa melihat, tidak bisa mengubah. '
                'Sumber: atribut <code>groups</code> di views, <code>_aecore_check_actor()</code>, '
                '<code>ir.model.access.csv</code>, dan <code>rules.xml</code>.</p></section>')
    body.append('<section class="brk">' + h(2, "lamp-b", "B. Skenario Validasi / Error untuk Didemokan ke Penguji") +
                '<table class="grid scen"><thead><tr><th>No</th><th>Skenario</th><th>Akun</th><th>Langkah</th><th>Hasil yang terlihat</th><th>Kode</th></tr></thead>' +
                "".join(f"<tr><td>{n}</td><td><b>{a}</b></td><td>{b}</td><td>{c}</td><td>{d}</td><td><code>{e}</code></td></tr>"
                        for n, (a, b, c, d, e) in enumerate(SCENARIOS, 1)) + "</table>" +
                "".join(figure(f, c, "d half", f"Gambar L.{n}") for n, (f, c) in enumerate(EXTRA_SHOTS, 1)) + "</section>")
    return f"""<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><title>AECore — Panduan Tombol &amp; Alur Demo</title>
<link rel="stylesheet" href="style.css"></head><body>{''.join(body)}</body></html>"""


# daftar isi tetap: dibuat dari struktur, supaya panjangnya sama di kedua pass
TOC_SKELETON = ([(2, "ringkasan", "Ringkasan Objek dan Peran Pengguna"), (1, "bagian1", "Bagian 1 — Katalog Fungsi Tombol per Halaman")]
                + [(2, f"k{i}", f"1.{i} {p['title']}") for i, p in enumerate(CATALOG, 1)]
                + [(1, "bagian2", "Bagian 2 — Alur Demo End-to-End")]
                + [(2, f"f{i}", f"Langkah {i} — {s['title']}") for i, s in enumerate(FLOW, 1)]
                + [(1, "lampiran", "Lampiran"), (2, "lamp-a", "A. Matriks Peran vs Hak Akses Tombol Penting"),
                   (2, "lamp-b", "B. Skenario Validasi / Error untuk Didemokan ke Penguji")])

FOOTER = ('<div style="font-size:8px;width:100%;padding:0 14mm;color:#666;display:flex;justify-content:space-between;'
          'font-family:Segoe UI,Arial">'
          '<span>AECore — Panduan Fungsi Tombol &amp; Alur Demo</span>'
          '<span>Halaman <span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')


def render(pages):
    html_path = HERE / "doc.html"
    html_path.write_text(build_html(pages), encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto(html_path.as_uri(), wait_until="networkidle")
        pg.pdf(path=str(OUT), format="A4", print_background=True, display_header_footer=True,
               header_template="<span></span>", footer_template=FOOTER,
               margin={"top": "14mm", "bottom": "16mm", "left": "14mm", "right": "14mm"})
        b.close()


def find_pages():
    norm = lambda s: re.sub(r"\s+", "", s)
    texts = [norm(p.extract_text() or "") for p in PdfReader(str(OUT)).pages]
    pages, start = {}, 2  # lewati sampul dan daftar isi
    for lv, a, t in TOC_SKELETON:
        key = norm(t)
        for i in range(start, len(texts)):
            if key in texts[i]:
                pages[a] = i + 1
                start = i
                break
    return pages


if __name__ == "__main__":
    render({})
    pages = find_pages()
    missing = [t for _, a, t in TOC_SKELETON if a not in pages]
    render(pages)
    assert find_pages() == pages, "nomor halaman bergeser di pass kedua"
    print("OK", OUT, len(PdfReader(str(OUT)).pages), "halaman; tanpa nomor:", missing)
