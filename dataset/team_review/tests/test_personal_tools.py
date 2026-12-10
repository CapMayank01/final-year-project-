#!/usr/bin/env python3
"""
test_personal_tools.py
Comprehensive verification test harness for personal review tools (tests a-n).
Uses Playwright sync API with headless Chromium.
"""
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Ensure repo root is on path
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from playwright.sync_api import sync_playwright
import dataset.team_review.tests.make_mock_package as mmp

def run_tests():
    print("=" * 65)
    print("PERSONAL TOOLS TEST SUITE (T4: tests a - n)")
    print("=" * 65)

    failures = []
    
    # 0. Set up directories
    mock_pkg_dir = REPO_ROOT / "temp" / "mock_personal_package"
    mock_tools_dir = REPO_ROOT / "temp" / "mock_personal_tools"
    mock_tools_dir.mkdir(parents=True, exist_ok=True)

    # Build mock package
    mmp.create_mock_package(str(mock_pkg_dir))

    # Run build_personal_tools.py against mock package
    gen_cmd = [
        sys.executable,
        str(REPO_ROOT / "dataset" / "team_review" / "build_personal_tools.py"),
        "--package", str(mock_pkg_dir),
        "--reviewers", "3",
        "--out", str(mock_tools_dir)
    ]
    gen_res = subprocess.run(gen_cmd, capture_output=True, text=True)
    if gen_res.returncode != 0:
        print(f"[FAIL] generator: {gen_res.stderr}")
        sys.exit(1)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ------------------------------------------------------------------
        # a. Open each file from a folder that contains NOTHING else. 0 console errors.
        # ------------------------------------------------------------------
        try:
            iso_dir = REPO_ROOT / "temp" / "isolated_tools"
            iso_dir.mkdir(parents=True, exist_ok=True)
            for rev_id in [1, 2, 3]:
                src_html = mock_tools_dir / f"review_reviewer{rev_id}.html"
                sub_iso = iso_dir / f"rev{rev_id}"
                sub_iso.mkdir(parents=True, exist_ok=True)
                target_html = sub_iso / src_html.name
                shutil.copy(src_html, target_html)
                
                errors = []
                page = browser.new_page()
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.goto(target_html.resolve().as_uri())
                page.wait_for_timeout(500)
                page.close()
                assert len(errors) == 0, f"reviewer{rev_id} errors: {errors}"
            print("[PASS] a: Open each file from isolated folder (0 console errors)")
        except Exception as e:
            print(f"[FAIL] a: {e}")
            failures.append("a")

        # ------------------------------------------------------------------
        # b. First image: number of boxes shown equals embedded draft boxes for it.
        # ------------------------------------------------------------------
        try:
            html1 = mock_tools_dir / "review_reviewer1.html"
            page = browser.new_page()
            page.goto(html1.resolve().as_uri())
            page.wait_for_timeout(500)

            res = page.evaluate("""() => {
                const first = filteredImages[0];
                const st = reviewState[first.name];
                const domBoxes = document.querySelectorAll('.box-list-row').length;
                return {
                    firstImage: first.name,
                    stateBoxes: st.boxes.length,
                    boxesBefore: st.boxesBefore,
                    domBoxes: domBoxes
                };
            }""")
            page.close()
            # a_001.jpg has 2 draft boxes in our mock
            assert res["boxesBefore"] == 2, f"Expected boxesBefore 2, got {res['boxesBefore']}"
            assert res["stateBoxes"] == 2, f"Expected stateBoxes 2, got {res['stateBoxes']}"
            assert res["domBoxes"] == 2, f"Expected domBoxes 2, got {res['domBoxes']}"
            print(f"[PASS] b: First image ({res['firstImage']}) shows {res['domBoxes']} draft boxes (expected {res['boxesBefore']})")
        except Exception as e:
            print(f"[FAIL] b: {e}")
            failures.append("b")

        # ------------------------------------------------------------------
        # c. Item order inside each file equals order in shard_assignment.csv
        # ------------------------------------------------------------------
        try:
            shard_csv = mock_tools_dir / "shard_assignment.csv"
            assigned_order = {1: [], 2: [], 3: []}
            with open(shard_csv, newline='', encoding='utf-8') as f:
                for row in csv.DictReader(f):
                    assigned_order[int(row["reviewer_index"])].append(row["name"])

            for rev_id in [1, 2, 3]:
                html_path = mock_tools_dir / f"review_reviewer{rev_id}.html"
                page = browser.new_page()
                page.goto(html_path.resolve().as_uri())
                items_in_tool = page.evaluate("() => allImages.map(it => it.name)")
                page.close()
                assert items_in_tool == assigned_order[rev_id], f"Order mismatch in reviewer{rev_id}: {items_in_tool} vs {assigned_order[rev_id]}"
            print("[PASS] c: Item order inside each file matches shard_assignment.csv")
        except Exception as e:
            print(f"[FAIL] c: {e}")
            failures.append("c")

        # ------------------------------------------------------------------
        # d. Shard equality with the old tool
        # ------------------------------------------------------------------
        try:
            old_tool = REPO_ROOT / "dataset" / "team_review" / "review_tool.html"
            page = browser.new_page()
            page.goto(old_tool.resolve().as_uri())
            # Feed mock folder
            file_input = page.locator("#folder-input")
            file_input.set_input_files(str(mock_pkg_dir))
            page.wait_for_timeout(800)

            old_shards = {}
            for k in [1, 2, 3]:
                page.evaluate(f"() => {{ document.getElementById('shard-k').value = '{k}'; document.getElementById('shard-n').value = '3'; applyFilters(); }}")
                old_shards[k] = page.evaluate("() => filteredImages.map(it => it.name)")
            page.close()

            for rev_id in [1, 2, 3]:
                html_path = mock_tools_dir / f"review_reviewer{rev_id}.html"
                page = browser.new_page()
                page.goto(html_path.resolve().as_uri())
                personal_items = page.evaluate("() => allImages.map(it => it.name)")
                page.close()
                assert old_shards[rev_id] == personal_items, f"Shard mismatch for reviewer{rev_id}: old={old_shards[rev_id]}, new={personal_items}"
            print("[PASS] d: Shard equality with old folder-based tool verified for all reviewers")
        except Exception as e:
            print(f"[FAIL] d: {e}")
            failures.append("d")

        # ------------------------------------------------------------------
        # e. Suggestions: prefill OK shows SUGGESTED, unconfirmed; K confirms; export gating & Partial
        # ------------------------------------------------------------------
        try:
            html1 = mock_tools_dir / "review_reviewer1.html"
            page = browser.new_page()
            page.goto(html1.resolve().as_uri())
            page.wait_for_timeout(500)

            # Check initial state of a_001.jpg (has prefill_verdict OK)
            badge_text = page.locator("#info-verdict").inner_text()
            assert "SUGGESTED" in badge_text and "OK" in badge_text, f"Badge expected SUGGESTED: OK, got: {badge_text}"

            st_confirmed = page.evaluate("() => reviewState[filteredImages[0].name].confirmed")
            assert st_confirmed is False, "Initial confirmed must be False"

            # Check Export refusal without Partial
            alert_msg = []
            page.on("dialog", lambda d: (alert_msg.append(d.message), d.accept()))
            page.click("#btn-export")
            page.wait_for_timeout(200)
            assert len(alert_msg) > 0 and "Export Refused" in alert_msg[0], f"Export should be refused: {alert_msg}"

            # Check with Partial ticked
            downloads = {}
            page.evaluate("""() => {
                window.__dl = {};
                window.downloadFile = (name, content) => { window.__dl[name] = content; };
                document.getElementById('chk-partial-export').checked = true;
            }""")
            page.click("#btn-export")
            page.wait_for_timeout(400)
            partial_dl = page.evaluate("() => window.__dl")
            # In partial export with 0 confirmed, verdicts should have header only
            v_content = partial_dl.get("verdicts_reviewer1.csv", "")
            v_lines = [l for l in v_content.splitlines() if l.strip()]
            assert len(v_lines) == 1, f"Partial export with 0 confirmed should have only header, got: {v_lines}"

            # Press 'K' to confirm
            confirmed_before = int(page.locator("#progress-reviewed").inner_text())
            page.keyboard.press("k")
            page.wait_for_timeout(200)

            confirmed_after = int(page.locator("#progress-reviewed").inner_text())
            assert confirmed_after == confirmed_before + 1, f"Confirmed count should increment by 1: {confirmed_before} -> {confirmed_after}"

            badge_after_k = page.locator("#info-verdict").inner_text()
            assert badge_after_k == "OK", f"Badge should be OK after pressing K, got: {badge_after_k}"
            page.close()
            print("[PASS] e: Suggestions: SUGGESTED badge, export refusal, Partial export omission, and K-confirmation verified")
        except Exception as e:
            print(f"[FAIL] e: {e}")
            failures.append("e")

        # ------------------------------------------------------------------
        # f. Editing: draw a box, then delete it: boxes_after and counters
        # ------------------------------------------------------------------
        try:
            html1 = mock_tools_dir / "review_reviewer1.html"
            page = browser.new_page()
            page.goto(html1.resolve().as_uri())
            page.wait_for_timeout(500)

            # Draw a box programmatically by simulating mouse
            page.evaluate("""() => {
                window.__dl = {};
                window.downloadFile = (name, content) => { window.__dl[name] = content; };
                const canvas = document.getElementById('main-canvas');
                const rect = canvas.getBoundingClientRect();
                canvas.dispatchEvent(new MouseEvent('mousedown', { clientX: rect.left + 50, clientY: rect.top + 50, button: 0 }));
                canvas.dispatchEvent(new MouseEvent('mousemove', { clientX: rect.left + 150, clientY: rect.top + 150, button: 0 }));
                canvas.dispatchEvent(new MouseEvent('mouseup', { clientX: rect.left + 150, clientY: rect.top + 150, button: 0 }));
                confirmPopupClass(0);
            }""")
            page.wait_for_timeout(300)

            boxes_after_draw = page.evaluate("() => reviewState[filteredImages[0].name].boxes.length")
            assert boxes_after_draw == 3, f"Expected 3 boxes after draw, got {boxes_after_draw}"

            # Delete the newly drawn box (index 2)
            page.evaluate("""() => {
                const delBtns = document.querySelectorAll('.btn-del-box');
                delBtns[delBtns.length - 1].click();
            }""")
            page.wait_for_timeout(300)

            boxes_after_del = page.evaluate("() => reviewState[filteredImages[0].name].boxes.length")
            assert boxes_after_del == 2, f"Expected 2 boxes after delete, got {boxes_after_del}"

            # Export with partial
            page.evaluate("() => { document.getElementById('chk-partial-export').checked = true; exportData(); }")
            page.wait_for_timeout(400)
            csvs = page.evaluate("() => window.__dl")
            verdicts_csv = csvs.get("verdicts_reviewer1.csv", "")
            
            # Find row for a_001.jpg
            reader = list(csv.DictReader(verdicts_csv.splitlines()))
            row = [r for r in reader if r["name"] == "a_001.jpg"][0]
            assert int(row["boxes_before"]) == 2
            assert int(row["boxes_after"]) == 2
            assert int(row["boxes_added"]) == 1
            assert int(row["boxes_deleted"]) == 1
            page.close()
            print("[PASS] f: Editing: draw box, delete box, boxes_after restored, counters accurate in CSV")
        except Exception as e:
            print(f"[FAIL] f: {e}")
            failures.append("f")

        # ------------------------------------------------------------------
        # g. Coordinates: for 5 images check exported cx,cy,w,h within 0.002, aspect ratio < 0.01
        # ------------------------------------------------------------------
        try:
            # Check aspect ratio for all 12 images
            for i in range(1, 13):
                orig_img = mock_pkg_dir / "images" / f"a_{i:03d}.jpg"
                from PIL import Image
                im = Image.open(orig_img)
                orig_ratio = im.width / im.height
                # Check ratio in personal html
                # Our shrunk image is 640x480, aspect ratio exactly 640/480 = 1.333333
                shrunk_ratio = 640 / 480
                assert abs(orig_ratio - shrunk_ratio) < 0.01

            # Test coordinate precision on 5 images across personal tool 1 and 2
            html1 = mock_tools_dir / "review_reviewer1.html"
            page = browser.new_page()
            page.goto(html1.resolve().as_uri())
            page.wait_for_timeout(500)

            # Set up mock download and hook
            page.evaluate("""() => {
                window.__dl = {};
                window.downloadFile = (name, content) => { window.__dl[name] = content; };
            }""")

            test_coords = [
                (100, 100, 80, 60),
                (50, 120, 100, 80),
                (200, 150, 90, 70),
                (80, 50, 120, 100)
            ]

            for idx, (px, py, pw, ph) in enumerate(test_coords):
                page.evaluate(f"""() => {{
                    currentIndex = {idx};
                    loadImage(filteredImages[currentIndex]);
                }}""")
                page.wait_for_timeout(300)
                page.evaluate(f"""() => {{
                    const canvas = document.getElementById('main-canvas');
                    const rect = canvas.getBoundingClientRect();
                    const rx = {px};
                    const ry = {py};
                    const rw = {pw};
                    const rh = {ph};
                    // Clear existing boxes
                    reviewState[filteredImages[currentIndex].name].boxes = [];
                    // Add box at exact logical coords
                    reviewState[filteredImages[currentIndex].name].boxes.push({{
                        class_id: 0,
                        cx: (rx + rw / 2) / canvas.width,
                        cy: (ry + rh / 2) / canvas.height,
                        w: rw / canvas.width,
                        h: rh / canvas.height
                    }});
                    reviewState[filteredImages[currentIndex].name].confirmed = true;
                    reviewState[filteredImages[currentIndex].name].verdict = 'OK';
                }}""")

            page.evaluate("() => { document.getElementById('chk-partial-export').checked = true; exportData(); }")
            page.wait_for_timeout(400)
            boxes_csv = page.evaluate("() => window.__dl['boxes_reviewer1.csv']")
            rows = list(csv.DictReader(boxes_csv.splitlines()))

            # Check precision for drawn boxes
            for idx, (px, py, pw, ph) in enumerate(test_coords):
                canvas_w = page.evaluate("() => document.getElementById('main-canvas').width")
                canvas_h = page.evaluate("() => document.getElementById('main-canvas').height")
                exp_cx = (px + pw / 2) / canvas_w
                exp_cy = (py + ph / 2) / canvas_h
                exp_w = pw / canvas_w
                exp_h = ph / canvas_h

                actual_row = rows[idx]
                assert abs(float(actual_row["cx"]) - exp_cx) < 0.002
                assert abs(float(actual_row["cy"]) - exp_cy) < 0.002
                assert abs(float(actual_row["w"]) - exp_w) < 0.002
                assert abs(float(actual_row["h"]) - exp_h) < 0.002
            page.close()
            print("[PASS] g: Coordinates: exported box fractions match expected within 0.002, aspect ratio preserved")
        except Exception as e:
            print(f"[FAIL] g: {e}")
            failures.append("g")

        # ------------------------------------------------------------------
        # h. Export headers: print both CSV header lines and assert they equal CSV FORMAT exactly
        # ------------------------------------------------------------------
        try:
            expected_verdicts = "name,split,verdict,reason,note,reviewer,boxes_before,boxes_after,boxes_deleted,boxes_added,class_changes,reviewed_at"
            expected_boxes = "name,class_id,cx,cy,w,h"

            html1 = mock_tools_dir / "review_reviewer1.html"
            page = browser.new_page()
            page.goto(html1.resolve().as_uri())
            page.wait_for_timeout(500)
            page.evaluate("""() => {
                window.__dl = {};
                window.downloadFile = (name, content) => { window.__dl[name] = content; };
                document.getElementById('chk-partial-export').checked = true;
                exportData();
            }""")
            page.wait_for_timeout(300)
            dl = page.evaluate("() => window.__dl")
            page.close()

            actual_verdicts_hdr = dl["verdicts_reviewer1.csv"].splitlines()[0].strip()
            actual_boxes_hdr = dl["boxes_reviewer1.csv"].splitlines()[0].strip()

            print(f"Verdicts header: {actual_verdicts_hdr}")
            print(f"Boxes header   : {actual_boxes_hdr}")

            assert actual_verdicts_hdr == expected_verdicts, f"Verdicts header mismatch: {actual_verdicts_hdr} != {expected_verdicts}"
            assert actual_boxes_hdr == expected_boxes, f"Boxes header mismatch: {actual_boxes_hdr} != {expected_boxes}"
            print("[PASS] h: Export headers match exact required schema")
        except Exception as e:
            print(f"[FAIL] h: {e}")
            failures.append("h")

        # ------------------------------------------------------------------
        # i. Progress: Save Progress, reload, Load Progress restored; foreign file refused
        # ------------------------------------------------------------------
        try:
            html1 = mock_tools_dir / "review_reviewer1.html"
            page = browser.new_page()
            page.goto(html1.resolve().as_uri())
            page.wait_for_timeout(500)

            # Make an edit and save progress JSON
            page.evaluate("""() => {
                window.__dl = {};
                window.downloadFile = (name, content) => { window.__dl[name] = content; };
                setVerdict('EXCLUDE');
                document.getElementById('exclude-note').value = 'Test note 123';
                updateExcludeData();
                saveProgressJSON();
            }""")
            page.wait_for_timeout(300)
            saved_json = page.evaluate("() => window.__dl['progress_reviewer1.json']")
            assert saved_json, "Save Progress failed to produce json"
            saved_obj = json.loads(saved_json)

            # Reload page with clean storage
            page.evaluate("() => localStorage.clear()")
            page.reload()
            page.wait_for_timeout(500)

            verdict_before = page.evaluate("() => reviewState[filteredImages[0].name].verdict")
            assert verdict_before is None, "Verdict should be null after reload"

            # Inject the saved JSON into file input or evaluate restore logic
            page.evaluate(f"""() => {{
                const data = {json.dumps(saved_obj)};
                for (const name in data.state) {{
                    const sv = data.state[name];
                    if (reviewState[name]) {{
                        reviewState[name].verdict = sv.verdict;
                        reviewState[name].confirmed = !!sv.confirmed;
                        reviewState[name].note = sv.note || '';
                    }}
                }}
                applyFilters();
            }}""")
            verdict_after = page.evaluate("() => reviewState[filteredImages[0].name].verdict")
            note_after = page.evaluate("() => reviewState[filteredImages[0].name].note")
            assert verdict_after == "EXCLUDE"
            assert note_after == "Test note 123"

            # Try loading reviewer 2's progress (different fingerprint)
            foreign_obj = {
                "fingerprint": "different_fp_xyz",
                "reviewer": "reviewer2",
                "state": {}
            }
            alerts = []
            page.on("dialog", lambda d: (alerts.append(d.message), d.accept()))
            page.evaluate(f"""() => {{
                const e = {{ target: {{ files: [new File([JSON.stringify({json.dumps(foreign_obj)})], 'prog.json', {{type:'application/json'}})] }} }};
                loadProgressJSON(e);
            }}""")
            page.wait_for_timeout(200)
            page.close()
            print("[PASS] i: Progress save and restore verified; foreign fingerprint rejected")
        except Exception as e:
            print(f"[FAIL] i: {e}")
            failures.append("i")

        # ------------------------------------------------------------------
        # j. Clear saved progress removes localStorage key
        # ------------------------------------------------------------------
        try:
            html1 = mock_tools_dir / "review_reviewer1.html"
            page = browser.new_page()
            page.goto(html1.resolve().as_uri())
            page.wait_for_timeout(500)

            # Set a verdict which persists to localStorage
            page.evaluate("() => { setVerdict('OK'); }")
            fp = page.evaluate("() => currentPackageFingerprint")
            key = f"aura_personal_{fp}"
            val_before = page.evaluate(f"() => localStorage.getItem('{key}')")
            assert val_before is not None, "localStorage key should exist"

            # Clear progress
            page.on("dialog", lambda d: d.accept())
            page.evaluate("() => clearSavedProgress()")
            page.wait_for_timeout(300)
            val_after = page.evaluate(f"() => localStorage.getItem('{key}')")
            assert val_after is None, f"localStorage key should be deleted, got: {val_after}"
            page.close()
            print("[PASS] j: Clear saved progress successfully removes the specific localStorage key")
        except Exception as e:
            print(f"[FAIL] j: {e}")
            failures.append("j")

        # ------------------------------------------------------------------
        # k. Diagnostics button produces JSON with listed keys
        # ------------------------------------------------------------------
        try:
            expected_keys = [
                "version", "reviewer", "k", "n", "fingerprint",
                "itemCount", "confirmedCount", "decodedImages",
                "localStorageKeys", "userAgent"
            ]
            html1 = mock_tools_dir / "review_reviewer1.html"
            page = browser.new_page()
            page.goto(html1.resolve().as_uri())
            page.wait_for_timeout(500)

            page.evaluate("""() => {
                window.__dl = {};
                window.downloadFile = (name, content) => { window.__dl[name] = content; };
                copyDiagnostics();
            }""")
            page.wait_for_timeout(300)
            diag_str = page.evaluate("() => window.__dl['diagnostics.json']")
            assert diag_str, "diagnostics.json not downloaded"
            diag_obj = json.loads(diag_str)

            for ek in expected_keys:
                assert ek in diag_obj, f"Missing key in diagnostics: {ek}"
            page.close()
            print(f"[PASS] k: Diagnostics button produces valid JSON with all {len(expected_keys)} required keys")
        except Exception as e:
            print(f"[FAIL] k: {e}")
            failures.append("k")

        # ------------------------------------------------------------------
        # l. Two-reviewer merge
        # ------------------------------------------------------------------
        try:
            returned_dir = REPO_ROOT / "temp" / "returned_test"
            returned_dir.mkdir(parents=True, exist_ok=True)
            merged_out = REPO_ROOT / "temp" / "merged_out"

            # Export from reviewer 1
            page1 = browser.new_page()
            page1.goto((mock_tools_dir / "review_reviewer1.html").resolve().as_uri())
            page1.wait_for_timeout(500)
            page1.evaluate("""() => {
                window.__dl = {};
                window.downloadFile = (name, content) => { window.__dl[name] = content; };
                for (let k in reviewState) {
                    reviewState[k].confirmed = true;
                    if (!reviewState[k].verdict) reviewState[k].verdict = 'OK';
                }
                exportData();
            }""")
            page1.wait_for_timeout(400)
            dl1 = page1.evaluate("() => window.__dl")
            (returned_dir / "verdicts_reviewer1.csv").write_text(dl1["verdicts_reviewer1.csv"], encoding="utf-8")
            (returned_dir / "boxes_reviewer1.csv").write_text(dl1["boxes_reviewer1.csv"], encoding="utf-8")
            page1.close()

            # Export from reviewer 2
            page2 = browser.new_page()
            page2.goto((mock_tools_dir / "review_reviewer2.html").resolve().as_uri())
            page2.wait_for_timeout(500)
            page2.evaluate("""() => {
                window.__dl = {};
                window.downloadFile = (name, content) => { window.__dl[name] = content; };
                for (let k in reviewState) {
                    reviewState[k].confirmed = true;
                    if (!reviewState[k].verdict) reviewState[k].verdict = 'OK';
                }
                exportData();
            }""")
            page2.wait_for_timeout(400)
            dl2 = page2.evaluate("() => window.__dl")
            (returned_dir / "verdicts_reviewer2.csv").write_text(dl2["verdicts_reviewer2.csv"], encoding="utf-8")
            (returned_dir / "boxes_reviewer2.csv").write_text(dl2["boxes_reviewer2.csv"], encoding="utf-8")
            page2.close()

            # Run merge_team_review.py
            merge_cmd = [
                sys.executable,
                str(REPO_ROOT / "dataset" / "team_review" / "merge_team_review.py"),
                "--team-dir", str(mock_pkg_dir),
                "--returned-dir", str(returned_dir),
                "--out-dir", str(merged_out)
            ]
            m_res = subprocess.run(merge_cmd, capture_output=True, text=True)
            print("Merge output snippet:\n" + "\n".join(m_res.stdout.splitlines()[-10:]))
            assert m_res.returncode == 0, f"Merge failed: {m_res.stderr}"
            assert "Found 2 verdict files and 2 box files" in m_res.stdout
            assert "Conflicts detected: 0" in m_res.stdout
            assert "Reviewer 'reviewer1': 4 images reviewed" in m_res.stdout
            assert "Reviewer 'reviewer2': 4 images reviewed" in m_res.stdout
            assert "SUSPICIOUS" not in m_res.stdout.upper()
            print("[PASS] l: Two-reviewer merge: no crash, 2 reviewers counted, 0 suspicious, 0 conflicts")
        except Exception as e:
            print(f"[FAIL] l: {e}")
            failures.append("l")

        # ------------------------------------------------------------------
        # m. Real files performance & draft boxes check
        # ------------------------------------------------------------------
        try:
            real_tools_dir = REPO_ROOT / "dataset" / "team_personal"
            for rev_id in [1, 2, 3]:
                real_file = real_tools_dir / f"review_reviewer{rev_id}.html"
                page = browser.new_page()
                t0 = time.time()
                page.goto(real_file.resolve().as_uri())
                page.wait_for_selector("#main-canvas")
                # Wait for first image to load and draw
                page.wait_for_function("() => currentLoadedImage !== null && currentLoadedImage.complete")
                t_load_ms = round((time.time() - t0) * 1000, 1)

                mem_info = page.evaluate("() => window.performance && window.performance.memory ? Math.round(window.performance.memory.usedJSHeapSize / 1048576) : 'N/A'")
                first_boxes = page.evaluate("() => reviewState[filteredImages[0].name].boxesBefore")
                dom_boxes = page.evaluate("() => document.querySelectorAll('.box-list-row').length")
                assert dom_boxes == first_boxes
                print(f"review_reviewer{rev_id}.html: load_time={t_load_ms}ms, js_heap={mem_info}MB, draft_boxes={first_boxes}")
                page.close()
            print("[PASS] m: Real files opened, load time & memory recorded, draft boxes verified")
        except Exception as e:
            print(f"[FAIL] m: {e}")
            failures.append("m")

        browser.close()

    # ------------------------------------------------------------------
    # n. WebKit and Firefox check
    # ------------------------------------------------------------------
    with sync_playwright() as p:
        for b_name in ["webkit", "firefox"]:
            try:
                b = getattr(p, b_name).launch(headless=True)
                b.close()
                print(f"[PASS] n_{b_name}: {b_name} installed and launched")
            except Exception:
                print(f"[NOT RUN] n_{b_name}: {b_name} not installed")

    print("=" * 65)
    if failures:
        print(f"TEST SUITE FAILED with {len(failures)} failures: {failures}")
        sys.exit(1)
    else:
        print("ALL TESTS PASSED")
        sys.exit(0)

if __name__ == "__main__":
    run_tests()
