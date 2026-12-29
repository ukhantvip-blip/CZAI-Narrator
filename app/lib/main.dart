import 'package:flutter/material.dart';

import 'screens/home_screen.dart';
import 'screens/preview_screen.dart';
import 'screens/settings_screen.dart';
import 'screens/voice_map_screen.dart';

void main() {
  runApp(const CzaiApp());
}

class CzaiApp extends StatelessWidget {
  const CzaiApp({super.key});

  static const String homeRoute = '/';
  static const String voiceMapRoute = '/voice-map';
  static const String previewRoute = '/preview';
  static const String settingsRoute = '/settings';

  @override
  Widget build(BuildContext context) {
    final colorScheme = ColorScheme.fromSeed(
      seedColor: const Color(0xFF6750A4),
      brightness: Brightness.light,
    );

    return MaterialApp(
      title: 'CZAI Narrator',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: colorScheme,
        scaffoldBackgroundColor: colorScheme.surface,
        appBarTheme: AppBarTheme(
          backgroundColor: colorScheme.surface,
          foregroundColor: colorScheme.onSurface,
          centerTitle: false,
        ),
        inputDecorationTheme: const InputDecorationTheme(
          border: OutlineInputBorder(),
        ),
      ),
      initialRoute: homeRoute,
      routes: {
        homeRoute: (_) => const HomeScreen(),
        voiceMapRoute: (_) => const VoiceMapScreen(),
        previewRoute: (_) => const PreviewScreen(),
        settingsRoute: (_) => const SettingsScreen(),
      },
    );
  }
}
