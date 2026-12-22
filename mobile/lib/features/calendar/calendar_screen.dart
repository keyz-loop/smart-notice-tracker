import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:table_calendar/table_calendar.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/config/app_config.dart';
import '../../core/theme/app_theme.dart';
import '../../services/providers.dart';
import '../../shared/widgets.dart';

/// Screen 17: Deadline Calendar & Reminders (7d / 3d / 1d / 0d + OS calendar .ics export)
class CalendarScreen extends ConsumerStatefulWidget {
  const CalendarScreen({super.key});

  @override
  ConsumerState<CalendarScreen> createState() => _CalendarScreenState();
}

class _CalendarScreenState extends ConsumerState<CalendarScreen> {
  DateTime _focusedDay = DateTime.now();
  DateTime _selectedDay = DateTime.now();

  Future<void> _addReminderDialog() async {
    final titleCtrl = TextEditingController();
    final offsets = <int>{7, 3, 1, 0};
    final saved = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          title: const Text('Add Reminder'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: titleCtrl,
                decoration: const InputDecoration(labelText: 'Title (e.g. SSC Last Date)'),
              ),
              const SizedBox(height: 12),
              Text('Date: ${_selectedDay.toIso8601String().split('T').first}'),
              const SizedBox(height: 8),
              Wrap(
                spacing: 6,
                children: [7, 3, 1, 0].map((d) {
                  return FilterChip(
                    label: Text(d == 0 ? 'Same day' : '${d}d before'),
                    selected: offsets.contains(d),
                    onSelected: (v) => setLocal(() => v ? offsets.add(d) : offsets.remove(d)),
                  );
                }).toList(),
              ),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                if (titleCtrl.text.trim().isEmpty) return;
                await ref.read(apiClientProvider).postJson('/reminders', body: {
                  'title': titleCtrl.text.trim(),
                  'event_type': 'application_deadline',
                  'event_date': _selectedDay.toUtc().toIso8601String(),
                  'offset_days': offsets.isEmpty ? [0] : offsets.toList(),
                  'is_user_confirmed': true,
                });
                if (ctx.mounted) Navigator.pop(ctx, true);
              },
              child: const Text('Save'),
            ),
          ],
        ),
      ),
    );
    titleCtrl.dispose();
    if (saved == true) ref.invalidate(remindersProvider);
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final remindersAsync = ref.watch(remindersProvider);

    return Scaffold(
      appBar: AppBar(title: Text(s.get('calendar'))),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _addReminderDialog,
        icon: const Icon(Icons.add_alert_rounded),
        label: const Text('Add Reminder'),
      ),
      body: Column(
        children: [
          TableCalendar(
            firstDay: DateTime.utc(2024, 1, 1),
            lastDay: DateTime.utc(2030, 12, 31),
            focusedDay: _focusedDay,
            selectedDayPredicate: (d) => isSameDay(d, _selectedDay),
            onDaySelected: (sel, foc) => setState(() {
              _selectedDay = sel;
              _focusedDay = foc;
            }),
            calendarStyle: const CalendarStyle(
              selectedDecoration: BoxDecoration(color: AppTheme.primaryBlue, shape: BoxShape.circle),
              todayDecoration: BoxDecoration(color: AppTheme.secondaryTeal, shape: BoxShape.circle),
            ),
          ),
          const Divider(height: 1),
          Expanded(
            child: remindersAsync.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (e, _) => ErrorRetryView(
                title: s.get('fetchFailed'),
                message: e.toString(),
                retryLabel: s.get('retryBtn'),
                onRetry: () => ref.invalidate(remindersProvider),
              ),
              data: (reminders) {
                if (reminders.isEmpty) {
                  return EmptyStateView(
                    icon: Icons.event_available_rounded,
                    title: s.get('calendar'),
                    message: 'No reminders saved yet. Tap Add Reminder to track a deadline.',
                  );
                }
                return ListView.separated(
                  padding: const EdgeInsets.all(16),
                  itemCount: reminders.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 10),
                  itemBuilder: (context, i) {
                    final r = reminders[i];
                    return Card(
                      child: ListTile(
                        leading: Icon(
                          r.isUserConfirmed ? Icons.event_available_rounded : Icons.warning_amber_rounded,
                          color: r.isUserConfirmed ? AppTheme.successGreen : AppTheme.warningAmber,
                        ),
                        title: Text(r.title, style: const TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: Text(
                          '${r.eventDate.split('T').first} • Alerts: ${r.offsetDays.join(', ')}d before'
                          '${r.isUserConfirmed ? '' : '\nUnconfirmed date — verify on official notice.'}',
                        ),
                        trailing: IconButton(
                          tooltip: 'Add to phone calendar',
                          icon: const Icon(Icons.calendar_today_rounded),
                          onPressed: () {
                            final uri = Uri.parse('${AppConfig.apiBaseUrl}/reminders/${r.id}/ics');
                            launchUrl(uri, mode: LaunchMode.externalApplication);
                          },
                        ),
                      ),
                    );
                  },
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}
