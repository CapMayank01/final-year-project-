# audit_scripts/patch_tool.py
from pathlib import Path

html_path = Path(r"dataset/team_review/review_tool.html")
content = html_path.read_text(encoding="utf-8")

# 1. Update Title
content = content.replace("<title>Aura Machina - Team Review Tool v2</title>", "<title>Aura Machina - Team Review Tool v3</title>")

# 2. Add labels-warning-banner right after rules-banner if not already there
warning_banner = """
<!-- Labels Warning Banner (v3) -->
<div id="labels-warning-banner" style="display:none; background:#b71c1c; color:#fff; padding:8px 16px; font-weight:bold; font-size:0.85rem; border-bottom:2px solid #ff5252; align-items:center; justify-content:space-between; z-index:100;">
  <span>&#9888; Labels not loaded. Pick the folder that contains images/, labels/ and index.csv</span>
  <label style="display:flex; align-items:center; gap:6px; font-size:0.8rem; font-weight:normal; cursor:pointer;">
    <input type="checkbox" id="chk-ignore-missing-labels" onchange="onOverrideCheckboxChanged()"> I know the draft boxes are missing
  </label>
</div>
"""
if "id=\"labels-warning-banner\"" not in content:
    target = '</div>\n\n<!-- Header Controls -->'
    assert target in content, "Target for labels-warning-banner not found"
    content = content.replace(target, '</div>' + warning_banner + '\n<!-- Header Controls -->')

# 3. Add startup-report-modal right before <script> if not already there
startup_modal = """
<!-- Startup Diagnostics Modal (v3) -->
<div id="startup-report-modal" style="display:none; position:fixed; top:0; left:0; right:0; bottom:0; background:rgba(0,0,0,0.85); align-items:center; justify-content:center; z-index:1100;">
  <div class="modal-card" style="max-width:540px; text-align:left; background:var(--bg-panel); border:1px solid var(--border); padding:20px; border-radius:8px;">
    <h2 style="margin-bottom:12px; color:#fff; font-size:1.2rem; border-bottom:1px solid var(--border); padding-bottom:8px;">Package Load Diagnostics</h2>
    <div id="startup-report-content" style="font-size:0.85rem; line-height:1.6; color:#ccc; max-height:360px; overflow-y:auto; margin-bottom:16px;"></div>
    <div style="text-align:right;">
      <button class="primary" onclick="document.getElementById('startup-report-modal').style.display='none'">Dismiss</button>
    </div>
  </div>
</div>
"""
if "id=\"startup-report-modal\"" not in content:
    target = '</div>\n\n<script>'
    assert target in content, "Target for startup-report-modal not found"
    content = content.replace(target, '</div>' + startup_modal + '\n<script>')

# 4. Replace handleFolderSelect function
start_marker = "async function handleFolderSelect(e) {"
end_marker = "  // Apply partition and filters\n  applyFilters();\n}"
idx_start = content.find(start_marker)
assert idx_start != -1, "handleFolderSelect start not found"
idx_end = content.find(end_marker, idx_start)
assert idx_end != -1, "handleFolderSelect end not found"
end_pos = idx_end + len(end_marker)

