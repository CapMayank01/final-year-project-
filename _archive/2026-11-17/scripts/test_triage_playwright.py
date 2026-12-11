"""
Playwright headless test for dataset/review_pack/test_triage.html
Tests:
1. 78 images load and initial UI is correct (1/78).
2. K then Right records "OK" and navigates through all 78 images.
3. Export CSV button produces test_triage.csv with 78 rows.
"""
import sys
import os
import csv
from pathlib import Path
from playwright.sync_api import sync_playwright

def main():
    project_root = Path(__file__).resolve().parent.parent
    html_path = project_root / "dataset" / "review_pack" / "test_triage.html"
    if not html_path.exists():
        print(f"Error: {html_path} does not exist!")
        sys.exit(1)

    html_uri = html_path.as_uri()
    print(f"Testing {html_uri} with Playwright headless...")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()

        # Listen for console errors
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))

        # 1. Load the page
        page.goto(html_uri)
        page.wait_for_selector("#viewport")
        page.wait_for_selector("#counter")

        counter_text = page.locator("#counter").inner_text()
        print(f"Initial counter: {counter_text}")
        assert counter_text == "1/78", f"Expected 1/78, got {counter_text}"

        filename_text = page.locator("#filename").inner_text()
        print(f"First image: {filename_text}")
        assert len(filename_text) > 0 and filename_text != "loading...", "Image name not loaded!"

        # Verify 78 items in Javascript
        total_items = page.evaluate("() => items.length")
        print(f"Total images loaded in page data: {total_items}")
        assert total_items == 78, f"Expected 78 images, got {total_items}"

        # 2. Iterate through all 78 images with 'K' then 'ArrowRight'
        print("Iterating through 78 images: pressing 'K' then 'ArrowRight'...")
        for i in range(78):
            # Press 'k'
            page.keyboard.press("k")
            # Verify badge shows 'OK'
            verdict = page.locator("#current-verdict").inner_text()
            assert verdict == "OK", f"Image {i+1}: expected verdict 'OK', got '{verdict}'"

            if i < 77:
                # Press Right arrow to go to next image
                page.keyboard.press("ArrowRight")
                expected_counter = f"{i+2}/78"
                current_counter = page.locator("#counter").inner_text()
                assert current_counter == expected_counter, f"Expected {expected_counter}, got {current_counter}"

        final_counter = page.locator("#counter").inner_text()
        print(f"Reached final image: {final_counter}")
        assert final_counter == "78/78", f"Expected 78/78, got {final_counter}"

        # Verify localStorage has 78 verdicts
        storage_count = page.evaluate("() => Object.keys(triageData).length")
        print(f"LocalStorage saved entries: {storage_count}")
        assert storage_count == 78, f"Expected 78 storage entries, got {storage_count}"

        # 3. Test Export CSV
        print("Testing Export CSV...")
        with page.expect_download() as download_info:
            page.locator("#export-btn").click()
        download = download_info.value
        download_path = project_root / "dataset" / "review_pack" / "test_downloaded_triage.csv"
        download.save_as(str(download_path))
        print(f"Downloaded CSV saved to: {download_path}")

        # Validate CSV content
        with open(download_path, "r", encoding="utf-8") as f:
            reader = list(csv.reader(f))

        header = reader[0]
        rows = reader[1:]
        print(f"CSV Header: {header}")
        print(f"CSV Total Rows: {len(rows)}")

        assert header == ["new_name", "verdict", "note"], f"Unexpected header: {header}"
        assert len(rows) == 78, f"Expected 78 rows, got {len(rows)}"

        ok_count = sum(1 for r in rows if r[1] == "OK")
        print(f"Rows with verdict 'OK': {ok_count}/78")
        assert ok_count == 78, f"Expected 78 'OK' rows, got {ok_count}"

        # Clean up temporary test download file (do not leave stray test artifacts)
        if download_path.exists():
            download_path.unlink()

        # 4. Test "Show FIX list" drawer toggle
        page.locator("#toggle-fix-btn").click()
        drawer_display = page.evaluate("() => document.getElementById('fix-drawer').style.display")
        assert drawer_display == "flex", f"Expected drawer display 'flex', got '{drawer_display}'"
        page.locator("#toggle-fix-btn").click()
        drawer_display_after = page.evaluate("() => document.getElementById('fix-drawer').style.display")
        assert drawer_display_after == "none", f"Expected drawer display 'none', got '{drawer_display_after}'"

        browser.close()

    if errors:
        print(f"Page errors encountered: {errors}")
        sys.exit(1)

    print("ALL PLAYWRIGHT TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    main()

