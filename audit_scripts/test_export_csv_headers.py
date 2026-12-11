# audit_scripts/test_export_csv_headers.py
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(r"E:\desktop1\ml\AuraMachina")
HTML_PATH = BASE_DIR / "dataset" / "team_review" / "review_tool.html"
BASE_MOCK = BASE_DIR / "temp" / "mock_team_review"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(HTML_PATH.as_uri())

    # Load folder
    file_input = page.locator("#folder-input")
    file_input.set_input_files(str(BASE_MOCK))
    page.wait_for_timeout(1000)

    # Dismiss modal
    page.evaluate("() => { const m = document.getElementById('startup-report-modal'); if (m) m.style.display = 'none'; }")

    # Mark first image as OK
    page.evaluate("() => { setVerdict('OK'); }")

    # Intercept downloads
    download_files = {}

    def handle_download(d):
        suggested = d.suggested_filename
        path = BASE_DIR / "temp" / suggested
        d.save_as(str(path))
        download_files[suggested] = path

    page.on("download", handle_download)

    # Click partial checkbox and export
    page.locator("#chk-partial-export").check()
    
    with page.expect_download() as d1_info:
        page.locator("#btn-export").click()
    d1 = d1_info.value
    handle_download(d1)
    
    page.wait_for_timeout(1000)
    browser.close()

    print("DOWNLOADED FILES:", list(download_files.keys()))
    for fname, pth in download_files.items():
        with open(pth, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]
        header = lines[0].split(',')
        print(f"File: {fname}")
        print(f"  Header columns ({len(header)}): {header}")
        if len(lines) > 1:
            print(f"  Sample row: {lines[1]}")
