import subprocess
import os
import re
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
GRADLEW = ROOT / "gradlew.bat"

# Run gradle dependencies
def get_deps(config):
    proc = subprocess.run([str(GRADLEW), ":android_app:app:dependencies", "--configuration", config],
                          cwd=str(ROOT), capture_output=True, text=True, errors="replace")
    return proc.stdout

print("Running dependencies for releaseRuntimeClasspath...")
release_deps = get_deps("releaseRuntimeClasspath")

print("Running dependencies for debugRuntimeClasspath...")
debug_deps = get_deps("debugRuntimeClasspath")

# Check transitive pull for constraintlayout, gson, litert-support
candidates = ["constraintlayout", "gson", "litert-support"]

report_lines = ["=== DEPENDENCY ANALYSIS REPORT (STAGE 5 HELD) ===\n"]

for cand in candidates:
    report_lines.append(f"\n--- Analysis for: {cand} ---")
    
    # check in releaseRuntimeClasspath
    rel_matches = [line for line in release_deps.splitlines() if cand in line.lower()]
    report_lines.append(f"Occurrences in releaseRuntimeClasspath ({len(rel_matches)}):")
    for m in rel_matches:
        report_lines.append(f"  {m}")
        
    # check in debugRuntimeClasspath
    deb_matches = [line for line in debug_deps.splitlines() if cand in line.lower()]
    report_lines.append(f"Occurrences in debugRuntimeClasspath ({len(deb_matches)}):")
    for m in deb_matches:
        report_lines.append(f"  {m}")

# Grep res/**/*.xml and AndroidManifest.xml
report_lines.append("\n=== GREP IN RES/**/*.XML AND ANDROIDMANIFEST.XML ===")
res_dir = ROOT / "android_app" / "app" / "src" / "main" / "res"
manifest = ROOT / "android_app" / "app" / "src" / "main" / "AndroidManifest.xml"

target_classes = {
    "constraintlayout": ["ConstraintLayout", "androidx.constraintlayout"],
    "gson": ["com.google.gson", "Gson"],
    "litert-support": ["org.tensorflow.lite.support", "TensorImage", "ImageProcessor"],
}

xml_files = list(res_dir.rglob("*.xml")) + [manifest]

for name, patterns in target_classes.items():
    report_lines.append(f"\nClass check for {name}:")
    matches = []
    for xf in xml_files:
        content = xf.read_text(encoding="utf-8", errors="ignore")
        for p in patterns:
            if p in content:
                matches.append((str(xf.relative_to(ROOT)), p))
    if matches:
        for m in matches:
            report_lines.append(f"  FOUND in {m[0]} -> {m[1]}")
    else:
        report_lines.append("  ZERO occurrences in XML resources and manifest.")

deps_report_txt = "\n".join(report_lines)
(ROOT / "audit_scripts" / "deps_report.txt").write_text(deps_report_txt, encoding="utf-8")
print("deps_report.txt generated.")

