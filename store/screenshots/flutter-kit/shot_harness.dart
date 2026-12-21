// A file-drop screenshot harness for a Flutter app. EXAMPLE: adapt it to your app.
//
// Inert unless the app is built with
//   --dart-define=SHOTS=true
// Every hook is behind the compile-time [kShots], so normal builds leave it out.
//
// The iOS Simulator can't be tapped from a script, so the app poses itself from
// a file instead. store/screenshots/sim/pose.sh writes JSON to
// <app documents>/shot.json; this reads it every 160 ms and acts when it changes:
//   {"go": "/settings"}            push a route (go_router shown; use your own router)
//   {"lang": "es"}                 switch language (wire it to your locale setting)
//   {"seed": "demo"}               load demo data you made for screenshots
//   {"scroll": 640}                scroll the main list to 640 logical px
// pose.sh adds an "n" counter so the same pose twice still changes the file.
//
// Start it once from main():
//   if (kShots) startShotHarness(router: router, onLang: ..., onSeed: ..., scroll: ...);
import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/widgets.dart';
import 'package:go_router/go_router.dart';
import 'package:path_provider/path_provider.dart';

/// Compile-time flag; false in every normal build.
const bool kShots = bool.fromEnvironment('SHOTS');

Timer? _poller;
String? _lastRaw;

/// Start polling the shot file (once; later calls do nothing).
void startShotHarness({
  GoRouter? router,
  void Function(String lang)? onLang,
  Future<void> Function(String seed)? onSeed,
  ScrollController? scroll,
}) {
  if (!kShots || _poller != null) return;
  _poller = Timer(Duration.zero, () {});
  unawaited(() async {
    final Directory dir;
    try {
      dir = await getApplicationDocumentsDirectory();
    } catch (_) {
      return;
    }
    final file = File('${dir.path}/shot.json');
    _poller = Timer.periodic(const Duration(milliseconds: 160), (_) async {
      try {
        if (!file.existsSync()) return;
        final raw = file.readAsStringSync().trim();
        if (raw.isEmpty || raw == _lastRaw) return;
        _lastRaw = raw;
        final m = jsonDecode(raw) as Map<String, dynamic>;
        if (m['lang'] is String) onLang?.call(m['lang'] as String);
        if (m['seed'] is String) await onSeed?.call(m['seed'] as String);
        if (m['go'] is String) router?.go(m['go'] as String);
        final s = m['scroll'];
        if (s is num && scroll != null && scroll.hasClients) {
          // Give a new route a moment to lay out before scrolling it.
          await Future<void>.delayed(const Duration(milliseconds: 300));
          scroll.jumpTo(s.toDouble());
        }
      } catch (_) {
        // A malformed file just keeps the current pose.
      }
    });
  }());
}
