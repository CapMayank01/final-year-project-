import shutil
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
src = ROOT / "_archive" / "2026-11-17" / "scripts" / "run_pipeline_eval.py"
dest = ROOT / "reproduction" / "run_pipeline_eval.py"

shutil.move(str(src), str(dest))
print(f"Moved {src.name} to reproduction/")

# Update CLEANUP_APPLIED.md
text = f"""
### Relocation of run_pipeline_eval.py to reproduction/
- `run_pipeline_eval.py` cited in RUNLOG.md (2026-11-09T10:25:35 Phase 4 smoke test & cross-checks).
- Moved from `_archive/2026-11-17/scripts/run_pipeline_eval.py` to `reproduction/run_pipeline_eval.py`.
- **Reverse Command**:
```powershell
Move-Item -Path "reproduction/run_pipeline_eval.py" -Destination "scripts/run_pipeline_eval.py"
```
"""
with open(ROOT / "CLEANUP_APPLIED.md", "a", encoding="utf-8") as f:
    f.write(text)
print("Updated CLEANUP_APPLIED.md")

