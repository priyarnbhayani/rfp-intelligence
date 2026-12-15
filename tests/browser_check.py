"""Run against localhost with python tests/browser_check.py. Uses a clean Chrome context."""
from pathlib import Path
import zipfile
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
out = root / "docs" / "images"
out.mkdir(exist_ok=True, parents=True)
w = sync_playwright().start()
browser = w.chromium.launch(channel="chrome", headless=True)
p = browser.new_page(viewport={"width":1440,"height":1080})
p.set_default_timeout(10000)
url = "http://127.0.0.1:8547"


def check(needle):
    p.get_by_text(needle, exact=False).first.wait_for()
    p.wait_for_timeout(600)
    assert not p.locator('[data-testid="stException"]').count(), p.locator("body").inner_text()[-500:]


def tab(name, needle):
    p.get_by_text(name, exact=True).first.click()
    check(needle)


def snap(name):
    p.wait_for_timeout(450)
    main = p.locator('[data-testid="stMainBlockContainer"]')
    main.evaluate("e => e.scrollTop=0")
    height = main.evaluate("e=>e.scrollHeight")
    p.set_viewport_size({"width":p.viewport_size["width"],"height":min(5000,max(height+120,920))})
    p.wait_for_timeout(500)
    assert "DeltaGenerator" not in p.locator("body").inner_text()
    p.screenshot(path=out / (name+".png"), full_page=True)
    print(name, flush=True)


p.goto(url)
check("Executive overview")
snap("desktop")
tab("Ask documents", "repeat the subject")
p.locator("textarea").last.fill("What is the submission deadline?")
p.locator("textarea").last.press("Enter")
check("Evidence [1]")
snap("answer")
tab("Open a cited passage", "View PDF page")
tab("View PDF page", "Accessible page text")
snap("source")
tab("Requirements", "Review category")
snap("requirements")
tab("Compare", "Each column")
snap("comparison")
tab("Risk review", "Missing evidence")
snap("risk")
tab("Prompt lab", "Compare prompts")
tab("Compare prompts", "Comparison")
check("Evidence [1]")
snap("lab")
tab("Evaluation", "Question-level evidence")
snap("evaluation")
tab("History", "Persistence disabled")
snap("history")
tab("Export centre", "Download review package")
with p.expect_download() as download:
    p.get_by_text("Download review package").click()
with zipfile.ZipFile(download.value.path()) as z:
    assert "review.xlsx" in z.namelist()
snap("export")
tab("Overview", "Executive overview")
p.set_viewport_size({"width":390,"height":844})
p.reload()
check("Executive overview")
snap("mobile")
assert p.locator('[data-testid="stMain"]').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
tab("Review requirements", "Review category")
snap("mobile-requirements")
p.set_viewport_size({"width":1440,"height":1080})
p.reload()
check("Executive overview")
tab("Document workspace","Import PDFs")
for file, expected in [("library","East Hills"),("lab","Cedar County")]:
    p.locator('input[type=file]').first.set_input_files(dict(name="Incoming.pdf",mimeType="application/pdf",
        buffer=(root/"evaluation"/"heldout"/(file+".pdf")).read_bytes()))
    tab("Import PDFs",expected)
    if file == "lab":
        assert "East Hills" not in p.locator("body").inner_text()
p.locator('input[type=file]').first.set_input_files(dict(name="Bad.pdf",mimeType="application/pdf",buffer=b"broken"))
tab("Import PDFs","Import failed")
p2 = browser.new_page()
p2.goto(url)
p2.get_by_text("Executive overview").wait_for()
assert "Incoming.pdf" not in p2.locator("body").inner_text()
tab("Clear session","restore a saved review")
tab("Reload examples","Executive overview")
browser.close()
w.stop()
print("Browser checks passed")
