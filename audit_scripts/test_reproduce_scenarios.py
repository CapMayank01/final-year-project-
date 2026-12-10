import os
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
BASE_MOCK = ROOT / "temp" / "mock_team_review"
SCENARIOS_DIR = ROOT / "temp" / "mock_scenarios"
HTML_PATH = ROOT / "dataset" / "team_review" / "review_tool.html"

# Count expected boxes in base mock
expected_boxes_per_stem = {}
for lf in (BASE_MOCK / "labels").glob("*.txt"):
    lines = [l.strip() for l in lf.read_text(encoding="utf-8").splitlines() if l.strip()]
    expected_boxes_per_stem[lf.stem] = len(lines)
total_expected_boxes = sum(expected_boxes_per_stem.values())
print(f"Total images in mock: 12, Total expected boxes across mock: {total_expected_boxes}")

# Clean and prepare scenario folders
if SCENARIOS_DIR.exists():
    shutil.rmtree(SCENARIOS_DIR)
SCENARIOS_DIR.mkdir(parents=True, exist_ok=True)

# Scenario a: Base mock directly
dir_a = BASE_MOCK

# Scenario b: Parent folder picked
dir_b = SCENARIOS_DIR / "b_parent"
(dir_b / "team_review").mkdir(parents=True, exist_ok=True)
for item in BASE_MOCK.iterdir():
    if item.is_dir():
        shutil.copytree(item, dir_b / "team_review" / item.name)
    else:
        shutil.copy2(item, dir_b / "team_review" / item.name)

# Scenario c: Nested team_review/team_review
dir_c = SCENARIOS_DIR / "c_nested"
(dir_c / "team_review" / "team_review").mkdir(parents=True, exist_ok=True)
for item in BASE_MOCK.iterdir():
    if item.is_dir():
        shutil.copytree(item, dir_c / "team_review" / "team_review" / item.name)
    else:
        shutil.copy2(item, dir_c / "team_review" / "team_review" / item.name)

# Scenario d: CRLF line endings
dir_d = SCENARIOS_DIR / "d_crlf"
shutil.copytree(BASE_MOCK, dir_d)
for lf in (dir_d / "labels").glob("*.txt"):
    txt = lf.read_text(encoding="utf-8")
    crlf_txt = txt.replace("\r\n", "\n").replace("\n", "\r\n")
    lf.write_bytes(crlf_txt.encode("utf-8"))

# Scenario e: Uppercase extensions (.JPG, .TXT)
dir_e = SCENARIOS_DIR / "e_upper"
dir_e.mkdir(parents=True, exist_ok=True)
shutil.copy2(BASE_MOCK / "classes.txt", dir_e)
shutil.copy2(BASE_MOCK / "rules.txt", dir_e)
# create images with .JPG
(dir_e / "images").mkdir()
upper_name_map = {}
for img in (BASE_MOCK / "images").glob("*.*"):
    new_name = img.stem + ".JPG"
    shutil.copy2(img, dir_e / "images" / new_name)
    upper_name_map[img.name] = new_name
# create labels with .TXT
(dir_e / "labels").mkdir()
for lf in (BASE_MOCK / "labels").glob("*.txt"):
    shutil.copy2(lf, dir_e / "labels" / (lf.stem + ".TXT"))
# adjust index.csv to reference .JPG
idx_lines = (BASE_MOCK / "index.csv").read_text(encoding="utf-8").splitlines()
new_idx_lines = []
for l in idx_lines:
    for old_n, new_n in upper_name_map.items():
        if old_n in l:
            l = l.replace(old_n, new_n)
            break
    new_idx_lines.append(l)
(dir_e / "index.csv").write_text("\n".join(new_idx_lines), encoding="utf-8")

# Scenario f: labels/ folder missing
dir_f = SCENARIOS_DIR / "f_nolabels"
shutil.copytree(BASE_MOCK, dir_f)
shutil.rmtree(dir_f / "labels")

# Scenario g: stale localStorage
dir_g = BASE_MOCK

