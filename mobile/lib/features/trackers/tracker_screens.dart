import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qr_flutter/qr_flutter.dart';
import 'package:share_plus/share_plus.dart';

import '../../core/models/models.dart';
import '../../core/theme/app_theme.dart';
import '../../services/providers.dart';
import '../../shared/widgets.dart';

/// Screen 5: Add Tracker Hub (Voice, Link, Ready-made Catalog)
class AddTrackerScreen extends ConsumerWidget {
  const AddTrackerScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final voice = ref.read(voiceServiceProvider);
    final options = [
      (
        Icons.mic_rounded,
        AppTheme.secondaryTeal,
        s.get('speakToTrack'),
        s.get('voiceExample'),
        '/trackers/add/voice',
      ),
      (
        Icons.link_rounded,
        AppTheme.primaryBlue,
        s.get('addWebsiteLink'),
        'https://example.gov.in/notices',
        '/trackers/add/link',
      ),
      (
        Icons.grid_view_rounded,
        const Color(0xFF1E7E4E),
        s.get('readyMadeSources'),
        s.get('step1Desc'),
        '/trackers/add/catalog',
      ),
    ];

    return Scaffold(
      appBar: AppBar(
        title: Text(s.get('addTracker')),
        actions: [
          SpeakerButton(
            compact: true,
            label: s.get('listen'),
            onPressed: () => voice.speak(
              '${s.get('addTracker')}. ${s.get('speakToTrack')}, ${s.get('addWebsiteLink')}, ${s.get('readyMadeSources')}.',
              locale: s.ttsLocale(),
            ),
          ),
        ],
      ),
      body: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: options.length,
        separatorBuilder: (_, __) => const SizedBox(height: 14),
        itemBuilder: (context, i) {
          final opt = options[i];
          return Card(
            child: InkWell(
              borderRadius: BorderRadius.circular(18),
              onTap: () => context.push(opt.$5),
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Row(
                  children: [
                    CircleAvatar(
                      radius: 28,
                      backgroundColor: opt.$2.withValues(alpha: 0.14),
                      child: Icon(opt.$1, color: opt.$2, size: 30),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(opt.$3, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
                          const SizedBox(height: 4),
                          Text(opt.$4, style: Theme.of(context).textTheme.bodyMedium),
                        ],
                      ),
                    ),
                    const Icon(Icons.arrow_forward_ios_rounded, size: 18),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}

/// Screen 6: Voice-based Tracker (with accessible text fallback)
class VoiceTrackerScreen extends ConsumerStatefulWidget {
  const VoiceTrackerScreen({super.key});

  @override
  ConsumerState<VoiceTrackerScreen> createState() => _VoiceTrackerScreenState();
}

class _VoiceTrackerScreenState extends ConsumerState<VoiceTrackerScreen> {
  final _textCtrl = TextEditingController();
  bool _listening = false;
  bool _loading = false;
  Map<String, dynamic>? _parsed;
  String? _error;

  Future<void> _toggleListen() async {
    final voice = ref.read(voiceServiceProvider);
    final lang = ref.read(prefsProvider).language;
    if (_listening) {
      await voice.stopListening();
      setState(() => _listening = false);
      return;
    }
    setState(() {
      _listening = true;
      _error = null;
    });
    final ok = await voice.initSpeech();
    if (!ok) {
      setState(() {
        _listening = false;
        _error = 'Voice input unavailable on this device. Please type your request below.';
      });
      return;
    }
    await voice.startListening(
      localeId: lang == 'en' ? 'en_IN' : 'hi_IN',
      onResult: (words, isFinal) {
        setState(() => _textCtrl.text = words);
        if (isFinal) {
          setState(() => _listening = false);
          _analyze();
        }
      },
    );
  }

  Future<void> _analyze() async {
    final q = _textCtrl.text.trim();
    if (q.length < 3) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final lang = ref.read(prefsProvider).language;
      final res = await ref.read(apiClientProvider).postJson(
        '/ai/voice/parse',
        body: {'text': q, 'language': lang},
        includeAuth: false,
      );
      final data = res['data'] as Map<String, dynamic>;
      setState(() => _parsed = data);
      ref.read(voiceServiceProvider).speak(
            (data['summary_text'] ?? q).toString(),
            locale: ref.read(stringsProvider).ttsLocale(),
          );
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _textCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final suggestions =
        (_parsed?['suggested_sources'] as List<dynamic>? ?? []).cast<Map<String, dynamic>>();

    return Scaffold(
      appBar: AppBar(title: Text(s.get('speakToTrack'))),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                children: [
                  Text(s.get('voiceExample'), textAlign: TextAlign.center),
                  const SizedBox(height: 16),
                  Semantics(
                    button: true,
                    label: s.get('speakToTrack'),
                    child: InkWell(
                      onTap: _toggleListen,
                      borderRadius: BorderRadius.circular(999),
                      child: CircleAvatar(
                        radius: 46,
                        backgroundColor: _listening ? AppTheme.errorRed : AppTheme.secondaryTeal,
                        child: Icon(
                          _listening ? Icons.stop_rounded : Icons.mic_rounded,
                          color: Colors.white,
                          size: 44,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  TextField(
                    controller: _textCtrl,
                    maxLines: 2,
                    decoration: InputDecoration(
                      labelText: s.get('speakToTrack'),
                      hintText: 'मुझे बिहार में रेलवे की नई भर्ती की जानकारी चाहिए।',
                    ),
                  ),
                  const SizedBox(height: 12),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                      onPressed: _loading ? null : _analyze,
                      child: _loading
                          ? const SizedBox(
                              height: 20, width: 20, child: CircularProgressIndicator(color: Colors.white))
                          : Text(s.get('continueBtn')),
                    ),
                  ),
                ],
              ),
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: 12),
            Card(
              color: const Color(0xFFFEE4E2),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Text(_error!, style: const TextStyle(color: AppTheme.errorRed)),
              ),
            ),
          ],
          if (_parsed != null) ...[
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      (_parsed!['summary_text'] ?? '').toString(),
                      style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 8,
                      children: [
                        if (_parsed!['category'] != null)
                          Chip(label: Text(_parsed!['category'].toString())),
                        if (_parsed!['state'] != null)
                          Chip(label: Text(_parsed!['state'].toString())),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            ...suggestions.map((src) {
              return Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Card(
                  child: ListTile(
                    leading: const Icon(Icons.verified_rounded, color: AppTheme.successGreen),
                    title: Text((src['name'] ?? '').toString()),
                    subtitle: Text((src['url'] ?? '').toString()),
                    trailing: const Icon(Icons.chevron_right_rounded),
                    onTap: () => context.push(
                      '/trackers/add/confirm',
                      extra: {
                        'source_id': src['id'],
                        'name': src['name'],
                        'url': src['url'],
                        'category': src['category'],
                        'keywords': (_parsed!['keywords'] as List<dynamic>? ?? []).cast<String>(),
                        'created_via': 'voice',
                      },
                    ),
                  ),
                ),
              );
            }),
          ],
        ],
      ),
    );
  }
}

/// Screen 7: Website Link Tracker
class LinkTrackerScreen extends ConsumerStatefulWidget {
  const LinkTrackerScreen({super.key});

