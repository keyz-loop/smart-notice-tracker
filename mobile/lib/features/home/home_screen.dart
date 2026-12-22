import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../services/providers.dart';
import '../../shared/widgets.dart';

/// Screen 4: Home Screen — polished, uncluttered, accessible primary hub.
class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final prefs = ref.watch(prefsProvider);
    final offline = ref.watch(offlineModeProvider);
    final trackersAsync = ref.watch(trackersProvider);
    final noticesAsync = ref.watch(noticesProvider('all'));
    final catsAsync = ref.watch(categoriesProvider);
    final voice = ref.read(voiceServiceProvider);

    return Scaffold(
      appBar: AppBar(
        titleSpacing: 16,
        title: Row(
          children: [
            const SmartNoticeLogo(size: 34),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                s.get('appName'),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: s.get('chooseLanguage'),
            onPressed: () => context.push('/language?from=settings'),
            icon: const Icon(Icons.translate_rounded),
          ),
          IconButton(
            tooltip: s.get('listen'),
            onPressed: () => voice.speak(
              '${s.get('appName')}. ${s.get('tagline')}',
              locale: s.ttsLocale(),
            ),
            icon: const Icon(Icons.volume_up_rounded),
          ),
          IconButton(
            tooltip: s.get('calendar'),
            onPressed: () => context.push('/calendar'),
            icon: const Icon(Icons.calendar_month_rounded),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(trackersProvider);
          ref.invalidate(noticesProvider('all'));
        },
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 28),
          children: [
            if (offline) ...[
              OfflineBanner(
                message: s.get('offlineBanner'),
                onRetry: () {
                  ref.invalidate(trackersProvider);
                  ref.invalidate(noticesProvider('all'));
                },
              ),
              const SizedBox(height: 12),
            ],
            // Primary Hero Action: Voice & Add Tracker
            Card(
              color: AppTheme.primaryBlue,
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      s.get('tagline'),
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 15.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 16),
                    FilledButton.icon(
                      style: FilledButton.styleFrom(
                        backgroundColor: AppTheme.secondaryTeal,
                        foregroundColor: Colors.white,
                        minimumSize: Size.fromHeight(prefs.guidedMode ? 64 : 56),
                      ),
                      onPressed: () => context.push('/trackers/add/voice'),
                      icon: const Icon(Icons.mic_rounded, size: 28),
                      label: Text(s.get('speakToTrack')),
                    ),
                    const SizedBox(height: 10),
                    OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.white,
                        side: const BorderSide(color: Colors.white70, width: 1.4),
                      ),
                      onPressed: () => context.push('/trackers/add'),
                      icon: const Icon(Icons.add_circle_outline_rounded),
                      label: Text(s.get('addTracker')),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            // Active Tracker Count & Health Indicator
            trackersAsync.when(
              loading: () => const LinearProgressIndicator(),
              error: (_, __) => const SizedBox.shrink(),
              data: (trackers) {
                final activeCount = trackers.where((t) => !t.isPaused).length;
                final failedCount = trackers
                    .where((t) => t.statusCode == 'check_failed' || t.statusCode == 'retrying')
                    .length;
                return Row(
                  children: [
                    Expanded(
                      child: InkWell(
                        borderRadius: BorderRadius.circular(18),
                        onTap: () => context.go('/trackers'),
                        child: Card(
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(s.get('activeTrackers'), style: const TextStyle(fontSize: 13)),
                                const SizedBox(height: 4),
                                Text(
                                  '$activeCount',
                                  style: const TextStyle(
                                    fontSize: 28,
                                    fontWeight: FontWeight.w800,
                                    color: AppTheme.primaryBlue,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: InkWell(
                        borderRadius: BorderRadius.circular(18),
                        onTap: () => context.go('/trackers'),
                        child: Card(
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(s.get('trackerHealth'), style: const TextStyle(fontSize: 13)),
                                const SizedBox(height: 8),
                                StatusBadge(
                                  statusCode: failedCount > 0 ? 'retrying' : 'active',
                                  label: failedCount > 0
                                      ? '$failedCount ${s.get('statusRetrying')}'
                                      : s.get('statusActive'),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                );
              },
            ),
            const SizedBox(height: 20),
            // Quick Categories
            Text(
              s.get('quickCategories'),
              style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800),
            ),
            const SizedBox(height: 10),
            catsAsync.when(
              loading: () => const SizedBox(height: 48),
              error: (_, __) => const SizedBox.shrink(),
              data: (cats) => SizedBox(
                height: 48,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: cats.length,
                  separatorBuilder: (_, __) => const SizedBox(width: 8),
                  itemBuilder: (context, i) {
                    final c = cats[i];
                    return ActionChip(
                      avatar: Icon(categoryIcon(c.icon), size: 18),
                      label: Text(c.labelFor(prefs.language)),
                      onPressed: () => context.push('/trackers/add/catalog?category=${c.id}'),
                    );
                  },
                ),
              ),
            ),
            const SizedBox(height: 20),
            // Upcoming Deadlines
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  s.get('upcomingDeadlines'),
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800),
                ),
                TextButton(
                  onPressed: () => context.push('/calendar'),
                  child: Text(s.get('calendar')),
                ),
              ],
            ),
            const SizedBox(height: 6),
            noticesAsync.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (err, _) => ErrorRetryView(
                title: s.get('fetchFailed'),
                message: err.toString(),
                retryLabel: s.get('retryBtn'),
                onRetry: () => ref.invalidate(noticesProvider('all')),
              ),
              data: (notices) {
                final withDeadlines =
                    notices.where((n) => n.applicationDeadline != null).take(3).toList();
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (withDeadlines.isEmpty)
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(14),
                          child: Text(s.get('notFound')),
                        ),
                      )
                    else
                      ...withDeadlines.map(
                        (n) => Padding(
                          padding: const EdgeInsets.only(bottom: 10),
                          child: Card(
                            child: ListTile(
                              leading: const CircleAvatar(
                                backgroundColor: Color(0xFFFEF3C7),
                                child: Icon(Icons.event_rounded, color: AppTheme.warningAmber),
                              ),
                              title: Text(n.title, maxLines: 2, overflow: TextOverflow.ellipsis),
                              subtitle: Text(
                                n.applicationDeadline!.split('T').first,
                                style: const TextStyle(fontWeight: FontWeight.w700),
                              ),
                              onTap: () => context.push('/notices/${n.id}'),
                            ),
                          ),
                        ),
                      ),
                    const SizedBox(height: 16),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          s.get('recentNotices'),
                          style: Theme.of(context)
                              .textTheme
                              .titleMedium
                              ?.copyWith(fontWeight: FontWeight.w800),
                        ),
                        TextButton(
                          onPressed: () => context.go('/notices'),
                          child: Text(s.get('notices')),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    if (notices.isEmpty)
                      EmptyStateView(
                        icon: Icons.inbox_outlined,
                        title: s.get('recentNotices'),
                        message: s.get('step1Desc'),
                        actionLabel: s.get('addTracker'),
                        onAction: () => context.push('/trackers/add'),
                      )
                    else
                      ...notices.take(5).map(
                            (n) => Padding(
                              padding: const EdgeInsets.only(bottom: 10),
                              child: Card(
                                child: ListTile(
                                  title: Text(n.title, maxLines: 2, overflow: TextOverflow.ellipsis),
                                  subtitle: Text('${n.sourceName} • ${n.matchLabel(prefs.language)}'),
                                  trailing: const Icon(Icons.chevron_right_rounded),
                                  onTap: () => context.push('/notices/${n.id}'),
                                ),
                              ),
                            ),
                          ),
                  ],
                );
              },
            ),
            const SizedBox(height: 16),
            Text(
              s.get('noAccountDisclaimer'),
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}
