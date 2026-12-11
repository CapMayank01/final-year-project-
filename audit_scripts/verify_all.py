"""
verify_all.py
Runs all baseline verification tasks for Aura Machina:
1. dataset/make_split.py --self-test
2. dataset/stage_and_manifest.py --test-p2-mock
3. dataset/team_review/merge_team_review.py --self-test
4. dataset/pipeline/aura_pipeline.py --self-test
5. gradlew.bat assembleDebug and test compile tasks in android_app
"""
import sys
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON_EXE = Path(r"C:\aura_train\venv\Scripts\python.exe")
GRADLEW = ROOT / "gradlew.bat"

def run_cmd(cmd, cwd=ROOT):
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace"
    )
    return proc.returncode, proc.stdout

def main():
    print(f"VERIFY_ALL starting in {ROOT}...")
    results = {}
    
    # 1. make_split.py --self-test
    cmd_split = [str(PYTHON_EXE), str(ROOT / "dataset" / "make_split.py"), "--self-test"]
    code, out = run_cmd(cmd_split)
    results["make_split"] = (code == 0, code, out.strip().splitlines()[-1] if out.strip() else "")
    print(f"make_split: {'PASS' if code == 0 else 'FAIL'} (exit {code})")

    # 2. stage_and_manifest.py --test-p2-mock
    cmd_stage = [str(PYTHON_EXE), str(ROOT / "dataset" / "stage_and_manifest.py"), "--test-p2-mock"]
    code, out = run_cmd(cmd_stage)
    results["stage_and_manifest"] = (code == 0, code, out.strip().splitlines()[-1] if out.strip() else "")
    print(f"stage_and_manifest: {'PASS' if code == 0 else 'FAIL'} (exit {code})")

    # 3. merge_team_review.py --self-test
    cmd_merge = [str(PYTHON_EXE), str(ROOT / "dataset" / "team_review" / "merge_team_review.py"), "--self-test"]
    code, out = run_cmd(cmd_merge)
    results["merge_team_review"] = (code == 0, code, out.strip().splitlines()[-1] if out.strip() else "")
    print(f"merge_team_review: {'PASS' if code == 0 else 'FAIL'} (exit {code})")

    # 4. aura_pipeline.py --self-test
    cmd_pipe = [str(PYTHON_EXE), str(ROOT / "dataset" / "pipeline" / "aura_pipeline.py"), "--self-test"]
    code, out = run_cmd(cmd_pipe)
    results["aura_pipeline"] = (code == 0, code, out.strip().splitlines()[-1] if out.strip() else "")
    print(f"aura_pipeline: {'PASS' if code == 0 else 'FAIL'} (exit {code})")

    # 5. Gradle tasks
    # assembleDebug
    cmd_assemble = [str(GRADLEW), ":android_app:app:assembleDebug"]
    code, out = run_cmd(cmd_assemble)
    results["gradle_assembleDebug"] = (code == 0, code, [l for l in out.splitlines() if "BUILD" in l][-1] if any("BUILD" in l for l in out.splitlines()) else f"exit {code}")
    print(f"gradle_assembleDebug: {'PASS' if code == 0 else 'FAIL'} (exit {code})")

    # compileDebugUnitTestKotlin
    cmd_unittest = [str(GRADLEW), ":android_app:app:compileDebugUnitTestKotlin"]
    code, out = run_cmd(cmd_unittest)
    results["gradle_unitTestKotlin"] = (code == 0, code, [l for l in out.splitlines() if "BUILD" in l][-1] if any("BUILD" in l for l in out.splitlines()) else f"exit {code}")
    print(f"gradle_unitTestKotlin: {'PASS' if code == 0 else 'FAIL'} (exit {code})")

    # compileDebugAndroidTestKotlin
    cmd_androidtest = [str(GRADLEW), ":android_app:app:compileDebugAndroidTestKotlin"]
    code, out = run_cmd(cmd_androidtest)
    results["gradle_androidTestKotlin"] = (code == 0, code, [l for l in out.splitlines() if "BUILD" in l][-1] if any("BUILD" in l for l in out.splitlines()) else f"exit {code}")
    print(f"gradle_androidTestKotlin: {'PASS' if code == 0 else 'FAIL'} (exit {code})")

    all_passed = all(r[0] for r in results.values())
    summary_line = "ALL_PASS" if all_passed else "SOME_FAIL"
    print(f"\nSUMMARY: {summary_line}")
    for k, v in results.items():
        print(f"  {k}: {'PASS' if v[0] else 'FAIL'} (exit {v[1]}) -> {v[2]}")
    
    return 0 if all_passed else 1

if __name__ == "__main__":
    sys.exit(main())