  @override
  ConsumerState<LinkTrackerScreen> createState() => _LinkTrackerScreenState();
}

class _LinkTrackerScreenState extends ConsumerState<LinkTrackerScreen> {
  final _urlCtrl = TextEditingController();
  bool _loading = false;
  String? _error;

  Future<void> _preview() async {
    final url = _urlCtrl.text.trim();
    if (url.isEmpty) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await ref.read(apiClientProvider).postJson(
        '/sources/preview',
        body: {'url': url},
        includeAuth: false,
      );
      final data = res['data'] as Map<String, dynamic>;
      if (!mounted) return;
      context.push('/trackers/add/preview', extra: data);
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _urlCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(s.get('addWebsiteLink'))),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextField(
              controller: _urlCtrl,
              keyboardType: TextInputType.url,
              decoration: InputDecoration(
                labelText: s.get('addWebsiteLink'),
                hintText: 'https://bpsc.bihar.gov.in/',
                prefixIcon: const Icon(Icons.link_rounded),
              ),
            ),
            const SizedBox(height: 12),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Text(_error!, style: const TextStyle(color: AppTheme.errorRed)),
              ),
            FilledButton(
              onPressed: _loading ? null : _preview,
              child: _loading
                  ? const SizedBox(
                      height: 20, width: 20, child: CircularProgressIndicator(color: Colors.white))
                  : Text(s.get('continueBtn')),
            ),
          ],
        ),
      ),
    );
  }
}

