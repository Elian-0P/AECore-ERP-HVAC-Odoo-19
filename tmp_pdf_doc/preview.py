import sys, pathlib
sys.path.insert(0, "lib")
from pypdf import PdfReader, PdfWriter
from playwright.sync_api import sync_playwright
src = PdfReader("../docs/AECore_Panduan_Tombol_dan_Alur_Demo.pdf")
pages = [int(x) for x in sys.argv[1:]]
pathlib.Path("pv").mkdir(exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--headless=new"])
    pg = b.new_page(viewport={"width": 900, "height": 1290})
    for n in pages:
        w = PdfWriter(); w.add_page(src.pages[n - 1]); f = pathlib.Path(f"pv/p{n}.pdf").resolve(); w.write(f)
        pg.goto(f.as_uri() + "#toolbar=0&view=FitH"); pg.wait_for_timeout(1800)
        pg.screenshot(path=f"pv/p{n}.png")
    b.close()
