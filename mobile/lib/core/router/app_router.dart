import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../features/calendar/calendar_screen.dart';
import '../../features/home/home_screen.dart';
import '../../features/notices/notice_screens.dart';
import '../../features/onboarding/onboarding_screens.dart';
import '../../features/settings/settings_screens.dart';
import '../../features/trackers/tracker_screens.dart';
import '../../services/providers.dart';
import '../../shared/widgets.dart';

/// Main 4-tab bottom navigation shell (Home, My Trackers, Notices, Settings).
class MainShell extends ConsumerWidget {
  const MainShell({super.key, required this.child});

  final Widget child;

  int _indexFor(String location) {
    if (location.startsWith('/trackers')) return 1;
    if (location.startsWith('/notices')) return 2;
    if (location.startsWith('/settings')) return 3;
    return 0;
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final loc = GoRouterState.of(context).uri.path;
    final idx = _indexFor(loc);

    return Scaffold(
      body: child,
      bottomNavigationBar: NavigationBar(
        selectedIndex: idx,
        onDestinationSelected: (i) {
          switch (i) {
            case 0:
              context.go('/home');
            case 1:
              context.go('/trackers');
            case 2:
              context.go('/notices');
            case 3:
              context.go('/settings');
          }
        },
        destinations: [
          NavigationDestination(
            icon: const Icon(Icons.home_outlined),
            selectedIcon: const Icon(Icons.home_rounded),
            label: s.get('home'),
          ),
          NavigationDestination(
            icon: const Icon(Icons.track_changes_outlined),
            selectedIcon: const Icon(Icons.track_changes_rounded),
            label: s.get('trackers'),
          ),
          NavigationDestination(
            icon: const Icon(Icons.notifications_outlined),
            selectedIcon: const Icon(Icons.notifications_rounded),
            label: s.get('notices'),
          ),
          NavigationDestination(
            icon: const Icon(Icons.settings_outlined),
            selectedIcon: const Icon(Icons.settings_rounded),
            label: s.get('settings'),
          ),
        ],
      ),
    );
  }
}

final appRouter = GoRouter(
  initialLocation: '/splash',
  routes: [
    GoRoute(path: '/splash', builder: (_, __) => const SplashScreen()),
    GoRoute(
      path: '/language',
      builder: (_, state) =>
          LanguageSelectionScreen(fromSettings: state.uri.queryParameters['from'] == 'settings'),
    ),
    GoRoute(path: '/onboarding', builder: (_, __) => const OnboardingFlowScreen()),
    ShellRoute(
      builder: (_, __, child) => MainShell(child: child),
      routes: [
        GoRoute(path: '/home', builder: (_, __) => const HomeScreen()),
        GoRoute(path: '/trackers', builder: (_, __) => const MyTrackersScreen()),
        GoRoute(path: '/notices', builder: (_, __) => const NoticeInboxScreen()),
        GoRoute(path: '/settings', builder: (_, __) => const SettingsScreen()),
      ],
    ),
    GoRoute(path: '/trackers/add', builder: (_, __) => const AddTrackerScreen()),
    GoRoute(path: '/trackers/add/voice', builder: (_, __) => const VoiceTrackerScreen()),
    GoRoute(path: '/trackers/add/link', builder: (_, __) => const LinkTrackerScreen()),
    GoRoute(
      path: '/trackers/add/catalog',
      builder: (_, state) =>
          CatalogSourcesScreen(initialCategory: state.uri.queryParameters['category']),
    ),
    GoRoute(
      path: '/trackers/add/preview',
      builder: (_, state) =>
          SourcePreviewScreen(previewData: (state.extra as Map<String, dynamic>?) ?? const {}),
    ),
    GoRoute(
      path: '/trackers/add/confirm',
      builder: (_, state) =>
          TrackerConfirmationScreen(draft: (state.extra as Map<String, dynamic>?) ?? const {}),
    ),
    GoRoute(
      path: '/trackers/:id',
      builder: (_, state) => TrackerDetailScreen(trackerId: state.pathParameters['id']!),
    ),
    GoRoute(path: '/notices/saved', builder: (_, __) => const NoticeInboxScreen(onlySaved: true)),
    GoRoute(
      path: '/notices/:id',
      builder: (_, state) => NoticeDetailScreen(noticeId: state.pathParameters['id']!),
    ),
    GoRoute(
      path: '/notices/:id/compare',
      builder: (_, state) => NoticeCompareScreen(noticeId: state.pathParameters['id']!),
    ),
    GoRoute(
      path: '/notices/:id/ask',
      builder: (_, state) => NoticeAssistantScreen(noticeId: state.pathParameters['id']!),
    ),
    GoRoute(path: '/calendar', builder: (_, __) => const CalendarScreen()),
    GoRoute(path: '/settings/notifications', builder: (_, __) => const NotificationPrefsScreen()),
    GoRoute(path: '/settings/help', builder: (_, __) => const HelpAccessibilityScreen()),
    GoRoute(path: '/settings/backup', builder: (_, __) => const BackupRecoveryScreen()),
    GoRoute(path: '/settings/feedback', builder: (_, __) => const FeedbackScreen()),
    // Dedicated Screen 24 (Offline) & Screen 25 (Error & Retry)
    GoRoute(
      path: '/offline',
      builder: (ctx, _) => Scaffold(
        appBar: AppBar(title: const Text('Offline Mode')),
        body: OfflineBanner(
          message: 'You are offline. Saved notices remain readable on this device.',
          onRetry: () => ctx.go('/home'),
        ),
      ),
    ),
    GoRoute(
      path: '/error',
      builder: (ctx, state) => Scaffold(
        appBar: AppBar(title: const Text('Error')),
        body: ErrorRetryView(
          title: 'Something went wrong',
          message: state.uri.queryParameters['msg'] ?? 'Please try again.',
          retryLabel: 'Retry',
          onRetry: () => ctx.go('/home'),
        ),
      ),
    ),
  ],
);
