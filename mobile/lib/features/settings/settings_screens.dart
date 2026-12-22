import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../services/providers.dart';
import '../../shared/widgets.dart';

/// Screen 20: Settings Hub (Offline/low-data, cache, storage, theme, language, matching, guided mode)
class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});

  @override
  ConsumerState<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends ConsumerState<SettingsScreen> {
  int _cacheBytes = 0;

  @override
  void initState() {
    super.initState();
    _loadStorage();
  }

  Future<void> _loadStorage() async {
    final b = await ref.read(localCacheProvider).estimateStorageBytes();
    if (mounted) setState(() => _cacheBytes = b);
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final prefs = ref.watch(prefsProvider);

    return Scaffold(
      appBar: AppBar(title: Text(s.get('settings'))),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Column(
              children: [
                ListTile(
                  leading: const Icon(Icons.translate_rounded),
                  title: Text(s.get('chooseLanguage')),
                  subtitle: Text(prefs.language.toUpperCase()),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/language?from=settings'),
                ),
                const Divider(height: 1),
                SwitchListTile(
                  secondary: const Icon(Icons.accessibility_new_rounded),
                  title: const Text('Guided Mode (Larger controls & simpler layout)'),
                  value: prefs.guidedMode,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'guided_mode': v},
                        prefs.copyWith(guidedMode: v),
                      ),
                ),
                const Divider(height: 1),
                SwitchListTile(
                  secondary: const Icon(Icons.dark_mode_outlined),
                  title: const Text('Dark Theme'),
                  value: prefs.themeMode == 'dark',
                  onChanged: (v) {
                    final mode = v ? 'dark' : 'light';
                    ref.read(prefsProvider.notifier).updatePrefs(
                          {'theme_mode': mode},
                          prefs.copyWith(themeMode: mode),
                        );
                  },
                ),
                const Divider(height: 1),
                SwitchListTile(
                  secondary: const Icon(Icons.filter_alt_outlined),
                  title: const Text('Smart Eligibility Matching'),
                  subtitle: const Text('Rank relevant notices (never guarantees eligibility)'),
                  value: prefs.matchingEnabled,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'matching_enabled': v},
                        prefs.copyWith(matchingEnabled: v),
                      ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Card(
            child: Column(
              children: [
                SwitchListTile(
                  secondary: const Icon(Icons.data_saver_on_rounded),
                  title: const Text('Low-data mode'),
                  value: prefs.lowDataMode,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'low_data_mode': v},
                        prefs.copyWith(lowDataMode: v),
                      ),
                ),
                const Divider(height: 1),
                SwitchListTile(
                  secondary: const Icon(Icons.wifi_rounded),
                  title: const Text('Download PDFs only on Wi-Fi'),
                  value: prefs.downloadPdfWifiOnly,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'download_pdf_wifi_only': v},
                        prefs.copyWith(downloadPdfWifiOnly: v),
                      ),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.storage_rounded),
                  title: const Text('Offline Cache Storage'),
                  subtitle: Text('${(_cacheBytes / 1024).toStringAsFixed(1)} KB used'),
                  trailing: TextButton(
                    onPressed: () async {
                      await ref.read(localCacheProvider).clearAll();
                      await _loadStorage();
                      if (mounted) {
                        ScaffoldMessenger.of(context)
                            .showSnackBar(const SnackBar(content: Text('Cache cleared')));
                      }
                    },
                    child: const Text('Clear'),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Card(
            child: Column(
              children: [
                ListTile(
                  leading: const Icon(Icons.notifications_outlined),
                  title: const Text('Notification Preferences'),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/settings/notifications'),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.bookmark_outline_rounded),
                  title: Text(s.get('savedNotices')),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/notices/saved'),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.help_outline_rounded),
                  title: const Text('Help & Accessibility'),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/settings/help'),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.backup_outlined),
                  title: const Text('Backup, Recovery & Data Deletion'),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/settings/backup'),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.feedback_outlined),
                  title: const Text('Feedback & Error Report'),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => context.push('/settings/feedback'),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          Text(
            s.get('noAccountDisclaimer'),
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.bodySmall,
          ),
        ],
      ),
    );
  }
}

/// Screen 19: Notification Preferences
class NotificationPrefsScreen extends ConsumerWidget {
  const NotificationPrefsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final prefs = ref.watch(prefsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Notification Preferences')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Column(
              children: [
                RadioListTile<String>(
                  title: const Text('All notifications'),
                  value: 'all',
                  groupValue: prefs.notificationMode,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'notification_mode': v},
                        prefs.copyWith(notificationMode: v),
                      ),
                ),
                RadioListTile<String>(
                  title: const Text('Important updates only'),
                  value: 'important',
                  groupValue: prefs.notificationMode,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'notification_mode': v},
                        prefs.copyWith(notificationMode: v),
                      ),
                ),
                RadioListTile<String>(
                  title: const Text('Daily summary'),
                  value: 'daily_summary',
                  groupValue: prefs.notificationMode,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'notification_mode': v},
                        prefs.copyWith(notificationMode: v),
                      ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Card(
            child: Column(
              children: [
                SwitchListTile(
                  title: const Text('Quiet Hours (22:00 – 07:00)'),
                  value: prefs.quietHoursEnabled,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'quiet_hours_enabled': v},
                        prefs.copyWith(quietHoursEnabled: v),
                      ),
                ),
                SwitchListTile(
                  title: const Text('Deadline Reminders'),
                  value: prefs.deadlineRemindersEnabled,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'deadline_reminders_enabled': v},
                        prefs.copyWith(deadlineRemindersEnabled: v),
                      ),
                ),
                SwitchListTile(
                  title: const Text('Sound'),
                  value: prefs.soundEnabled,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'sound_enabled': v},
                        prefs.copyWith(soundEnabled: v),
                      ),
                ),
                SwitchListTile(
                  title: const Text('Vibration'),
                  value: prefs.vibrationEnabled,
                  onChanged: (v) => ref.read(prefsProvider.notifier).updatePrefs(
                        {'vibration_enabled': v},
                        prefs.copyWith(vibrationEnabled: v),
                      ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Screen 21: Help & Accessibility
class HelpAccessibilityScreen extends ConsumerWidget {
  const HelpAccessibilityScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final voice = ref.read(voiceServiceProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Help & Accessibility')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(s.get('listen'), style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
                  const SizedBox(height: 8),
                  const Text(
                    'Tap the speaker button on any screen to hear instructions and notice summaries aloud in your chosen language.',
                  ),
                  const SizedBox(height: 12),
                  SpeakerButton(
                    label: s.get('listen'),
                    onPressed: () => voice.speak(
                      '${s.get('step1Title')}. ${s.get('step2Title')}. ${s.get('step3Title')}.',
                      locale: s.ttsLocale(),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          const Card(
            child: Padding(
              padding: EdgeInsets.all(18),
              child: Text(
                '• No account or phone number required.\n'
                '• Supports Hindi, English, and Bhojpuri.\n'
                '• Works with screen readers and system font scaling.\n'
                '• Always verify deadlines and eligibility on the official notice link.',
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Screen 22: Backup, Recovery & Data Deletion
class BackupRecoveryScreen extends ConsumerStatefulWidget {
  const BackupRecoveryScreen({super.key});

  @override
  ConsumerState<BackupRecoveryScreen> createState() => _BackupRecoveryScreenState();
}

class _BackupRecoveryScreenState extends ConsumerState<BackupRecoveryScreen> {
  String? _recoveryCode;
  final _restoreCtrl = TextEditingController();
  String? _statusMsg;

  Future<void> _generateCode() async {
    final res = await ref.read(apiClientProvider).postJson('/installations/recovery-code');
    final data = res['data'] as Map<String, dynamic>;
    setState(() {
      _recoveryCode = data['recovery_code'] as String;
      _statusMsg = 'Save this recovery code safely — it is shown only once.';
    });
  }

  Future<void> _recover() async {
    final code = _restoreCtrl.text.trim();
    if (code.isEmpty) return;
    try {
      final api = ref.read(apiClientProvider);
      final res = await api.postJson('/installations/recover', body: {'recovery_code': code}, includeAuth: false);
      final data = res['data'] as Map<String, dynamic>;
      await api.saveSession(data['installation_id'] as String, data['install_token'] as String);
      ref.invalidate(trackersProvider);
      setState(() => _statusMsg = 'Account trackers recovered successfully.');
    } catch (e) {
      setState(() => _statusMsg = e.toString());
    }
  }

  Future<void> _exportJson() async {
    final res = await ref.read(apiClientProvider).getJson('/installations/backup');
    final pretty = const JsonEncoder.withIndent('  ').convert(res['data']);
    await Clipboard.setData(ClipboardData(text: pretty));
    setState(() => _statusMsg = 'Backup JSON copied to clipboard.');
  }

  Future<void> _deleteAll() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete all data?'),
        content: const Text('This permanently deletes your trackers, reminders, and preferences.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: AppTheme.errorRed),
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Delete permanently'),
          ),
        ],
      ),
    );
    if (ok != true) return;
    final api = ref.read(apiClientProvider);
    await api.deleteJson('/installations/me');
    await api.clearSession();
    await ref.read(localCacheProvider).clearAll();
    if (mounted) context.go('/language');
  }

  @override
  void dispose() {
    _restoreCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Backup & Recovery')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Card(
            color: Color(0xFFFFFBEB),
            child: Padding(
              padding: EdgeInsets.all(14),
              child: Text(
                'Uninstalling the app or changing phones without a recovery code or backup may lose access to your trackers.',
              ),
            ),
          ),
          const SizedBox(height: 12),
          if (_recoveryCode != null)
            Card(
              child: ListTile(
                title: SelectableText(_recoveryCode!,
                    style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800)),
                trailing: IconButton(
                  icon: const Icon(Icons.copy_rounded),
                  onPressed: () => Clipboard.setData(ClipboardData(text: _recoveryCode!)),
                ),
              ),
            ),
          if (_statusMsg != null) ...[
            const SizedBox(height: 8),
            Text(_statusMsg!, style: const TextStyle(fontWeight: FontWeight.w600)),
          ],
          const SizedBox(height: 12),
          FilledButton.icon(
            onPressed: _generateCode,
            icon: const Icon(Icons.key_rounded),
            label: const Text('Generate Recovery Code'),
          ),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: _exportJson,
            icon: const Icon(Icons.download_rounded),
            label: const Text('Export Backup JSON'),
          ),
          const Divider(height: 32),
          TextField(
            controller: _restoreCtrl,
            decoration: const InputDecoration(
              labelText: 'Enter recovery code to restore',
              hintText: 'SNT-XXXX-XXXX-XXXX',
            ),
          ),
          const SizedBox(height: 10),
          OutlinedButton(onPressed: _recover, child: const Text('Restore Trackers')),
          const Divider(height: 32),
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(
              foregroundColor: AppTheme.errorRed,
              side: const BorderSide(color: AppTheme.errorRed),
            ),
            onPressed: _deleteAll,
            icon: const Icon(Icons.delete_forever_rounded),
            label: const Text('Delete All My Data'),
          ),
        ],
      ),
    );
  }
}

