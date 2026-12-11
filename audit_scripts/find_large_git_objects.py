import subprocess

cmd = 'git rev-list --objects --all'
proc1 = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE)
cmd2 = 'git cat-file --batch-check="%(objecttype) %(objectname) %(objectsize) %(rest)"'
proc2 = subprocess.Popen(cmd2, shell=True, stdin=proc1.stdout, stdout=subprocess.PIPE, text=True, errors='ignore')
proc1.stdout.close()

out, _ = proc2.communicate()

lines = []
for l in out.splitlines():
    parts = l.strip().split(None, 3)
    if parts and parts[0] == "blob" and len(parts) >= 3:
        size = int(parts[2])
        sha = parts[1]
        name = parts[3] if len(parts) > 3 else ""
        lines.append((size, sha, name))

lines.sort(key=lambda x: -x[0])

print("Top 10 largest historical git objects:")
for s, sha, name in lines[:10]:
    print(f"{s / 1024 / 1024:8.2f} MB | {sha} | {name}")