new_js_logic = """let currentPackageFingerprint = null;

function onOverrideCheckboxChanged() {
  const chk = document.getElementById('chk-ignore-missing-labels');
  const exportBtn = document.getElementById('btn-export');
  if (chk.checked) {
    exportBtn.disabled = false;
    exportBtn.title = '';
  } else {
    exportBtn.disabled = true;
    exportBtn.title = 'Export disabled: labels not loaded';
  }
}

async function handleFolderSelect(e) {
  const files = Array.from(e.target.files);
  if (!files.length) return;
  
  document.getElementById('load-status').textContent = `Loading ${files.length} files...`;
  
  // Normalize paths and detect package root
  const fileItems = files.map(f => {
    const rel = (f.webkitRelativePath || f.name).replace(/\\\\/g, '/');
    return { file: f, name: f.name, rel: rel };
  });

  let detectedRoot = '';
  // Check index.csv candidates
  const indexCandidates = fileItems.filter(item => item.name.toLowerCase() === 'index.csv');
  if (indexCandidates.length > 0) {
    let best = indexCandidates[0];
    let bestScore = -1;
    for (const cand of indexCandidates) {
      const dir = cand.rel.includes('/') ? cand.rel.slice(0, cand.rel.lastIndexOf('/') + 1) : '';
      const score = fileItems.filter(it => it.rel.startsWith(dir) && (it.rel.includes('/images/') || it.rel.includes('/labels/'))).length;
      if (score > bestScore) {
        bestScore = score;
        best = cand;
      }
    }
    detectedRoot = best.rel.includes('/') ? best.rel.slice(0, best.rel.lastIndexOf('/') + 1) : '';
  } else {
    const dirCounts = {};
    for (const it of fileItems) {
      const idx = it.rel.lastIndexOf('/');
      if (idx !== -1) {
        const parent = it.rel.slice(0, idx + 1);
        if (parent.endsWith('/images/') || parent.endsWith('/labels/')) {
          const grand = parent.slice(0, parent.lastIndexOf('/', parent.length - 2) + 1);
          dirCounts[grand] = (dirCounts[grand] || 0) + 1;
        }
      }
    }
    let maxCnt = 0;
    for (const d in dirCounts) {
      if (dirCounts[d] > maxCnt) {
        maxCnt = dirCounts[d];
        detectedRoot = d;
      }
    }
  }

  let indexFile = null;
  let classesFile = null;
  let rulesFile = null;
  const imageFilesByStem = {};
  const labelFilesByStem = {};

  for (const item of fileItems) {
    const f = item.file;
    const name = item.name;
    const lowerName = name.toLowerCase();
    const rel = item.rel;

    if (lowerName === 'index.csv' && (!detectedRoot || rel.startsWith(detectedRoot))) {
      indexFile = f;
    } else if (lowerName === 'classes.txt' && (!detectedRoot || rel.startsWith(detectedRoot))) {
      classesFile = f;
    } else if (lowerName === 'rules.txt' && (!detectedRoot || rel.startsWith(detectedRoot))) {
      rulesFile = f;
    } else if (name.match(/\\.(jpe?g|png|webp)$/i)) {
      const stem = name.replace(/\\.[^/.]+$/, '').toLowerCase();
      const inImagesDir = rel.includes('/images/') || rel.startsWith('images/');
      const underRoot = !detectedRoot || rel.startsWith(detectedRoot);
      if (!imageFilesByStem[stem] || (underRoot && inImagesDir) || (!imageFilesByStem[stem].inImagesDir && inImagesDir)) {
        imageFilesByStem[stem] = { file: f, name: name, inImagesDir: inImagesDir, underRoot: underRoot };
      }
    } else if (name.match(/\\.txt$/i) && lowerName !== 'classes.txt' && lowerName !== 'rules.txt' && !lowerName.startsWith('readme')) {
      const stem = name.replace(/\\.[^/.]+$/, '').toLowerCase();
      const inLabelsDir = rel.includes('/labels/') || rel.startsWith('labels/');
      const underRoot = !detectedRoot || rel.startsWith(detectedRoot);
      if (!labelFilesByStem[stem] || (underRoot && inLabelsDir) || (!labelFilesByStem[stem].inLabelsDir && inLabelsDir)) {
        labelFilesByStem[stem] = { file: f, name: name, inLabelsDir: inLabelsDir, underRoot: underRoot };
      }
    }
  }

  // Read rules.txt
  if (rulesFile) {
    try {
      const text = await rulesFile.text();
      document.getElementById('rules-text').innerHTML = `<strong>Rules:</strong> ${escapeHtml(text.trim())}`;
    } catch(err) { console.warn(err); }
  }

  // Read classes.txt
  if (classesFile) {
    try {
      const text = await classesFile.text();
      const lines = text.split(/\\r?\\n/).map(l => l.trim()).filter(l => l.length > 0);
      if (lines.length > 0) classNames = lines;
    } catch(err) { console.warn(err); }
  }
  renderClassLegend();
  renderPaletteBar();

  // Create Object URLs for images
  for (const stem in imageFilesByStem) {
    const entry = imageFilesByStem[stem];
    const blobUrl = URL.createObjectURL(entry.file);
    imageBlobMap[entry.name] = blobUrl;
    imageBlobMap[entry.name.toLowerCase()] = blobUrl;
    imageBlobMap[stem] = blobUrl;
  }

  // Parse all label files with tolerant parser
  draftLabelsMap = {};
  let totalInvalidLines = 0;
  for (const stem in labelFilesByStem) {
    try {
      const text = await labelFilesByStem[stem].file.text();
      const boxes = [];
      const lines = text.split(/\\r?\\n/);
      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) continue;
        const parts = trimmed.split(/\\s+/);
        if (parts.length === 5) {
          const cid = parseInt(parts[0], 10);
          const cx = parseFloat(parts[1]);
          const cy = parseFloat(parts[2]);
          const w = parseFloat(parts[3]);
          const h = parseFloat(parts[4]);
          if (!isNaN(cid) && cid >= 0 && cid <= 6 &&
              !isNaN(cx) && cx >= 0.0 && cx <= 1.0 &&
              !isNaN(cy) && cy >= 0.0 && cy <= 1.0 &&
              !isNaN(w) && w > 0.0 && w <= 1.0 &&
              !isNaN(h) && h > 0.0 && h <= 1.0) {
            boxes.push({ class_id: cid, cx, cy, w, h });
          } else {
            totalInvalidLines++;
          }
        } else {
          totalInvalidLines++;
        }
      }
      draftLabelsMap[stem] = boxes;
    } catch(err) { console.warn(err); }
  }

  // Parse index.csv
  if (indexFile) {
    const text = await indexFile.text();
    allImages = parseCSV(text);
  } else {
    allImages = Object.values(imageFilesByStem).map(entry => ({
      name: entry.name,
      split: 'train',
      tier: 'auto_cleaned',
      prefill_verdict: ''
    }));
  }

  // Compute Diagnostics
  const totalImages = allImages.length;
  const totalLabelFiles = Object.keys(labelFilesByStem).length;
  let matchingCount = 0;
  let imagesWithBoxes = 0;
  let imagesWithEmptyLabel = 0;
  const unmatchedImages = [];
  for (const it of allImages) {
    const st = it.name.replace(/\\.[^/.]+$/, '').toLowerCase();
    if (draftLabelsMap[st] !== undefined) {
      matchingCount++;
      if (draftLabelsMap[st].length > 0) imagesWithBoxes++;
      else imagesWithEmptyLabel++;
    } else {
      unmatchedImages.push(it.name);
    }
  }

  const unmatchedLabels = [];
  const imageStems = new Set(allImages.map(it => it.name.replace(/\\.[^/.]+$/, '').toLowerCase()));
  for (const st in labelFilesByStem) {
    if (!imageStems.has(st)) unmatchedLabels.push(labelFilesByStem[st].name);
  }

  // Display Startup Diagnostics Modal
  const modalContent = document.getElementById('startup-report-content');
  if (modalContent) {
    modalContent.innerHTML = `
      <table style="width:100%; border-collapse:collapse;">
        <tr><td style="padding:4px 0; color:#aaa;">Images found:</td><td style="font-weight:bold; text-align:right;">${totalImages}</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">Label files found:</td><td style="font-weight:bold; text-align:right;">${totalLabelFiles}</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">Images with matching label:</td><td style="font-weight:bold; text-align:right; color:#81c784;">${matchingCount} / ${totalImages} (${totalImages ? Math.round(matchingCount*100/totalImages) : 0}%)</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">Images with &ge; 1 box:</td><td style="font-weight:bold; text-align:right;">${imagesWithBoxes}</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">Images with empty label (0 boxes):</td><td style="font-weight:bold; text-align:right;">${imagesWithEmptyLabel}</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">Unmatched images:</td><td style="font-weight:bold; text-align:right; color:${unmatchedImages.length ? '#ffb74d' : '#81c784'};">${unmatchedImages.length}${unmatchedImages.length ? ' (first 5: ' + escapeHtml(unmatchedImages.slice(0, 5).join(', ')) + ')' : ''}</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">Unmatched labels:</td><td style="font-weight:bold; text-align:right;">${unmatchedLabels.length}${unmatchedLabels.length ? ' (first 5: ' + escapeHtml(unmatchedLabels.slice(0, 5).join(', ')) + ')' : ''}</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">Invalid label lines skipped:</td><td style="font-weight:bold; text-align:right;">${totalInvalidLines}</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">index.csv found:</td><td style="font-weight:bold; text-align:right;">${indexFile ? 'Yes' : 'No (fallback)'}</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">classes.txt found:</td><td style="font-weight:bold; text-align:right;">${classesFile ? 'Yes' : 'No'}</td></tr>
        <tr><td style="padding:4px 0; color:#aaa;">Browser / Platform:</td><td style="font-size:0.75rem; text-align:right; color:#888;">${escapeHtml(navigator.userAgent)}</td></tr>
      </table>
    `;
    document.getElementById('startup-report-modal').style.display = 'flex';
  }

  // Loud Failure & Export Lock
  const labelsMissing = (totalLabelFiles === 0) || (totalImages > 0 && (matchingCount / totalImages) < 0.9);
  const banner = document.getElementById('labels-warning-banner');
  const exportBtn = document.getElementById('btn-export');
  const chkOverride = document.getElementById('chk-ignore-missing-labels');
  if (labelsMissing) {
    banner.style.display = 'flex';
    chkOverride.checked = false;
    exportBtn.disabled = true;
    exportBtn.title = 'Export disabled: labels not loaded';
  } else {
    banner.style.display = 'none';
    exportBtn.disabled = false;
    exportBtn.title = '';
  }

  // Initialise reviewState
  initReviewState();

  // Hide modal
  document.getElementById('folder-modal').style.display = 'none';
  document.getElementById('load-status').textContent = `Loaded (${allImages.length} images)`;

  // Apply partition and filters
  applyFilters();
}"""

