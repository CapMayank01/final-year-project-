import json

with open("audit_scripts/project_inventory.json", "r", encoding="utf-8") as f:
    data = json.load(f)

tooling = [x for x in data["project_files"] if x["kind"] == "tooling script"]
print(f"Total tooling scripts in project inventory: {len(tooling)}")
for t in sorted(tooling, key=lambda x: x["path"]):
    print(f"  {t['path']} ({t['size_bytes']} bytes)")