/// Screen 8: Category & Ready-made Catalog Source Picker
class CatalogSourcesScreen extends ConsumerStatefulWidget {
  const CatalogSourcesScreen({super.key, this.initialCategory});

  final String? initialCategory;

  @override
  ConsumerState<CatalogSourcesScreen> createState() => _CatalogSourcesScreenState();
}

class _CatalogSourcesScreenState extends ConsumerState<CatalogSourcesScreen> {
  final _searchCtrl = TextEditingController();
  String? _selectedCategory;
  List<PublicSourceModel> _sources = const [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _selectedCategory = widget.initialCategory;
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final query = <String, String>{};
      if (_selectedCategory != null && _selectedCategory!.isNotEmpty) {
        query['category'] = _selectedCategory!;
      }
      if (_searchCtrl.text.trim().isNotEmpty) {
        query['q'] = _searchCtrl.text.trim();
      }
      final res = await ref.read(apiClientProvider).getJson('/sources/catalog', query: query);
      final rows = (res['data'] as List<dynamic>)
          .map((e) => PublicSourceModel.fromJson(e as Map<String, dynamic>))
          .toList();
      setState(() => _sources = rows);
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final lang = ref.watch(prefsProvider).language;
    final catsAsync = ref.watch(categoriesProvider);

    return Scaffold(
      appBar: AppBar(title: Text(s.get('readyMadeSources'))),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
            child: TextField(
              controller: _searchCtrl,
              onSubmitted: (_) => _load(),
              decoration: InputDecoration(
                hintText: s.get('readyMadeSources'),
                prefixIcon: const Icon(Icons.search_rounded),
                suffixIcon: IconButton(icon: const Icon(Icons.arrow_forward), onPressed: _load),
              ),
            ),
          ),
          catsAsync.when(
            loading: () => const SizedBox.shrink(),
            error: (_, __) => const SizedBox.shrink(),
            data: (cats) => SizedBox(
              height: 44,
              child: ListView(
                scrollDirection: Axis.horizontal,
                padding: const EdgeInsets.symmetric(horizontal: 16),
                children: [
                  Padding(
                    padding: const EdgeInsets.only(right: 8),
                    child: ChoiceChip(
                      label: const Text('All'),
                      selected: _selectedCategory == null,
                      onSelected: (_) {
                        setState(() => _selectedCategory = null);
                        _load();
                      },
                    ),
                  ),
                  ...cats.map(
                    (c) => Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: ChoiceChip(
                        label: Text(c.labelFor(lang)),
                        selected: _selectedCategory == c.id,
                        onSelected: (_) {
                          setState(() => _selectedCategory = c.id);
                          _load();
                        },
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 8),
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : _error != null
                    ? ErrorRetryView(
                        title: s.get('fetchFailed'),
                        message: _error!,
                        retryLabel: s.get('retryBtn'),
                        onRetry: _load,
                      )
                    : _sources.isEmpty
                        ? EmptyStateView(
                            icon: Icons.search_off_rounded,
                            title: s.get('notFound'),
                            message: s.get('step1Desc'),
                          )
                        : ListView.separated(
                            padding: const EdgeInsets.all(16),
                            itemCount: _sources.length,
                            separatorBuilder: (_, __) => const SizedBox(height: 10),
                            itemBuilder: (context, i) {
                              final src = _sources[i];
                              return Card(
                                child: ListTile(
                                  leading: CircleAvatar(
                                    backgroundColor: AppTheme.successGreen.withValues(alpha: 0.12),
                                    child: const Icon(Icons.verified_rounded,
                                        color: AppTheme.successGreen),
                                  ),
                                  title: Text(src.displayName(lang),
                                      style: const TextStyle(fontWeight: FontWeight.w700)),
                                  subtitle: Text('${src.url}${src.state != null ? ' • ${src.state}' : ''}'),
                                  trailing: const Icon(Icons.chevron_right_rounded),
                                  onTap: () => context.push(
                                    '/trackers/add/confirm',
                                    extra: {
                                      'source_id': src.id,
                                      'name': src.displayName(lang),
                                      'url': src.url,
                                      'category': src.category,
                                      'keywords': <String>[],
                                      'created_via': 'catalog',
                                    },
                                  ),
                                ),
                              );
                            },
                          ),
          ),
        ],
      ),
    );
  }
}

/// Screen 9: Source Preview Screen
class SourcePreviewScreen extends ConsumerWidget {
  const SourcePreviewScreen({super.key, required this.previewData});

