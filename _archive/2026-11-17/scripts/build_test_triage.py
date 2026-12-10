"""
Build dataset/review_pack/test_triage.html
Self-contained HTML triage interface for the 78 test split images.
"""
import os
import csv
import json
from pathlib import Path

def main():
    project_root = Path(__file__).resolve().parent.parent
    review_pack_dir = project_root / "dataset" / "review_pack"
    review_order_csv = review_pack_dir / "review_order.csv"
    labels_dir = review_pack_dir / "labels"
    out_html = review_pack_dir / "test_triage.html"

    NAMES = {
        0: 'spark_plug',
        1: 'carburetor',
        2: 'air_filter',
        3: 'exhaust',
        4: 'drive_chain',
        5: 'battery'
    }

    # Read test items from review_order.csv (preserves tier then disagreement order)
    with open(review_order_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        test_rows = [r for r in reader if r.get("split") == "test"]

    print(f"Loaded {len(test_rows)} test images from review_order.csv")

    items = []
    for r in test_rows:
        img_name = r["image"]
        stem = Path(img_name).stem
        lbl_path = labels_dir / f"{stem}.txt"

        boxes = []
        if lbl_path.exists():
            with open(lbl_path, "r", encoding="utf-8") as lf:
                for line in lf:
                    parts = line.strip().split()
                    if len(parts) >= 5:
                        cls_id = int(parts[0])
                        boxes.append({
                            "clsId": cls_id,
                            "clsName": NAMES.get(cls_id, f"class_{cls_id}"),
                            "cx": float(parts[1]),
                            "cy": float(parts[2]),
                            "w": float(parts[3]),
                            "h": float(parts[4]),
                        })

        items.append({
            "image": img_name,
            "relPath": f"images/{img_name}",
            "tier": r.get("tier", ""),
            "disagreement": r.get("disagreement_count", "0"),
            "classes": r.get("classes", ""),
            "low_res": r.get("low_res", "False"),
            "boxes": boxes
        })

    items_json = json.dumps(items, indent=2)

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Aura Machina - Test Split Triage</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    background: #121212;
    color: #e0e0e0;
    display: flex;
    flex-direction: column;
    height: 100vh;
    overflow: hidden;
  }}
  header {{
    background: #1f1f1f;
    padding: 10px 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid #333;
  }}
  .title-group {{
    display: flex;
    align-items: center;
    gap: 15px;
  }}
  h1 {{ font-size: 1.1rem; color: #fff; }}
  .counter {{
    font-size: 1.1rem;
    font-weight: 700;
    color: #4da6ff;
    background: #162436;
    padding: 3px 10px;
    border-radius: 4px;
    border: 1px solid #23456e;
  }}
  .filename {{
    font-size: 0.95rem;
    font-family: monospace;
    color: #aaa;
  }}
  .meta-tag {{
    font-size: 0.8rem;
    padding: 2px 6px;
    border-radius: 3px;
    background: #2a2a2a;
    color: #bbb;
  }}
  .actions {{
    display: flex;
    gap: 10px;
    align-items: center;
  }}
  button {{
    background: #2d2d2d;
    color: #fff;
    border: 1px solid #444;
    padding: 6px 14px;
    border-radius: 4px;
    cursor: pointer;
    font-size: 0.88rem;
    font-weight: 500;
    transition: all 0.15s ease;
  }}
  button:hover {{ background: #3d3d3d; border-color: #666; }}
  button:active {{ transform: scale(0.98); }}
  .btn-k {{ background: #1b4d24; border-color: #2e7d32; color: #a5d6a7; }}
  .btn-k:hover {{ background: #23632e; }}
  .btn-f {{ background: #5c1d1d; border-color: #c62828; color: #ef9a9a; }}
  .btn-f:hover {{ background: #752525; }}
  .btn-u {{ background: #574610; border-color: #f57f17; color: #fff59d; }}
  .btn-u:hover {{ background: #6e5814; }}
  .btn-export {{ background: #1565c0; border-color: #1976d2; }}
  .btn-export:hover {{ background: #1976d2; }}
  
  .badge {{
    padding: 4px 10px;
    border-radius: 4px;
    font-weight: 700;
    font-size: 0.9rem;
    text-transform: uppercase;
  }}
  .badge-none {{ background: #333; color: #888; }}
  .badge-ok {{ background: #2e7d32; color: #fff; }}
  .badge-fix {{ background: #c62828; color: #fff; }}
  .badge-unsure {{ background: #f57f17; color: #fff; }}

  main {{
    flex: 1;
    display: flex;
    overflow: hidden;
    position: relative;
  }}
  .canvas-container {{
    flex: 1;
    display: flex;
    justify-content: center;
    align-items: center;
    padding: 15px;
    background: #0a0a0a;
    position: relative;
    overflow: auto;
  }}
  canvas {{
    max-width: 100%;
    max-height: 100%;
    box-shadow: 0 4px 20px rgba(0,0,0,0.8);
    border-radius: 4px;
    object-fit: contain;
  }}

  footer {{
    background: #1a1a1a;
    padding: 10px 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-top: 1px solid #333;
    gap: 20px;
  }}
  .note-section {{
    display: flex;
    align-items: center;
    gap: 10px;
    flex: 1;
    max-width: 700px;
  }}
  .note-section label {{ font-size: 0.85rem; color: #888; }}
  .note-input {{
    flex: 1;
    background: #242424;
    border: 1px solid #444;
    color: #fff;
    padding: 6px 12px;
    border-radius: 4px;
    font-size: 0.9rem;
  }}
  .note-input:focus {{ outline: none; border-color: #4da6ff; }}

  .keys-legend {{
    font-size: 0.8rem;
    color: #777;
    display: flex;
    gap: 12px;
  }}
  .keys-legend kbd {{
    background: #292929;
    border: 1px solid #444;
    border-radius: 3px;
    padding: 1px 5px;
    color: #ddd;
    font-family: monospace;
  }}

  /* FIX LIST DRAWER */
  #fix-drawer {{
    position: absolute;
    top: 0;
    right: 0;
    width: 380px;
    height: 100%;
    background: #181818;
    border-left: 1px solid #333;
    box-shadow: -4px 0 20px rgba(0,0,0,0.5);
    display: none;
    flex-direction: column;
    z-index: 100;
  }}
  .drawer-header {{
    padding: 12px 15px;
    background: #202020;
    border-bottom: 1px solid #333;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .drawer-content {{
    flex: 1;
    overflow-y: auto;
    padding: 10px;
  }}
  .fix-item {{
    padding: 8px 10px;
    border-radius: 4px;
    background: #222;
    border: 1px solid #333;
    margin-bottom: 8px;
    cursor: pointer;
  }}
  .fix-item:hover {{ background: #2c2c2c; border-color: #555; }}
  .fix-item-name {{ font-family: monospace; font-size: 0.85rem; color: #ef9a9a; }}
  .fix-item-note {{ font-size: 0.8rem; color: #aaa; margin-top: 4px; }}
</style>
</head>
<body>

<header>
  <div class="title-group">
    <h1>Test Split Triage</h1>
    <div id="counter" class="counter">1/78</div>
    <div id="filename" class="filename">loading...</div>
    <div id="meta-tier" class="meta-tag">tier</div>
    <div id="current-verdict" class="badge badge-none">UNREVIEWED</div>
  </div>
  <div class="actions">
    <button class="btn-k" onclick="setVerdict('OK')">OK (K)</button>
    <button class="btn-f" onclick="setVerdict('FIX')">FIX (F)</button>
    <button class="btn-u" onclick="setVerdict('unsure')">Unsure (U)</button>
    <button onclick="prevImage()">&larr; Prev</button>
    <button onclick="nextImage()">Next &rarr;</button>
    <button id="toggle-fix-btn" onclick="toggleFixList()">Show FIX list</button>
    <button id="export-btn" class="btn-export" onclick="exportCSV()">Export CSV</button>
  </div>
</header>

<main>
  <div class="canvas-container">
    <canvas id="viewport"></canvas>
  </div>
  <div id="fix-drawer">
    <div class="drawer-header">
      <h3 style="font-size: 0.95rem; color: #ef9a9a;">FIX List (<span id="fix-count">0</span>)</h3>
      <button onclick="toggleFixList()" style="padding: 2px 8px;">&times;</button>
    </div>
    <div id="fix-content" class="drawer-content"></div>
  </div>
</main>

<footer>
  <div class="note-section">
    <label for="note-input">Note:</label>
    <input type="text" id="note-input" class="note-input" placeholder="Type a note (press Enter to save)..." oninput="saveCurrentNote(this.value)">
  </div>
  <div class="keys-legend">
    <span><kbd>&larr;</kbd> Prev</span>
    <span><kbd>&rarr;</kbd> Next</span>
    <span><kbd>K</kbd> OK</span>
    <span><kbd>F</kbd> FIX</span>
    <span><kbd>U</kbd> Unsure</span>
  </div>
</footer>

<script>
const items = {items_json};
let currentIndex = 0;
const STORAGE_KEY = 'aura_machina_test_triage_v1';
let triageData = {{}};

// Load from localStorage
try {{
  const raw = localStorage.getItem(STORAGE_KEY);
  if (raw) {{
    triageData = JSON.parse(raw);
  }}
}} catch (e) {{
  console.warn('Could not access localStorage', e);
}}

const canvas = document.getElementById('viewport');
const ctx = canvas.getContext('2d');
const counterEl = document.getElementById('counter');
const filenameEl = document.getElementById('filename');
const metaTierEl = document.getElementById('meta-tier');
const verdictEl = document.getElementById('current-verdict');
const noteInput = document.getElementById('note-input');
const fixDrawer = document.getElementById('fix-drawer');
const fixCountEl = document.getElementById('fix-count');
const fixContentEl = document.getElementById('fix-content');

let currentImage = new Image();

function renderImage() {{
  if (!items.length) return;
  const item = items[currentIndex];
  counterEl.textContent = `${{currentIndex + 1}}/${{items.length}}`;
  filenameEl.textContent = item.image;
  metaTierEl.textContent = `${{item.tier}} (disagree: ${{item.disagreement}})`;

  // Verdict state
  const saved = triageData[item.image] || {{ verdict: null, note: '' }};
  updateVerdictBadge(saved.verdict);
  noteInput.value = saved.note || '';

  // Draw image and boxes
  currentImage = new Image();
  currentImage.onload = () => {{
    canvas.width = currentImage.naturalWidth;
    canvas.height = currentImage.naturalHeight;
    ctx.drawImage(currentImage, 0, 0);

    // Draw draft boxes only (Do NOT draw model predictions)
    item.boxes.forEach(box => {{
      const x = (box.cx - box.w / 2) * canvas.width;
      const y = (box.cy - box.h / 2) * canvas.height;
      const w = box.w * canvas.width;
      const h = box.h * canvas.height;

      // Box outline
      const strokeW = Math.max(3, Math.round(canvas.width * 0.0035));
      ctx.lineWidth = strokeW;
      ctx.strokeStyle = '#00e676';
      ctx.strokeRect(x, y, w, h);

      // Label background & text
      const fontSize = Math.max(16, Math.round(canvas.width * 0.02));
      ctx.font = `bold ${{fontSize}}px sans-serif`;
      const text = box.clsName;
      const textMetrics = ctx.measureText(text);
      const padding = 6;
      const textBgH = fontSize + padding * 2;
      const textBgW = textMetrics.width + padding * 2;
      const bgY = Math.max(0, y - textBgH);

      ctx.fillStyle = 'rgba(0, 0, 0, 0.75)';
      ctx.fillRect(x, bgY, textBgW, textBgH);

      ctx.fillStyle = '#00e676';
      ctx.fillText(text, x + padding, bgY + fontSize + padding / 2);
    }});
  }};
  currentImage.src = item.relPath;
}}

function updateVerdictBadge(verdict) {{
  verdictEl.className = 'badge';
  if (verdict === 'OK') {{
    verdictEl.textContent = 'OK';
    verdictEl.classList.add('badge-ok');
  }} else if (verdict === 'FIX') {{
    verdictEl.textContent = 'FIX';
    verdictEl.classList.add('badge-fix');
  }} else if (verdict === 'unsure') {{
    verdictEl.textContent = 'UNSURE';
    verdictEl.classList.add('badge-unsure');
  }} else {{
    verdictEl.textContent = 'UNREVIEWED';
    verdictEl.classList.add('badge-none');
  }}
}}

function setVerdict(v) {{
  const item = items[currentIndex];
  if (!triageData[item.image]) {{
    triageData[item.image] = {{ verdict: v, note: noteInput.value }};
  }} else {{
    triageData[item.image].verdict = v;
    triageData[item.image].note = noteInput.value;
  }}
  saveData();
  updateVerdictBadge(v);
  updateFixList();
}}

function saveCurrentNote(val) {{
  const item = items[currentIndex];
  if (!triageData[item.image]) {{
    triageData[item.image] = {{ verdict: null, note: val }};
  }} else {{
    triageData[item.image].note = val;
  }}
  saveData();
  updateFixList();
}}

function saveData() {{
  try {{
    localStorage.setItem(STORAGE_KEY, JSON.stringify(triageData));
  }} catch (e) {{
    console.warn('Storage save failed', e);
  }}
}}

function nextImage() {{
  if (currentIndex < items.length - 1) {{
    currentIndex++;
    renderImage();
  }}
}}

function prevImage() {{
  if (currentIndex > 0) {{
    currentIndex--;
    renderImage();
  }}
}}

function jumpToIndex(idx) {{
  if (idx >= 0 && idx < items.length) {{
    currentIndex = idx;
    renderImage();
  }}
}}

function toggleFixList() {{
  const isShown = fixDrawer.style.display === 'flex';
  fixDrawer.style.display = isShown ? 'none' : 'flex';
  if (!isShown) updateFixList();
}}

function updateFixList() {{
  const fixList = [];
  items.forEach((item, idx) => {{
    const d = triageData[item.image];
    if (d && d.verdict === 'FIX') {{
      fixList.push({{ item, idx, note: d.note }});
    }}
  }});
  fixCountEl.textContent = fixList.length;
  fixContentEl.innerHTML = '';
  if (!fixList.length) {{
    fixContentEl.innerHTML = '<div style="color:#777; padding:10px;">No images marked FIX.</div>';
    return;
  }}
  fixList.forEach(entry => {{
    const div = document.createElement('div');
    div.className = 'fix-item';
    div.innerHTML = `
      <div class="fix-item-name">#${{entry.idx + 1}} - ${{entry.item.image}}</div>
      <div class="fix-item-note">${{entry.note ? escapeHtml(entry.note) : '<i>No note</i>'}}</div>
    `;
    div.onclick = () => {{
      jumpToIndex(entry.idx);
    }};
    fixContentEl.appendChild(div);
  }});
}}

function escapeHtml(str) {{
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}}

function exportCSV() {{
  const rows = [['new_name', 'verdict', 'note']];
  items.forEach(item => {{
    const saved = triageData[item.image] || {{ verdict: '', note: '' }};
    const v = saved.verdict || '';
    const n = (saved.note || '').replace(/"/g, '""');
    rows.push([item.image, v, `"${{n}}"`]);
  }});

  const csvContent = rows.map(r => r.join(',')).join('\\n');
  const blob = new Blob([csvContent], {{ type: 'text/csv;charset=utf-8;' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.id = 'download-anchor';
  a.href = url;
  a.download = 'test_triage.csv';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  return csvContent;
}}

// Keyboard navigation
window.addEventListener('keydown', (e) => {{
  if (document.activeElement === noteInput) {{
    if (e.key === 'Escape') {{
      noteInput.blur();
    }}
    return;
  }}
  if (e.key === 'ArrowRight') {{
    e.preventDefault();
    nextImage();
  }} else if (e.key === 'ArrowLeft') {{
    e.preventDefault();
    prevImage();
  }} else if (e.key === 'k' || e.key === 'K') {{
    e.preventDefault();
    setVerdict('OK');
  }} else if (e.key === 'f' || e.key === 'F') {{
    e.preventDefault();
    setVerdict('FIX');
  }} else if (e.key === 'u' || e.key === 'U') {{
    e.preventDefault();
    setVerdict('unsure');
  }}
}});

// Initial render
window.addEventListener('DOMContentLoaded', () => {{
  renderImage();
  updateFixList();
}});
</script>
</body>
</html>
"""

    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"Generated {out_html} ({len(html_content)} bytes)")

if __name__ == "__main__":
    main()

