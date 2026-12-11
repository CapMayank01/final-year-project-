import os
import re
import json

ROOT = r"E:\desktop1\ml\AuraMachina"
APP_DIR = os.path.join(ROOT, "android_app", "app")

# 1. Read build.gradle.kts dependencies
build_gradle_path = os.path.join(APP_DIR, "build.gradle.kts")
with open(build_gradle_path, "r", encoding="utf-8") as f:
    gradle_content = f.read()

deps = []
for line in gradle_content.splitlines():
    line_clean = line.strip()
    if line_clean.startswith("implementation(") or line_clean.startswith("api(") or line_clean.startswith("compileOnly("):
        deps.append(line_clean)

# 2. Read all Kotlin files
kt_files = {}
for root_dir, dirs, files in os.walk(APP_DIR):
    for f in files:
        if f.endswith(".kt"):
            full_p = os.path.join(root_dir, f)
            rel = os.path.relpath(full_p, ROOT).replace("\\", "/")
            with open(full_p, "r", encoding="utf-8") as kf:
                kt_files[rel] = kf.read()

print(f"Total Kotlin files: {len(kt_files)}")

# 3. Check declared dependencies usage
dep_usage = {}
# Known dependency package mappings
dep_pkg_map = {
    "androidx.core:core-ktx": ["androidx.core."],
    "androidx.lifecycle:lifecycle-runtime-ktx": ["androidx.lifecycle."],
    "androidx.activity:activity-compose": ["androidx.activity.compose"],
    "androidx.compose.ui:ui": ["androidx.compose.ui"],
    "androidx.compose.material3:material3": ["androidx.compose.material3"],
    "com.google.dagger:hilt-android": ["dagger.hilt", "@HiltAndroidApp", "@AndroidEntryPoint", "@Module", "@Provides", "@InstallIn", "@Inject"],
    "com.google.mediapipe:tasks-genai": ["com.google.mediapipe.tasks.genai"],
    "org.tensorflow:tensorflow-lite": ["org.tensorflow.lite"],
    "org.tensorflow:tensorflow-lite-support": ["org.tensorflow.lite.support"],
    "org.tensorflow:tensorflow-lite-gpu": ["org.tensorflow.lite.gpu", "GpuDelegate"],
    "androidx.camera:camera-camera2": ["androidx.camera.camera2"],
    "androidx.camera:camera-lifecycle": ["androidx.camera.lifecycle"],
    "androidx.camera:camera-view": ["androidx.camera.view"],
    "com.google.code.gson:gson": ["com.google.gson", "Gson"],
    "org.jetbrains.kotlinx:kotlinx-coroutines-android": ["kotlinx.coroutines"],
}

for dep_line in deps:
    dep_usage[dep_line] = {"used": False, "matches": []}
    for kt_rel, kt_code in kt_files.items():
        # check keywords
        for dep_key, pkgs in dep_pkg_map.items():
            if dep_key in dep_line:
                for pkg in pkgs:
                    if pkg in kt_code:
                        dep_usage[dep_line]["used"] = True
                        dep_usage[dep_line]["matches"].append((kt_rel, pkg))

# 4. Check Assets referenced in Kotlin code vs disk
assets_dir = os.path.join(APP_DIR, "src", "main", "assets")
disk_assets = []
if os.path.exists(assets_dir):
    for r, d, files in os.walk(assets_dir):
        for f in files:
            p = os.path.relpath(os.path.join(r, f), assets_dir).replace("\\", "/")
            disk_assets.append(p)

print("Disk assets:", disk_assets)

# Check which assets are referenced in code
asset_references = {}
for asset in disk_assets:
    asset_references[asset] = []
    base = os.path.basename(asset)
    for kt_rel, kt_code in kt_files.items():
        if asset in kt_code or base in kt_code:
            asset_references[asset].append(kt_rel)

# Also check model_manifest.json
manifest_path = os.path.join(assets_dir, "model_manifest.json")
if os.path.exists(manifest_path):
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest_content = f.read()
        for asset in disk_assets:
            if os.path.basename(asset) in manifest_content:
                asset_references[asset].append("assets/model_manifest.json")

