import subprocess
import shutil
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")

# 1. AuraResult.kt (tracked -> git mv)
src_aura = "android_app/app/src/main/java/com/auramachina/domain/model/AuraResult.kt"
dest_aura_dir = ROOT / "_archive" / "2026-11-17" / "android_app" / "app" / "src" / "main" / "java" / "com" / "auramachina" / "domain" / "model"
dest_aura_dir.mkdir(parents=True, exist_ok=True)
dest_aura = f"_archive/2026-11-17/{src_aura}"

subprocess.run(["git", "mv", src_aura, dest_aura], cwd=str(ROOT), check=True)
print("AuraResult.kt git mv done.")

# 2. k10b_labels.txt (untracked -> Move-Item / shutil.move)
src_k10b = ROOT / "android_app" / "app" / "src" / "main" / "assets" / "labels" / "k10b_labels.txt"
dest_k10b_dir = ROOT / "_archive" / "2026-11-17" / "android_app" / "app" / "src" / "main" / "assets" / "labels"
dest_k10b_dir.mkdir(parents=True, exist_ok=True)
dest_k10b = dest_k10b_dir / "k10b_labels.txt"

shutil.move(str(src_k10b), str(dest_k10b))
print("k10b_labels.txt Move-Item done.")

# 3. Append to CLEANUP_APPLIED.md
text = "\n### S4. Dead Code Removal\n"
text += f"- `android_app/app/src/main/java/com/auramachina/domain/model/AuraResult.kt` -> `{dest_aura}` (via git mv)\n"
text += f"- `android_app/app/src/main/assets/labels/k10b_labels.txt` -> `_archive/2026-11-17/android_app/app/src/main/assets/labels/k10b_labels.txt` (via Move-Item)\n"
text += "- `AndroidSpeechToTextModule.kt`: confirmed 0 references, git status left intact.\n"
text += "- `AndroidManifest.xml` / `strings.xml`: change skipped as requested.\n"
text += "\n- **Reverse Commands**:\n```powershell\n"
text += f'git mv "{dest_aura}" "{src_aura}"\n'
text += f'Move-Item -Path "_archive/2026-11-17/android_app/app/src/main/assets/labels/k10b_labels.txt" -Destination "android_app/app/src/main/assets/labels/k10b_labels.txt"\n'
text += "```\n"

with open(ROOT / "CLEANUP_APPLIED.md", "a", encoding="utf-8") as f:
    f.write(text)

print("S4 recorded in CLEANUP_APPLIED.md.")

