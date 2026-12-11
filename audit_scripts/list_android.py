import json

with open("audit_scripts/project_inventory.json", "r", encoding="utf-8") as f:
    data = json.load(f)

android_files = [x for x in data["project_files"] if x["path"].startswith("android_app")]
print(f"Total android files: {len(android_files)}")
for a in sorted(android_files, key=lambda x: x["path"]):
    print(f"  {a['path']} ({a['size_bytes']} bytes)")