/// Screen 23: Feedback & Error Report
class FeedbackScreen extends ConsumerStatefulWidget {
  const FeedbackScreen({super.key});

  @override
  ConsumerState<FeedbackScreen> createState() => _FeedbackScreenState();
}

class _FeedbackScreenState extends ConsumerState<FeedbackScreen> {
  String _type = 'general_feedback';
  final _subjectCtrl = TextEditingController();
  final _msgCtrl = TextEditingController();
  bool _sending = false;
  String? _status;

  Future<void> _submit() async {
    if (_subjectCtrl.text.trim().isEmpty || _msgCtrl.text.trim().isEmpty) return;
    setState(() => _sending = true);
    try {
      final res = await ref.read(apiClientProvider).postJson('/feedback', body: {
        'report_type': _type,
        'subject': _subjectCtrl.text.trim(),
        'message': _msgCtrl.text.trim(),
      });
      _subjectCtrl.clear();
      _msgCtrl.clear();
      setState(() => _status = (res['message'] ?? 'Sent!').toString());
    } catch (e) {
      setState(() => _status = e.toString());
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  void dispose() {
    _subjectCtrl.dispose();
    _msgCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Feedback & Error Report')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          DropdownButtonFormField<String>(
            value: _type,
            decoration: const InputDecoration(labelText: 'Report type'),
            items: const [
              DropdownMenuItem(value: 'general_feedback', child: Text('General Feedback')),
              DropdownMenuItem(value: 'error_report', child: Text('App Error')),
              DropdownMenuItem(value: 'broken_source', child: Text('Broken Website Source')),
              DropdownMenuItem(value: 'incorrect_summary', child: Text('Incorrect Notice Summary')),
            ],
            onChanged: (v) => setState(() => _type = v ?? 'general_feedback'),
          ),
          const SizedBox(height: 12),
          TextField(controller: _subjectCtrl, decoration: const InputDecoration(labelText: 'Subject')),
          const SizedBox(height: 12),
          TextField(
            controller: _msgCtrl,
            maxLines: 4,
            decoration: const InputDecoration(labelText: 'Details'),
          ),
          const SizedBox(height: 16),
          FilledButton(
            onPressed: _sending ? null : _submit,
            child: const Text('Submit Report'),
          ),
          if (_status != null) ...[
            const SizedBox(height: 12),
            Text(_status!, style: const TextStyle(fontWeight: FontWeight.w700)),
          ],
        ],
      ),
    );
  }
}
