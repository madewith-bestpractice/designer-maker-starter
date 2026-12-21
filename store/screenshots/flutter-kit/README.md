# flutter-kit: pose your app from a file

The iOS Simulator can't be tapped from a script. To capture the same screens in every language without tapping, the app can read a small JSON file from its own Documents folder and act on it. [`../sim/pose.sh`](../sim/pose.sh) writes that file, waits, and captures the screen.

[`shot_harness.dart`](shot_harness.dart) is an example to adapt, not a drop-in package. Your app decides what a pose means.

## How it works

- **Off unless you build with a flag.** `flutter run --dart-define=SHOTS=true`. The `kShots` constant keeps the code out of normal builds.
- **Clean for the store.** In a shots build, skip onboarding and anything a real person using the app wouldn't see (debug banners, test labels, review prompts).
- **One file, a few keys.** Every 160 ms the app reads `<Documents>/shot.json` and acts when it changes:
  - `go`: open a route
  - `lang`: switch language
  - `seed`: load demo data you made for screenshots
  - `scroll`: scroll a list
- `pose.sh` adds an `"n"` counter, so the same pose twice still changes the file.

## Hook it up

In `main()`, after your router exists:

```dart
if (kShots) {
  startShotHarness(
    router: router,
    onLang: (code) => appLocale.value = Locale(code),
    onSeed: (name) => demoData.load(name),
  );
}
```

Then, from the kit's folder:

```
store/screenshots/sim/status_bar.sh booted
store/screenshots/sim/pose.sh booted com.example.app captures/iphone/en/01.png shot.json \
  '{"lang": "en", "seed": "demo"}' '{"go": "/"}'
```

## Gotchas

- **Wait after a route change** before scrolling or filling, or the action lands on the old screen. Use `WAIT=4` with `pose.sh` if needed.
- **Fix the times** in demo data, so nothing shows the capture time next to the 9:41 status bar.
- **Demo data still shows the real app.** Show what the app really does.
