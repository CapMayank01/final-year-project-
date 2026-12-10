import os
import re

SRC_DIR = r"E:\desktop1\ml\AuraMachina\android_app\app\src\main\java\com\auramachina"

kt_files = {}
for r, d, fs in os.walk(SRC_DIR):
    for f in fs:
        if f.endswith(".kt"):
            fp = os.path.join(r, f)
            rel = os.path.relpath(fp, SRC_DIR).replace("\\", "/")
            with open(fp, "r", encoding="utf-8") as kf:
                kt_files[rel] = kf.read()

# Also test files
TEST_DIR = r"E:\desktop1\ml\AuraMachina\android_app\app\src\test\java\com\auramachina"
test_files = {}
for r, d, fs in os.walk(TEST_DIR):
    for f in fs:
        if f.endswith(".kt"):
            fp = os.path.join(r, f)
            rel = os.path.relpath(fp, TEST_DIR).replace("\\", "/")
            with open(fp, "r", encoding="utf-8") as kf:
                test_files[rel] = kf.read()

# Also XML files
RES_DIR = r"E:\desktop1\ml\AuraMachina\android_app\app\src\main\res"
xml_files = {}
for r, d, fs in os.walk(RES_DIR):
    for f in fs:
        if f.endswith(".xml"):
            fp = os.path.join(r, f)
            rel = os.path.relpath(fp, RES_DIR).replace("\\", "/")
            with open(fp, "r", encoding="utf-8") as xf:
                xml_files[rel] = xf.read()

manifest_p = r"E:\desktop1\ml\AuraMachina\android_app\app\src\main\AndroidManifest.xml"
with open(manifest_p, "r", encoding="utf-8") as mf:
    manifest_txt = mf.read()

all_external_text = "\n".join(list(test_files.values()) + list(xml_files.values()) + [manifest_txt])

print(f"Total Kotlin app files: {len(kt_files)}")

# Find all declared classes and interfaces
decl_regex = re.compile(r'(?:class|interface|object|enum class|data class)\s+([A-Za-z0-9_]+)')

classes = {}
for rel, code in kt_files.items():
    for m in decl_regex.finditer(code):
        cname = m.group(1)
        classes[cname] = rel

print(f"Total declared classes/types: {len(classes)}")

for cname, def_file in sorted(classes.items()):
    # Check usages in other files
    usages = []
    # in other kt files
    for other_rel, other_code in kt_files.items():
        if other_rel == def_file:
            continue
        if re.search(r'\b' + re.escape(cname) + r'\b', other_code):
            usages.append(f"app/{other_rel}")
    # in test files
    for t_rel, t_code in test_files.items():
        if re.search(r'\b' + re.escape(cname) + r'\b', t_code):
            usages.append(f"test/{t_rel}")
    # in manifest/xml
    if re.search(r'\b' + re.escape(cname) + r'\b', all_external_text):
        usages.append("xml/manifest")

    if not usages:
        print(f"[POTENTIALLY UNUSED CLASS] {cname} defined in {def_file}")
    else:
        # print(f"[USED] {cname} in {len(usages)} files")
        pass