content = content[:idx_start] + new_js_logic + content[end_pos:]

# 5. Replace initReviewState function
init_start_marker = "function initReviewState() {"
init_end_marker = "    }\n  }\n}"
idx_istart = content.find(init_start_marker)
assert idx_istart != -1, "initReviewState start not found"
idx_iend = content.find(init_end_marker, idx_istart)
assert idx_iend != -1, "initReviewState end not found"
init_end_pos = idx_iend + len(init_end_marker)

new_init_state = """function initReviewState() {
  const sortedNames = allImages.map(it => it.name).sort();
  currentPackageFingerprint = {
    imageCount: sortedNames.length,
    firstImage: sortedNames[0] || '',
    lastImage: sortedNames[sortedNames.length - 1] || ''
  };

  let saved = {};
  try {
    const raw = localStorage.getItem('aura_team_review_state');
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && parsed.fingerprint) {
        if (parsed.fingerprint.imageCount === currentPackageFingerprint.imageCount &&
            parsed.fingerprint.firstImage === currentPackageFingerprint.firstImage &&
            parsed.fingerprint.lastImage === currentPackageFingerprint.lastImage) {
          saved = parsed.state || {};
        } else {
          console.warn('Ignoring localStorage: fingerprint mismatch', parsed.fingerprint, currentPackageFingerprint);
        }
      } else {
        console.warn('Ignoring un-fingerprinted legacy localStorage to prevent data corruption');
      }
    }
  } catch(e) { console.warn('Failed to load localStorage', e); }

  for (const item of allImages) {
    const name = item.name;
    const stem = name.replace(/\\.[^/.]+$/, '').toLowerCase();
    const draftBoxes = draftLabelsMap[stem] ? JSON.parse(JSON.stringify(draftLabelsMap[stem])) : [];
    const draftCount = draftBoxes.length;

    if (saved[name]) {
      reviewState[name] = saved[name];
      // Ground truth draft count: ALWAYS use draftLabelsMap count
      reviewState[name].boxesBefore = draftCount;
    } else {
      let v = '';
      let isPrefilled = false;
      if (item.prefill_verdict === 'OK' || item.prefill_verdict === 'FIX') {
        v = item.prefill_verdict;
        isPrefilled = true;
      }
      reviewState[name] = {
        verdict: v,
        isPrefilled: isPrefilled,
        reason: '',
        note: '',
        boxes: draftBoxes,
        boxesBefore: draftCount,
        boxesDeleted: 0,
        boxesAdded: 0,
        classChanges: 0,
        reviewedAt: ''
      };
    }
  }
}"""

