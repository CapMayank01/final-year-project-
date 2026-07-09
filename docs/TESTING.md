# Testing Procedure

## Environment

1. Install Android Studio with JDK 17.
2. Open `AuraMachina`.
3. Sync Gradle.
4. Add model assets under `android_app/app/src/main/assets/`.

## Local Checks

```powershell
python model_prep\scripts\validate_android_assets.py --allow-missing
.\gradlew.bat :android_app:app:testDebugUnitTest
.\gradlew.bat :android_app:app:assembleDebug
```

## Device Checks

1. Install on an Android device with at least 4 GB RAM.
2. Grant camera and microphone permissions.
3. Confirm startup is under 5 seconds.
4. Verify overlay rendering on industrial component images.
5. Submit a diagnostic question and measure TTFT.

## Debugging Checklist

- If startup fails, confirm all assets exist at the expected paths.
- If camera is black, check camera permission and CameraX binding logs.
- If inference is slow, disable GPU delegate and compare NNAPI/CPU timings.
- If retrieval is empty, validate `knowledge_base.bin` dimensions.
- If LLM generation fails, confirm the `.task` file is copied into app internal storage.
- If memory exceeds target, reduce camera analysis resolution and max generated tokens.