# 5. Check TODO / FIXME / Placeholders / Commented-out code
todos = []
commented_blocks = []
for kt_rel, kt_code in kt_files.items():
    lines = kt_code.splitlines()
    for idx, line in enumerate(lines):
        line_num = idx + 1
        if "TODO" in line or "FIXME" in line:
            todos.append({"file": kt_rel, "line": line_num, "text": line.strip()})
        if "placeholder" in line.lower() or "mock" in line.lower() or "dummy" in line.lower() or "fake" in line.lower() or "not implemented" in line.lower() or "throw notimplementederror" in line.lower():
            todos.append({"file": kt_rel, "line": line_num, "text": line.strip(), "kind": "PLACEHOLDER"})

# 6. Check unused resources in res/
res_dir = os.path.join(APP_DIR, "src", "main", "res")
res_files = []
for r, d, files in os.walk(res_dir):
    for f in files:
        rel = os.path.relpath(os.path.join(r, f), ROOT).replace("\\", "/")
        res_files.append((rel, f, os.path.splitext(f)[0]))

# Search for R.drawable.<name>, R.string.<name>, R.layout.<name>, R.color.<name>, @drawable/<name>, etc.
all_kt_and_xml = dict(kt_files)
for r, d, files in os.walk(res_dir):
    for f in files:
        if f.endswith(".xml"):
            fp = os.path.join(r, f)
            rel = os.path.relpath(fp, ROOT).replace("\\", "/")
            with open(fp, "r", encoding="utf-8") as xf:
                all_kt_and_xml[rel] = xf.read()

# Manifest
manifest_f = os.path.join(APP_DIR, "src", "main", "AndroidManifest.xml")
if os.path.exists(manifest_f):
    with open(manifest_f, "r", encoding="utf-8") as mf:
        all_kt_and_xml["android_app/app/src/main/AndroidManifest.xml"] = mf.read()

res_usage = {}
for rel, f, stem in res_files:
    count = 0
    ref_list = []
    for doc, content in all_kt_and_xml.items():
        if doc == rel:
            continue
        if stem in content:
            count += 1
            ref_list.append(doc)
    res_usage[rel] = {"stem": stem, "refs": count, "ref_files": ref_list}

# Output report
results = {
    "dependencies": dep_usage,
    "assets": asset_references,
    "todos_placeholders": todos,
    "resources": res_usage
}

with open(os.path.join(ROOT, "audit_scripts", "android_audit.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

with open(os.path.join(ROOT, "audit_scripts", "android_audit.log"), "w", encoding="utf-8") as f:
    f.write("=== DEPENDENCY AUDIT ===\n")
    for dep, dinfo in dep_usage.items():
        f.write(f"[{'USED' if dinfo['used'] else 'UNUSED'}] {dep}\n")
        if dinfo['used']:
            for m in dinfo['matches'][:3]:
                f.write(f"   Matched: {m[0]} -> {m[1]}\n")
    
    f.write("\n=== ASSETS AUDIT ===\n")
    for asset, refs in asset_references.items():
        f.write(f"Asset: {asset} - Refs ({len(refs)}): {', '.join(refs)}\n")
        
    f.write("\n=== PLACEHOLDERS / TODOS ===\n")
    for t in todos:
        f.write(f"[{t.get('kind', 'TODO')}] {t['file']}:{t['line']} -> {t['text']}\n")
        
    f.write("\n=== RESOURCES AUDIT ===\n")
    for res_rel, rinfo in res_usage.items():
        f.write(f"[{'USED' if rinfo['refs'] > 0 else 'UNUSED'}] {res_rel} ({rinfo['refs']} refs)\n")
        if rinfo['refs'] > 0:
            f.write(f"   Refs: {', '.join(rinfo['ref_files'][:3])}\n")

print("Android audit complete. Written to audit_scripts/android_audit.json and .log")