content = content[:idx_istart] + new_init_state + content[init_end_pos:]

# 6. Replace saveStateToStorage function
save_start_marker = "function saveStateToStorage() {"
save_end_marker = "    console.warn('localStorage autosave failed', e);\n  }\n}"
idx_sstart = content.find(save_start_marker)
assert idx_sstart != -1, "saveStateToStorage start not found"
idx_send = content.find(save_end_marker, idx_sstart)
assert idx_send != -1, "saveStateToStorage end not found"
save_end_pos = idx_send + len(save_end_marker)

new_save_state = """function saveStateToStorage() {
  try {
    const payload = {
      fingerprint: currentPackageFingerprint,
      state: reviewState
    };
    localStorage.setItem('aura_team_review_state', JSON.stringify(payload));
  } catch(e) {
    console.warn('localStorage autosave failed', e);
  }
}"""

content = content[:idx_sstart] + new_save_state + content[save_end_pos:]

# 7. Add export guard in exportData
old_export_guard = "  // Build verdicts_<reviewer>.csv"
assert old_export_guard in content, "old_export_guard not found"
new_export_guard = """  // Export Guard (v3): Check for suspicious OK verdicts with 0 boxesBefore
  let suspiciousOkCount = 0;
  const suspiciousOkNames = [];
  for (const item of filteredImages) {
    const st = reviewState[item.name];
    if (!st || st.verdict !== 'OK') continue;
    const stem = item.name.replace(/\\.[^/.]+$/, '').toLowerCase();
    const draftHasBoxes = draftLabelsMap[stem] && draftLabelsMap[stem].length > 0;
    const noLabelMatched = (draftLabelsMap[stem] === undefined);
    if (st.boxesBefore === 0 && (draftHasBoxes || noLabelMatched)) {
      suspiciousOkCount++;
      suspiciousOkNames.push(item.name);
    }
  }
  if (suspiciousOkCount > 0) {
    const sample = suspiciousOkNames.slice(0, 5).join(', ');
    const proceed = confirm(`WARNING: ${suspiciousOkCount} images marked OK have boxes_before=0 but had draft boxes (or missing draft labels)!\\nExamples: ${sample}\\n\\nExporting this may corrupt labels. Do you still wish to proceed?`);
    if (!proceed) return;
  }

  // Build verdicts_<reviewer>.csv"""

content = content.replace(old_export_guard, new_export_guard, 1)

# 8. Update Footer version
content = content.replace("| v2</div>", "| v3</div>")

html_path.write_text(content, encoding="utf-8")
print(f"Patched {html_path} successfully. Total length: {len(content)}")
