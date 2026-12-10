import os
import re
import compileall

ROOT = r"E:\desktop1\ml\AuraMachina"

# 1. Check syntax compilation across repo python files
print("=== PYTHON SYNTAX CHECK ===")
py_files = []
for r, d, fs in os.walk(ROOT):
    # skip .venv, venv, .git
    if any(ig in r.replace("\\", "/") for ig in [".venv", "venv", ".git", ".cxx"]):
        continue
    for f in fs:
        if f.endswith(".py"):
            py_files.append(os.path.join(r, f))

syntax_errors = []
for pf in py_files:
    try:
        with open(pf, "r", encoding="utf-8", errors="ignore") as f:
            code = f.read()
        compile(code, pf, "exec")
    except Exception as e:
        syntax_errors.append((pf, str(e)))

print(f"Total Python files checked: {len(py_files)}")
print(f"Syntax errors found: {len(syntax_errors)}")
for err in syntax_errors:
    print(f"  {err[0]}: {err[1]}")

# 2. Check for Class list definitions (6/7 classes)
print("\n=== CLASS DEFINITIONS CHECK ===")
class_defs = []
for pf in py_files:
    rel = os.path.relpath(pf, ROOT).replace("\\", "/")
    if rel.startswith("audit_scripts/"):
        continue
    with open(pf, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()
        for idx, line in enumerate(lines):
            if any(term in line for term in ["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain"]):
                # check if it looks like a list or dict definition
                if "[" in line or "{" in line or "=" in line:
                    class_defs.append((rel, idx + 1, line.strip()))

print(f"Found {len(class_defs)} class definition / reference lines:")
for cd in class_defs[:25]:
    print(f"  {cd[0]}:{cd[1]} -> {cd[2]}")

# 3. Check for hardcoded paths (e.g., E:\, C:\aura_train, /Users, etc.)
print("\n=== HARDCODED PATHS CHECK ===")
hardcoded_paths = []
path_patterns = [
    re.compile(r'[A-Za-z]:\\[^\s"\'>]+'),
    re.compile(r'/home/[^\s"\'>]+'),
    re.compile(r'/Users/[^\s"\'>]+'),
]

for pf in py_files:
    rel = os.path.relpath(pf, ROOT).replace("\\", "/")
    if rel.startswith("audit_scripts/"):
        continue
    with open(pf, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()
        for idx, line in enumerate(lines):
            for pat in path_patterns:
                m = pat.search(line)
                if m:
                    # ignore comment or docstring if it's just instruction
                    hardcoded_paths.append((rel, idx + 1, m.group(0), line.strip()))

print(f"Found {len(hardcoded_paths)} hardcoded path lines:")
for hp in hardcoded_paths[:30]:
    print(f"  {hp[0]}:{hp[1]} -> {hp[2]}")

# 4. Check for duplicated helper functions
print("\n=== DUPLICATED FUNCTIONS CHECK ===")
fn_defs = {}
fn_regex = re.compile(r'^\s*def\s+([A-Za-z0-9_]+)\s*\(')
for pf in py_files:
    rel = os.path.relpath(pf, ROOT).replace("\\", "/")
    if rel.startswith("audit_scripts/"):
        continue
    with open(pf, "r", encoding="utf-8", errors="ignore") as f:
        for idx, line in enumerate(f):
            m = fn_regex.match(line)
            if m:
                fn_name = m.group(1)
                if not fn_name.startswith("test_") and not fn_name.startswith("__"):
                    fn_defs.setdefault(fn_name, []).append((rel, idx + 1))

dup_fns = {k: v for k, v in fn_defs.items() if len(v) > 1}
print(f"Found {len(dup_fns)} functions defined in multiple files:")
for fn, locs in sorted(dup_fns.items(), key=lambda x: -len(x[1]))[:20]:
    print(f"  Function '{fn}' defined in {len(locs)} places:")
    for loc in locs[:5]:
        print(f"    - {loc[0]}:{loc[1]}")