  final Map<String, dynamic> previewData;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final supported = previewData['supported'] == true;
    final items =
        (previewData['preview_items'] as List<dynamic>? ?? []).cast<Map<String, dynamic>>();

    return Scaffold(
      appBar: AppBar(title: Text((previewData['page_title'] ?? s.get('addWebsiteLink')).toString())),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            color: supported ? const Color(0xFFE6F6EE) : const Color(0xFFFEE4E2),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                children: [
                  Icon(
                    supported ? Icons.check_circle_rounded : Icons.error_outline_rounded,
                    color: supported ? AppTheme.successGreen : AppTheme.errorRed,
                    size: 32,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      (previewData['user_message'] ?? '').toString(),
                      style: const TextStyle(fontWeight: FontWeight.w700),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          Text((previewData['url'] ?? '').toString(), style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: 16),
          ...items.map(
            (it) => Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Card(
                child: ListTile(
                  leading: Icon(
                    it['has_pdf'] == true ? Icons.picture_as_pdf_rounded : Icons.article_outlined,
                    color: it['has_pdf'] == true ? AppTheme.errorRed : AppTheme.primaryBlue,
                  ),
                  title: Text((it['title'] ?? '').toString()),
                  subtitle: it['deadline_iso'] != null ? Text('Deadline: ${it['deadline_iso']}') : null,
                ),
              ),
            ),
          ),
          const SizedBox(height: 16),
          if (supported)
            FilledButton(
              onPressed: () => context.push(
                '/trackers/add/confirm',
                extra: {
                  'source_id': previewData['existing_source_id'],
                  'name': previewData['page_title'] ?? previewData['url'],
                  'url': previewData['url'],
                  'category': 'government_jobs',
                  'keywords': <String>[],
                  'created_via': 'link',
                },
              ),
              child: Text(s.get('continueBtn')),
            )
          else
            OutlinedButton(onPressed: () => context.pop(), child: Text(s.get('backBtn'))),
        ],
      ),
    );
  }
}

/// Screen 10: Tracker Confirmation Screen
class TrackerConfirmationScreen extends ConsumerStatefulWidget {
  const TrackerConfirmationScreen({super.key, required this.draft});

  final Map<String, dynamic> draft;

  @override
  ConsumerState<TrackerConfirmationScreen> createState() => _TrackerConfirmationScreenState();
}

class _TrackerConfirmationScreenState extends ConsumerState<TrackerConfirmationScreen> {
  late final TextEditingController _nameCtrl;
  late final TextEditingController _kwCtrl;
  int _interval = 120;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _nameCtrl = TextEditingController(text: (widget.draft['name'] ?? '').toString());
    final kws = (widget.draft['keywords'] as List<dynamic>? ?? []).cast<String>();
    _kwCtrl = TextEditingController(text: kws.join(', '));
  }

  Future<void> _save() async {
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final kws = _kwCtrl.text
          .split(',')
          .map((e) => e.trim())
          .where((e) => e.isNotEmpty)
          .toList();
      await ref.read(apiClientProvider).postJson('/trackers', body: {
        if (widget.draft['source_id'] != null) 'source_id': widget.draft['source_id'],
        if (widget.draft['source_id'] == null) 'url': widget.draft['url'],
        'name': _nameCtrl.text.trim(),
        'category': (widget.draft['category'] ?? 'government_jobs').toString(),
        'keywords': kws,
        'check_interval_minutes': _interval,
        'created_via': (widget.draft['created_via'] ?? 'catalog').toString(),
      });
      ref.invalidate(trackersProvider);
      ref.invalidate(noticesProvider('all'));
      if (mounted) context.go('/trackers');
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _kwCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(s.get('confirmBtn'))),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(
            controller: _nameCtrl,
            decoration: const InputDecoration(labelText: 'Tracker name'),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _kwCtrl,
            decoration: const InputDecoration(
              labelText: 'Optional keywords (comma separated)',
              hintText: 'NTPC, Admit Card, Bihar',
            ),
          ),
          const SizedBox(height: 16),
          Text(s.get('checkIntervalQ'), style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            children: [60, 120, 360, 720, 1440].map((m) {
              final label = m < 60 ? '${m}m' : '${m ~/ 60}h';
              return ChoiceChip(
                label: Text(label),
                selected: _interval == m,
                onSelected: (_) => setState(() => _interval = m),
              );
            }).toList(),
          ),
          const SizedBox(height: 12),
          Text((widget.draft['url'] ?? '').toString(), style: Theme.of(context).textTheme.bodySmall),
          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: const TextStyle(color: AppTheme.errorRed)),
          ],
          const SizedBox(height: 24),
          FilledButton.icon(
            onPressed: _saving ? null : _save,
            icon: const Icon(Icons.check_rounded),
            label: Text(s.get('startTracking')),
          ),
        ],
      ),
    );
  }
}

