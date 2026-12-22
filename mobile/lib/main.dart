import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/router/app_router.dart';
import 'core/theme/app_theme.dart';
import 'services/providers.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ProviderScope(child: SmartNoticeTrackerApp()));
}

class SmartNoticeTrackerApp extends ConsumerWidget {
  const SmartNoticeTrackerApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final prefs = ref.watch(prefsProvider);
    final themeMode = switch (prefs.themeMode) {
      'light' => ThemeMode.light,
      'dark' => ThemeMode.dark,
      _ => ThemeMode.system,
    };

    return MaterialApp.router(
      title: 'Smart Notice Tracker',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(guidedMode: prefs.guidedMode),
      darkTheme: AppTheme.dark(guidedMode: prefs.guidedMode),
      themeMode: themeMode,
      locale: Locale(prefs.language == 'bho' ? 'hi' : prefs.language),
      supportedLocales: const [Locale('hi'), Locale('en')],
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      routerConfig: appRouter,
    );
  }
}
