"""Runs all 4 Python self-tests and records exact results and output."""
import subprocess, sys

PYTHON = r"C:\aura_train\venv\Scripts\python.exe"
TESTS = [
    ("make_split.py", [PYTHON, r"dataset\make_split.py", "--self-test"]),
    ("stage_and_manifest.py", [PYTHON, r"dataset\stage_and_manifest.py", "--test-p2-mock"]),
    ("merge_team_review.py", [PYTHON, r"dataset\team_review\merge_team_review.py", "--self-test"]),
    ("aura_pipeline.py", [PYTHON, r"dataset\pipeline\aura_pipeline.py", "--self-test"]),
]

results = {}
for name, cmd in TESTS:
    print(f"=== RUNNING: {name} ===")
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=r"E:\desktop1\ml\AuraMachina")
    status = "PASS" if res.returncode == 0 else f"FAIL (exit {res.returncode})"
    results[name] = {
        "status": status,
        "exit_code": res.returncode,
        "stdout": res.stdout,
        "stderr": res.stderr
    }
    print(f"Status: {status}")
    if res.stdout:
        print("STDOUT:")
        print(res.stdout[-500:] if len(res.stdout) > 500 else res.stdout)
    if res.stderr:
        print("STDERR:")
        print(res.stderr[-500:] if len(res.stderr) > 500 else res.stderr)
    print()

print("SUMMARY OF PYTHON BASELINE SELF-TESTS:")
for name, r in results.items():
    print(f"  {name}: {r['status']}")

