import subprocess, sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(".").resolve()))

from playwright.sync_api import sync_playwright
import dataset.team_review.tests.make_mock_package as mmp
mock_pkg = mmp.create_mock_package("temp/mock_personal_package")

# 2. Run build_personal_tools.py against mock package
cmd = [
    sys.executable,
    "dataset/team_review/build_personal_tools.py",
    "--package", str(mock_pkg),
    "--reviewers", "3",
    "--out", "temp/mock_personal_tools"
]
res = subprocess.run(cmd, capture_output=True, text=True)
print(res.stdout)
if res.returncode != 0:
    print("BUILD FAILED:", res.stderr)
    sys.exit(1)

# 3. Check with Playwright
tools_dir = Path("temp/mock_personal_tools")
html_files = sorted(tools_dir.glob("review_*.html"))
print(f"Found {len(html_files)} generated tools to verify.")

total_errors = 0
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for html in html_files:
        errors = []
        page = browser.new_page()
        page.on("console", lambda msg: errors.append(f"[{msg.type}] {msg.text}") if msg.type == "error" else None)
        page.on("pageerror", lambda err: errors.append(f"[EXCEPTION] {err}"))
        
        page.goto(html.resolve().as_uri())
        page.wait_for_timeout(1000)
        
        # Check first image boxes
        info = page.evaluate("""() => {
            const first = filteredImages && filteredImages[0];
            const st = first ? reviewState[first.name] : null;
            return {
                imageName: first ? first.name : null,
                boxesCount: st && st.boxes ? st.boxes.length : null,
                boxesBefore: st ? st.boxesBefore : null,
                totalImages: allImages ? allImages.length : 0
            };
        }""")
        
        print(f"{html.name}: images={info['totalImages']}, first_image={info['imageName']}, draft_boxes={info['boxesBefore']}, errors={len(errors)}")
        if errors:
            print("  ERRORS:", errors)
            total_errors += len(errors)
        page.close()
    browser.close()

print(f"CHECK T2 TOTAL CONSOLE ERRORS: {total_errors}")
