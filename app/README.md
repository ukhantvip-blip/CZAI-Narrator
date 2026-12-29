# CZAI Flutter App

Minimal Flutter UI skeleton for CZAI Narrator. The app currently contains four navigable screens and placeholder UI only; backend/API integration is not implemented.

## Requirements

- Flutter SDK installed locally
- Android device/emulator or another Flutter-supported target

## Run locally

From the repository root:

```bash
cd app
flutter pub get
flutter run
```

No package installation or network/API calls are performed as part of repository setup. Run `flutter pub get` yourself when you are ready to resolve dependencies locally.

## Screens

- **Home** — select a local video file and continue.
- **Voice Map** — assign one of the four placeholder Nara voices to sample speakers.
- **Preview** — video preview placeholder and an Export placeholder action.
- **Settings** — editable backend URL and placeholder key fields.

The selected video and settings are currently held in screen-local state only. They are not uploaded, persisted, or sent to a backend.