/// Screen 11: My Trackers
class MyTrackersScreen extends ConsumerWidget {
  const MyTrackersScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(stringsProvider);
    final lang = ref.watch(prefsProvider).language;
    final trackersAsync = ref.watch(trackersProvider);

    return Scaffold(
      appBar: AppBar(
        title: Text(s.get('trackers')),
        actions: [
          IconButton(
            tooltip: s.get('addTracker'),
            onPressed: () => context.push('/trackers/add'),
            icon: const Icon(Icons.add_circle_outline_rounded),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(trackersProvider),
        child: trackersAsync.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (err, _) => ErrorRetryView(
            title: s.get('fetchFailed'),
            message: err.toString(),
            retryLabel: s.get('retryBtn'),
            onRetry: () => ref.invalidate(trackersProvider),
          ),
          data: (trackers) {
            if (trackers.isEmpty) {
              return EmptyStateView(
                icon: Icons.track_changes_rounded,
                title: s.get('trackers'),
                message: s.get('step1Desc'),
                actionLabel: s.get('addTracker'),
                onAction: () => context.push('/trackers/add'),
              );
            }
            return ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: trackers.length,
              separatorBuilder: (_, __) => const SizedBox(height: 12),
              itemBuilder: (context, i) {
                final t = trackers[i];
                return Card(
                  child: InkWell(
                    borderRadius: BorderRadius.circular(18),
                    onTap: () => context.push('/trackers/${t.id}'),
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Text(t.name,
                                    style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
                              ),
                              StatusBadge(statusCode: t.statusCode, label: t.statusLabel(lang)),
                            ],
                          ),
                          const SizedBox(height: 6),
                          Text(t.sourceUrl, maxLines: 1, overflow: TextOverflow.ellipsis),
                          const SizedBox(height: 8),
                          Text(
                            'Notices: ${t.detectedNoticesCount} • Interval: ${t.checkIntervalMinutes}m',
                            style: Theme.of(context).textTheme.bodySmall,
                          ),
                          if (t.recentError != null && t.recentError!.isNotEmpty) ...[
                            const SizedBox(height: 6),
                            Text(t.recentError!,
                                style: const TextStyle(color: AppTheme.errorRed, fontSize: 12.5)),
                          ],
                        ],
                      ),
                    ),
                  ),
                );
              },
            );
          },
        ),
      ),
    );
  }
}

/// Screen 12: Tracker Details (pause/resume, check now, edit, share/QR, delete w/ undo)
class TrackerDetailScreen extends ConsumerStatefulWidget {
  const TrackerDetailScreen({super.key, required this.trackerId});

  final String trackerId;

  @override
  ConsumerState<TrackerDetailScreen> createState() => _TrackerDetailScreenState();
}

class _TrackerDetailScreenState extends ConsumerState<TrackerDetailScreen> {
  bool _busy = false;

