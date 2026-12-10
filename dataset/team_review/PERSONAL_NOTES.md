# PERSONAL_NOTES.md — review_tool.html Code Map

## (a) Load-files function (builds item list from picked folder)
- Function: `handleFolderSelect(e)` — lines 641–870
- Reads `e.target.files`, normalises paths, detects package root, categorises images/labels/csv by stem,
  reads rules.txt, classes.txt, parses label .txt files, parses index.csv via `parseCSV()`, then calls
  `initReviewState()` and `applyFilters()`.
- Builds `allImages` (array of {name, split, class_folder, source_type, tier, low_res, synthetic_suspected, prefill_verdict})
  either from index.csv (line 789-790) or as a fallback from imageFiles (lines 791-797).

## (b) Shard k-of-N filter (fields read)
- Function: `applyFilters()` — lines 984–1013
- Reads: `document.getElementById('shard-k').value` and `document.getElementById('shard-n').value` (lines 986-987).
- Calls `getSortedImages()` first, then: `const sharded = sorted.filter((item, idx) => (idx % n) === (k - 1));` (line 992)
- Also reads `filter-split` (line 988) and `filter-verdict` (line 989) for attribute filters.

## (c) Sort order (getSortedImages)
- Function: `getSortedImages()` — lines 964–982
- Sort key (in order):
  1. `splitPriority[item.split]` where splitPriority = {test:0, val:1, train:2, clutch_set:3}, unknown → 9
  2. `tierPriority[item.tier]` (only when split === 'test') where tierPriority = {manual_check:0, manual_review:1, auto_cleaned:2}, unknown → 9
  3. `a.name.localeCompare(b.name)` (line 979)

## (d) boxes_before computation
- In `initReviewState()` — lines 899–957
- For new items (no saved state): `boxesBefore: draftCount` where `draftCount = draftBoxes.length` and
  `draftBoxes` = deep copy of `draftLabelsMap[stem]` (lines 929-930, 949).
- For restored items: `reviewState[name].boxesBefore = draftCount` overwritten from draftLabelsMap (line 935).
  ALWAYS uses draftLabelsMap count as ground truth.

## (e) Export function names
- `exportData()` — lines 2048–2124 (builds both CSV arrays, calls downloadFile twice)
- `downloadFile(filename, content, mimeType)` — lines 2126–2134 (creates blob URL, clicks link)
- `saveProgressJSON()` — lines 1830–1842 (saves progress JSON file)
- `loadProgressJSON(e)` — lines 1844–1861 (loads progress JSON file)

## (f) "reviewed" count and progress bar
- `updateProgressStats(shardedList)` — lines 1015–1027
- Counts items where `st.verdict && !st.isPrefilled` OR `st.verdict && st.isPrefilled` (lines 1019-1020),
  effectively: any item with a non-empty verdict is counted as reviewed.
- Renders to: `#progress-reviewed`, `#progress-total`, `#progress-percent` (lines 1024-1026).
- Called from `applyFilters()` (line 1004) with the full sharded list.

## (g) prefill_verdict application
- In `initReviewState()` — lines 936–954 (new items path)
- If `item.prefill_verdict === 'OK'` or `'FIX'`: sets `v = item.prefill_verdict` and `isPrefilled = true` (lines 939-942).
- Stored in `reviewState[name].verdict = v` and `reviewState[name].isPrefilled = isPrefilled` (lines 944-945).
- In `updateHeaderInfo()` line 1100: badge shows `${v} (prefilled)` and gets class `badge-prefilled`.

## (h) localStorage read and write
- Read: in `initReviewState()` lines 907–924 — `localStorage.getItem('aura_team_review_state')`;
  checks fingerprint before using (lines 912-922).
- Write: `saveStateToStorage()` — lines 1864–1875 — `localStorage.setItem('aura_team_review_state', JSON.stringify(payload))`
  where payload = {fingerprint: currentPackageFingerprint, state: reviewState}.
- Called from: `markEdited()` (line 1783), `setVerdict()` (line 1801), `updateExcludeData()` (line 1812),
  and `loadProgressJSON()` restore path (line 1856).
