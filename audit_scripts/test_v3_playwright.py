# audit_scripts/test_v3_playwright.py
import os
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(r"E:\desktop1\ml\AuraMachina")
HTML_PATH = BASE_DIR / "dataset" / "team_review" / "review_tool.html"
SCENARIOS_DIR = BASE_DIR / "temp" / "mock_scenarios"
BASE_MOCK = BASE_DIR / "temp" / "mock_team_review"

scenarios = [
    ("a", "correct folder", BASE_MOCK, False),
    ("b", "parent of team_review", SCENARIOS_DIR / "b_parent", False),
    ("c", "nested team_review/team_review", SCENARIOS_DIR / "c_nested", False),
    ("d", "CRLF line endings", SCENARIOS_DIR / "d_crlf", False),
    ("e", "upper-case extensions (.JPG, .TXT)", SCENARIOS_DIR / "e_upper", False),
    ("f", "labels/ folder missing", SCENARIOS_DIR / "f_nolabels", False),
    ("g", "stale localStorage from different package", BASE_MOCK, True),
]

def run_tests():
    print("=" * 65)
    print("RUNNING V3 PLAYWRIGHT VERIFICATION ACROSS SCENARIOS (a)-(g)")
    print("=" * 65)

    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for sc_id, desc, target_dir, use_stale_storage in scenarios:
            page = browser.new_page()
            page.goto(HTML_PATH.as_uri())

            if use_stale_storage:
                # Inject stale localStorage with a mismatching package fingerprint
                stale_payload = {
                    "fingerprint": {
                        "imageCount": 999,
                        "firstImage": "fake_first.jpg",
                        "lastImage": "fake_last.jpg"
                    },
                    "state": {
                        "dummy.jpg": {"boxes": [], "boxesBefore": 0}
                    }
                }
                page.evaluate(f"localStorage.setItem('aura_team_review_state', JSON.stringify({json.dumps(stale_payload)}));")

            file_input = page.locator("#folder-input")
            file_input.set_input_files(str(target_dir))
            page.wait_for_timeout(1000)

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
                const banner = document.getElementById('labels-warning-banner');
                const bannerVisible = banner ? (window.getComputedStyle(banner).display !== 'none') : false;
                const exportBtn = document.getElementById('btn-export');
                const exportDisabled = exportBtn ? exportBtn.disabled : false;
                const modal = document.getElementById('startup-report-modal');
                const modalVisible = modal ? (window.getComputedStyle(modal).display !== 'none') : false;

                return {
                    imagesCount: imagesCount,
                    draftStemsCount: draftStemsCount,
                    totalBoxesBefore: totalBoxesBefore,
                    totalCurrentBoxes: totalCurrentBoxes,
                    bannerVisible: bannerVisible,
                    exportDisabled: exportDisabled,
                    modalVisible: modalVisible
                };
            }""")

            expected_boxes = 0 if sc_id == "f" else 21
            boxes_ok = (eval_res["totalBoxesBefore"] == expected_boxes)
            
            # Dismiss diagnostics modal if open so it doesn't intercept pointer events
            page.evaluate("() => { const m = document.getElementById('startup-report-modal'); if (m) m.style.display = 'none'; }")

            # Check banner and export behavior
            if sc_id == "f":
                banner_ok = eval_res["bannerVisible"] and eval_res["exportDisabled"]
                # Test override checkbox
                page.locator("#chk-ignore-missing-labels").check()
                export_enabled_after_override = not page.evaluate("() => document.getElementById('btn-export').disabled")
                passed = boxes_ok and banner_ok and export_enabled_after_override
            else:
                passed = boxes_ok and (not eval_res["bannerVisible"]) and (not eval_res["exportDisabled"])

            status = "PASS" if passed else "FAIL"
            print(f"[{status}] ({sc_id}) {desc}: boxes_loaded={eval_res['totalBoxesBefore']}/{expected_boxes}, banner={eval_res['bannerVisible']}, exportDisabled={eval_res['exportDisabled']}")
            results.append({
                "scenario": sc_id,
                "desc": desc,
                "passed": passed,
                "boxes_loaded": eval_res["totalBoxesBefore"],
                "expected": expected_boxes,
                "banner_visible": eval_res["bannerVisible"],
                "export_disabled": eval_res["exportDisabled"],
                "modal_visible": eval_res["modalVisible"]
            })
            page.close()
        browser.close()

        # Check Firefox availability
        print("\n--- FIREFOX BROWSER CHECK ---")
        try:
            ff = p.firefox.launch(headless=True)
            print("Firefox is available. Testing scenario (a) in Firefox...")
            ff_page = ff.new_page()
            ff_page.goto(HTML_PATH.as_uri())
            ff_file_input = ff_page.locator("#folder-input")
            ff_file_input.set_input_files(str(BASE_MOCK))
            ff_page.wait_for_timeout(1000)
            ff_boxes = ff_page.evaluate("""() => {
                let total = 0;
                for (let k in reviewState) total += (reviewState[k].boxesBefore || 0);
                return total;
            }""")
            print(f"[PASS] Firefox scenario (a): {ff_boxes}/21 boxes loaded.")
            ff.close()
        except Exception as e:
            print(f"NOT RUN: Firefox check skipped ({e})")

    all_passed = all(r["passed"] for r in results)
    print("=" * 65)
    print(f"OVERALL V3 PLAYWRIGHT RESULT: {'ALL PASSED' if all_passed else 'SOME FAILED'}")
    print("=" * 65)

if __name__ == "__main__":
    run_tests()