  Future<void> _action(Future<void> Function() fn) async {
    setState(() => _busy = true);
    try {
      await fn();
      ref.invalidate(trackersProvider);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _confirmDelete(TrackerModel t) async {
    final s = ref.read(stringsProvider);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(s.get('confirmDeleteTitle')),
        content: Text(s.get('confirmDeleteBody')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(s.get('cancelBtn'))),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: AppTheme.errorRed),
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(s.get('deleteTracker')),
          ),
        ],
      ),
    );
    if (ok != true) return;
    final api = ref.read(apiClientProvider);
    await api.deleteJson('/trackers/${t.id}');
    ref.invalidate(trackersProvider);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(s.get('deleteTracker')),
        action: SnackBarAction(
          label: s.get('undo'),
          onPressed: () async {
            await api.postJson('/trackers/${t.id}/restore');
            ref.invalidate(trackersProvider);
          },
        ),
      ),
    );
    context.go('/trackers');
  }

  Future<void> _share(TrackerModel t) async {
    final res = await ref.read(apiClientProvider).getJson('/trackers/${t.id}/share');
    final data = res['data'] as Map<String, dynamic>;
    final shareUrl = (data['share_url'] ?? '').toString();
    final shareText = (data['share_text'] ?? shareUrl).toString();
    if (!mounted) return;
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(t.name),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            QrImageView(data: shareUrl, size: 180),
            const SizedBox(height: 12),
            SelectableText(shareUrl),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Close')),
          FilledButton.icon(
            onPressed: () => Share.share(shareText),
            icon: const Icon(Icons.share_rounded),
            label: const Text('Share'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final lang = ref.watch(prefsProvider).language;
    final trackersAsync = ref.watch(trackersProvider);
    final tracker = trackersAsync.valueOrNull
        ?.where((t) => t.id == widget.trackerId)
        .cast<TrackerModel?>()
        .firstWhere((_) => true, orElse: () => null);

    if (tracker == null) {
      return Scaffold(
        appBar: AppBar(title: Text(s.get('trackers'))),
        body: const Center(child: CircularProgressIndicator()),
      );
    }

    return Scaffold(
      appBar: AppBar(
        title: Text(tracker.name),
        actions: [
          IconButton(icon: const Icon(Icons.share_rounded), onPressed: () => _share(tracker)),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  StatusBadge(statusCode: tracker.statusCode, label: tracker.statusLabel(lang)),
                  const SizedBox(height: 12),
                  Text(tracker.sourceName, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
                  const SizedBox(height: 4),
                  SelectableText(tracker.sourceUrl),
                  const Divider(height: 24),
                  Text('Last successful check: ${tracker.lastSuccessfulCheckAt ?? 'Not yet'}'),
                  Text('Last attempted check: ${tracker.lastAttemptedCheckAt ?? 'Not yet'}'),
                  Text('Next scheduled check: ${tracker.nextCheckAt ?? 'Scheduled'}'),
                  Text('Detected notices: ${tracker.detectedNoticesCount}'),
                  if (tracker.recentError != null) ...[
                    const SizedBox(height: 8),
                    Text(tracker.recentError!, style: const TextStyle(color: AppTheme.errorRed)),
                  ],
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),
          FilledButton.icon(
            onPressed: _busy
                ? null
                : () => _action(() async {
                      final res = await ref
                          .read(apiClientProvider)
                          .postJson('/trackers/${tracker.id}/check-now');
                      if (mounted) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(content: Text((res['message'] ?? 'Done').toString())),
                        );
                      }
                      ref.invalidate(noticesProvider('all'));
                    }),
            icon: const Icon(Icons.refresh_rounded),
            label: Text(s.get('checkNow')),
          ),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: _busy
                ? null
                : () => _action(() async {
                      final ep = tracker.isPaused ? 'resume' : 'pause';
                      await ref.read(apiClientProvider).postJson('/trackers/${tracker.id}/$ep');
                    }),
            icon: Icon(tracker.isPaused ? Icons.play_arrow_rounded : Icons.pause_rounded),
            label: Text(tracker.isPaused ? s.get('resume') : s.get('pause')),
          ),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: () => _share(tracker),
            icon: const Icon(Icons.qr_code_rounded),
            label: Text(s.get('share')),
          ),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(
              foregroundColor: AppTheme.errorRed,
              side: const BorderSide(color: AppTheme.errorRed),
            ),
            onPressed: () => _confirmDelete(tracker),
            icon: const Icon(Icons.delete_outline_rounded),
            label: Text(s.get('deleteTracker')),
          ),
          const SizedBox(height: 10),
          if (tracker.shareCode.isNotEmpty)
            Text('Share code: ${jsonEncode(tracker.shareCode).replaceAll('"', '')}',
                textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodySmall),
        ],
      ),
    );
  }
}
