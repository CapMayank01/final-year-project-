# Team Review Tool v2 — UX Upgrade Plan

**Created**: 2026-11-17T11:27+05:30  
**Goal**: Upgrade editing UX in `dataset/team_review/review_tool.html` (v1 → v2).

## Preserved (must NOT change)
- Export columns: `verdicts_*.csv` (12 cols: name,split,verdict,reason,note,reviewer,boxes_before,boxes_after,boxes_deleted,boxes_added,class_changes,reviewed_at)
- Export columns: `boxes_*.csv` (6 cols: name,class_id,cx,cy,w,h)
- Progress JSON format, sharding, verdict keys (K/F/X), folder loading, rules banner

## 7 Changes

| # | Feature | Implementation |
|---|---------|----------------|
| 1 | Class palette bar | New `#class-palette-bar` div between header and workspace. 7 `palette-btn` buttons with swatch+number+name. `renderPaletteBar()`. Active highlighted. Keys 1-7 same. |
| 2 | Draw-then-classify popup | `#class-popup` with popup-grid of 7 buttons. `showClassPopup()` after mouseup on new box ≥8×8px. 1-7 or click confirms via `confirmPopupClass()`. Esc cancels via `cancelPopupBox()`. Auto-apply activeClassId if user starts another action. |
| 3 | Box list panel | `#box-list-panel` in sidebar. `renderBoxList()` after every state change. Rows: swatch, class dropdown, delete btn. Hover row highlights box, click selects. |
| 4 | Draw mode hint | `#draw-hint` text under canvas. Static text. |
| 5 | Bigger handles | `drawHandle()` uses 8/zoom size, blue outline (#1565c0). |
| 6 | Zoom/Pan | `zoomLevel`, `panX`, `panY` state. `drawScene()` applies `ctx.translate/scale`. `getCanvasCoords()` inverts transform. Wheel zooms around pointer. Space+drag or middle-btn pans. Key 0 resets. `#zoom-indicator` shows percentage. |
| 7 | Rules banner | Unchanged. |

## Steps & Verification

### Step 1: Plan — this file ✓

### Step 2: HTML already written (previous session)
- **File**: `dataset/team_review/review_tool.html`
- **Verify**: Open in Playwright headless, load mock folder, check no console errors, check all 7 UI elements present.

### Step 3: Playwright test script
- **File**: `scratch/test_v2.py`  
- **Tests** (on 12-image mock at `temp/mock_team_review/`):
  1. Load folder → 12 images, first image shown
  2. Draw box → popup visible → press 3 → class_id=2 in export → boxes_after +1
  3. Change class via box-list dropdown → class_changes increments
  4. Delete from list btn → boxes_deleted +1; Delete key → boxes_deleted +2
  5. Zoom in (wheel), draw box, zoom out → normalised coords in [0,1]
  6. Esc after drawing removes box; tiny drag < 8px creates nothing
  7. Export CSVs: verdicts header == 12 cols, boxes header == 6 cols, exact column names match v1
  8. merge_team_review.py --self-test passes

### Step 4: Rebuild zip
- Repack `dataset/team_review.zip`
- **Verify**: zip contains review_tool.html, size printed

### Step 5: RUNLOG.md update

### Step 6: Final report (< 20 lines)

## Risks
- Zoom transforms vs normalised coords: mitigated by inverting transform in `getCanvasCoords()`
- Class popup keyboard conflict: mitigated by checking `popupVisible` before other key handlers
- PowerShell quoting: all Python via scratch scripts + `cmd /c`
