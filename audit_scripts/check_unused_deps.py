import os

ROOT = r"E:\desktop1\ml\AuraMachina\android_app\app\src"

files = []
for r, d, fs in os.walk(ROOT):
    for f in fs:
        if f.endswith((".kt", ".xml")):
            files.append(os.path.join(r, f))

candidates = {
    "appcompat": ["androidx.appcompat", "AppCompatActivity", "Theme.AppCompat"],
    "constraintlayout": ["androidx.constraintlayout", "ConstraintLayout"],
    "material": ["com.google.android.material", "Theme.MaterialComponents", "Theme.Material3"],
    "gson": ["com.google.gson", "Gson"],
    "litert-support": ["org.tensorflow.lite.support"],
    "camera-camera2": ["androidx.camera.camera2"],
}

for name, patterns in candidates.items():
    matches = []
    for fp in files:
        with open(fp, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            for p in patterns:
                if p in content:
                    matches.append((os.path.relpath(fp, ROOT), p))
    print(f"=== {name} ===")
    if matches:
        for m in matches:
            print(f"  FOUND in {m[0]} (matched '{m[1]}')")
    else:
        print(f"  ZERO MATCHES across src/")