scenarios = [
    ("a", "correct folder", dir_a, False),
    ("b", "parent of team_review", dir_b, False),
    ("c", "nested team_review/team_review", dir_c, False),
    ("d", "CRLF line endings", dir_d, False),
    ("e", "upper-case extensions (.JPG, .TXT)", dir_e, False),
    ("f", "labels/ folder missing", dir_f, False),
    ("g", "stale localStorage from different package", dir_g, True),
]

def run_tests():
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for sc_id, desc, target_dir, use_stale_storage in scenarios:
            page = browser.new_page()
            page.goto(HTML_PATH.as_uri())

            if use_stale_storage:
                # Inject stale localStorage where reviewState has 0 boxes for mock images
                stale_state = {}
                for stem in expected_boxes_per_stem.keys():
                    img_name = stem + ".jpg"
                    stale_state[img_name] = {
                        "verdict": "OK",
                        "isPrefilled": False,
                        "boxes": [], # Corrupted/empty boxes!
                        "boxesBefore": 0,
                        "boxesDeleted": 0,
                        "boxesAdded": 0,
                        "classChanges": 0,
                        "reviewedAt": "2026-01-01T00:00:00Z"
                    }
                import json
                page.evaluate(f"localStorage.setItem('aura_team_review_state', '{json.dumps(stale_state)}');")
            else:
                page.evaluate("localStorage.clear();")

            # Set input files with directory path
            file_input = page.locator("#folder-input")
            file_input.set_input_files(str(target_dir))
            page.wait_for_timeout(1000)

            # Query UI state
            eval_res = page.evaluate("""() => {
                let imagesCount = typeof allImages !== 'undefined' ? allImages.length : 0;
                let draftStemsCount = typeof draftLabelsMap !== 'undefined' ? Object.keys(draftLabelsMap).length : 0;
                let totalBoxesBefore = 0;
                let totalCurrentBoxes = 0;
                if (typeof reviewState !== 'undefined') {
                    for (let k in reviewState) {
                        totalBoxesBefore += (reviewState[k].boxesBefore || 0);
                        if (reviewState[k].boxes) totalCurrentBoxes += reviewState[k].boxes.length;
                    }
                }
                let statusText = document.getElementById('load-status') ? document.getElementById('load-status').textContent : '';
                return {
                    imagesCount: imagesCount,
                    draftStemsCount: draftStemsCount,
                    totalBoxesBefore: totalBoxesBefore,
                    totalCurrentBoxes: totalCurrentBoxes,
                    statusText: statusText
                };
            }""")

            expected = total_expected_boxes
            if sc_id == "f":
                expected = 0 # No labels folder
                
            actual = eval_res["totalBoxesBefore"]
            passed = (actual == expected and (eval_res["totalCurrentBoxes"] == expected if sc_id != "g" else False))
            
            # Determine reason
            reason = "OK"
            if not passed:
                if sc_id == "b":
                    reason = f"Parent folder picked: relative paths contain parent dir; labels matching failed"
                elif sc_id == "c":
                    reason = f"Nested folder: relative paths contain nested dirs; labelFiles matching failed"
                elif sc_id == "e":
                    reason = f"Uppercase extensions: regex /\\.(jpg|jpeg|png)$/i vs name.endsWith('.txt') case sensitivity"
                elif sc_id == "g":
                    reason = f"Stale localStorage directly overwrites reviewState with 0 boxes; ignores draftLabelsMap"
                else:
                    reason = f"Loaded {actual} boxes, expected {expected}"

            results.append({
                "scenario": f"({sc_id}) {desc}",
                "boxes_loaded": actual,
                "boxes_expected": expected,
                "current_boxes": eval_res["totalCurrentBoxes"],
                "passed": passed,
                "reason": reason,
                "details": eval_res
            })
            page.close()
        browser.close()

    print("\n=== STEP 0 REPRODUCTION RESULTS ===")
    for r in results:
        status_str = "PASS" if r["passed"] else "FAIL"
        print(f"[{status_str}] {r['scenario']}: loaded {r['boxes_loaded']} boxes (current: {r['current_boxes']}) vs expected {r['boxes_expected']} -> {r['reason']}")
    
    import json
    (ROOT / "audit_scripts" / "step0_reproduce.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

if __name__ == "__main__":
    run_tests()
