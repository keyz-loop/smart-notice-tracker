import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:share_plus/share_plus.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/app_theme.dart';
import '../../services/providers.dart';
import '../../shared/widgets.dart';

/// Screen 13: Notice Inbox & Screen 18: Saved Notices
class NoticeInboxScreen extends ConsumerStatefulWidget {
  const NoticeInboxScreen({super.key, this.onlySaved = false});

  final bool onlySaved;

  @override
  ConsumerState<NoticeInboxScreen> createState() => _NoticeInboxScreenState();
}

class _NoticeInboxScreenState extends ConsumerState<NoticeInboxScreen> {
  String _filter = 'all';

  @override
  void initState() {
    super.initState();
    _filter = widget.onlySaved ? 'saved' : 'all';
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final lang = ref.watch(prefsProvider).language;
    final offline = ref.watch(offlineModeProvider);
    final noticesAsync = ref.watch(noticesProvider(_filter));

    return Scaffold(
      appBar: AppBar(
        title: Text(widget.onlySaved ? s.get('savedNotices') : s.get('notices')),
        actions: [
          if (!widget.onlySaved)
            IconButton(
              tooltip: s.get('savedNotices'),
              icon: const Icon(Icons.bookmark_rounded),
              onPressed: () => context.push('/notices/saved'),
            ),
        ],
      ),
      body: Column(
        children: [
          if (offline) OfflineBanner(message: s.get('offlineBanner')),
          if (!widget.onlySaved)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 10, 16, 4),
              child: Row(
                children: [
                  ChoiceChip(
                    label: const Text('All'),
                    selected: _filter == 'all',
                    onSelected: (_) => setState(() => _filter = 'all'),
                  ),
                  const SizedBox(width: 8),
                  ChoiceChip(
                    label: const Text('My Trackers'),
                    selected: _filter == 'tracked',
                    onSelected: (_) => setState(() => _filter = 'tracked'),
                  ),
                  const SizedBox(width: 8),
                  ChoiceChip(
                    label: Text(s.get('savedNotices')),
                    selected: _filter == 'saved',
                    onSelected: (_) => setState(() => _filter = 'saved'),
                  ),
                ],
              ),
            ),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () async => ref.invalidate(noticesProvider(_filter)),
              child: noticesAsync.when(
                loading: () => const Center(child: CircularProgressIndicator()),
                error: (e, _) => ErrorRetryView(
                  title: s.get('fetchFailed'),
                  message: e.toString(),
                  retryLabel: s.get('retryBtn'),
                  onRetry: () => ref.invalidate(noticesProvider(_filter)),
                ),
                data: (notices) {
                  if (notices.isEmpty) {
                    return EmptyStateView(
                      icon: Icons.inbox_rounded,
                      title: widget.onlySaved ? s.get('savedNotices') : s.get('notices'),
                      message: s.get('notFound'),
                    );
                  }
                  return ListView.separated(
                    padding: const EdgeInsets.all(16),
                    itemCount: notices.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 12),
                    itemBuilder: (context, i) {
                      final n = notices[i];
                      return Card(
                        child: InkWell(
                          borderRadius: BorderRadius.circular(18),
                          onTap: () => context.push('/notices/${n.id}'),
                          child: Padding(
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Wrap(
                                  spacing: 8,
                                  runSpacing: 6,
                                  children: [
                                    Chip(
                                      visualDensity: VisualDensity.compact,
                                      label: Text(n.matchLabel(lang), style: const TextStyle(fontSize: 11.5)),
                                    ),
                                    if (n.hasChanges)
                                      const Chip(
                                        visualDensity: VisualDensity.compact,
                                        backgroundColor: Color(0xFFFEF3C7),
                                        label: Text('Updated', style: TextStyle(fontSize: 11.5)),
                                      ),
                                    if (n.documentCount > 0)
                                      Chip(
                                        visualDensity: VisualDensity.compact,
                                        avatar: const Icon(Icons.picture_as_pdf_rounded, size: 15),
                                        label: Text('${n.documentCount} PDF'),
                                      ),
                                  ],
                                ),
                                const SizedBox(height: 8),
                                Text(n.title,
                                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800)),
                                const SizedBox(height: 4),
                                Text(n.sourceName, style: Theme.of(context).textTheme.bodySmall),
                                if (n.applicationDeadline != null) ...[
                                  const SizedBox(height: 6),
                                  Text(
                                    'Deadline: ${n.applicationDeadline!.split('T').first}',
                                    style: const TextStyle(
                                      color: AppTheme.warningAmber,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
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
          ),
        ],
      ),
    );
  }
}

/// Screen 14: Notice Detail (Simple summary, who for, dates, actions, docs, refs, TTS, save, share)
class NoticeDetailScreen extends ConsumerStatefulWidget {
  const NoticeDetailScreen({super.key, required this.noticeId});

  final String noticeId;

  @override
  ConsumerState<NoticeDetailScreen> createState() => _NoticeDetailScreenState();
}

class _NoticeDetailScreenState extends ConsumerState<NoticeDetailScreen> {
  Map<String, dynamic>? _detail;
  Map<String, dynamic>? _summary;
  bool _loading = true;
  bool _saved = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final lang = ref.read(prefsProvider).language;
    final api = ref.read(apiClientProvider);
    final cache = ref.read(localCacheProvider);
    try {
      final dRes = await api.getJson('/notices/${widget.noticeId}', query: {'language': lang});
      final d = dRes['data'] as Map<String, dynamic>;
      Map<String, dynamic>? sum = d['summary'] as Map<String, dynamic>?;
      if (sum == null) {
        final sRes = await api.postJson('/ai/notices/${widget.noticeId}/summary?language=$lang');
        sum = sRes['data'] as Map<String, dynamic>;
      }
      await cache.cacheSummary(widget.noticeId, lang, sum);
      setState(() {
        _detail = d;
        _summary = sum;
        _saved = d['is_saved'] == true;
      });
    } catch (e) {
      final cachedSum = await cache.getCachedSummary(widget.noticeId, lang);
      if (cachedSum != null) {
        setState(() => _summary = cachedSum);
      } else {
        setState(() => _error = e.toString());
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _toggleSave() async {
    final api = ref.read(apiClientProvider);
    if (_saved) {
      await api.deleteJson('/notices/${widget.noticeId}/save');
    } else {
      await api.postJson('/notices/${widget.noticeId}/save');
    }
    setState(() => _saved = !_saved);
    ref.invalidate(noticesProvider('saved'));
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final voice = ref.read(voiceServiceProvider);

    if (_loading) {
      return Scaffold(appBar: AppBar(), body: const Center(child: CircularProgressIndicator()));
    }
    if (_error != null && _detail == null && _summary == null) {
      return Scaffold(
        appBar: AppBar(),
        body: ErrorRetryView(
          title: s.get('fetchFailed'),
          message: _error!,
          retryLabel: s.get('retryBtn'),
          onRetry: _load,
        ),
      );
    }

    final title = (_detail?['title'] ?? s.get('notices')).toString();
    final url = (_detail?['url'] ?? '').toString();
    final sumText = (_summary?['simple_summary'] ?? '').toString();
    final who = (_summary?['who_is_it_for'] ?? s.get('notFound')).toString();
    final steps = (_summary?['action_steps'] as List<dynamic>? ?? []).cast<String>();
    final docs = (_summary?['required_documents'] as List<dynamic>? ?? []).cast<String>();
    final dates = (_summary?['important_dates'] as List<dynamic>? ?? []).cast<Map<String, dynamic>>();
    final refs = (_summary?['source_references'] as List<dynamic>? ?? []).cast<Map<String, dynamic>>();
    final confNotes = (_summary?['confidence_notes'] ?? '').toString();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Notice'),
        actions: [
          IconButton(
            tooltip: s.get('savedNotices'),
            icon: Icon(_saved ? Icons.bookmark_rounded : Icons.bookmark_border_rounded),
            onPressed: _toggleSave,
          ),
          IconButton(
            tooltip: s.get('share'),
            icon: const Icon(Icons.share_rounded),
            onPressed: () => Share.share('$title\n\n$sumText\n\nSource: $url'),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(title, style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              SpeakerButton(
                label: s.get('listen'),
                onPressed: () => voice.speak('$title. $sumText. $who', locale: s.ttsLocale()),
              ),
              OutlinedButton.icon(
                onPressed: () => context.push('/notices/${widget.noticeId}/ask'),
                icon: const Icon(Icons.question_answer_rounded),
                label: Text(s.get('askAboutNotice')),
              ),
              OutlinedButton.icon(
                onPressed: () => context.push('/notices/${widget.noticeId}/compare'),
                icon: const Icon(Icons.compare_arrows_rounded),
                label: Text(s.get('compareVersions')),
              ),
            ],
          ),
          const SizedBox(height: 16),
          _sectionCard(s.get('simpleSummary'), sumText),
          const SizedBox(height: 12),
          _sectionCard(s.get('whoIsItFor'), who),
          if (dates.isNotEmpty) ...[
            const SizedBox(height: 12),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(s.get('importantDates'), style: const TextStyle(fontWeight: FontWeight.w800)),
                    const SizedBox(height: 8),
                    ...dates.map((d) => Padding(
                          padding: const EdgeInsets.only(bottom: 4),
                          child: Text('• ${d['label']}: ${d['value']}'),
                        )),
                  ],
                ),
              ),
            ),
          ],
          if (steps.isNotEmpty) ...[
            const SizedBox(height: 12),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(s.get('whatToDo'), style: const TextStyle(fontWeight: FontWeight.w800)),
                    const SizedBox(height: 8),
                    ...steps.asMap().entries.map((e) => Padding(
                          padding: const EdgeInsets.only(bottom: 6),
                          child: Text('${e.key + 1}. ${e.value}'),
                        )),
                  ],
                ),
              ),
            ),
          ],
          if (docs.isNotEmpty) ...[
            const SizedBox(height: 12),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(s.get('requiredDocs'), style: const TextStyle(fontWeight: FontWeight.w800)),
                    const SizedBox(height: 8),
                    ...docs.map((d) => Text('• $d')),
                  ],
                ),
              ),
            ),
          ],
          if (confNotes.isNotEmpty) ...[
            const SizedBox(height: 12),
            Card(
              color: const Color(0xFFFFFBEB),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Text(confNotes, style: const TextStyle(fontSize: 13)),
              ),
            ),
          ],
          if (refs.isNotEmpty) ...[
            const SizedBox(height: 12),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(s.get('sourceRefs'), style: const TextStyle(fontWeight: FontWeight.w800)),
                    const SizedBox(height: 8),
                    ...refs.map(
                      (r) => ListTile(
                        dense: true,
                        contentPadding: EdgeInsets.zero,
                        leading: const Icon(Icons.open_in_new_rounded, size: 18),
                        title: Text((r['label'] ?? 'Source').toString()),
                        subtitle: Text((r['url'] ?? '').toString(), maxLines: 1, overflow: TextOverflow.ellipsis),
                        onTap: () {
                          final u = Uri.tryParse((r['url'] ?? '').toString());
                          if (u != null) launchUrl(u, mode: LaunchMode.externalApplication);
                        },
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
          const SizedBox(height: 16),
          if (url.isNotEmpty)
            FilledButton.icon(
              onPressed: () {
                final u = Uri.tryParse(url);
                if (u != null) launchUrl(u, mode: LaunchMode.externalApplication);
              },
              icon: const Icon(Icons.open_in_new_rounded),
              label: Text(s.get('openOriginal')),
            ),
        ],
      ),
    );
  }

  Widget _sectionCard(String heading, String body) => Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(heading, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800)),
              const SizedBox(height: 8),
              Text(body, style: const TextStyle(fontSize: 15, height: 1.45)),
            ],
          ),
        ),
      );
}

/// Screen 15: Notice Version Comparison
class NoticeCompareScreen extends ConsumerStatefulWidget {
  const NoticeCompareScreen({super.key, required this.noticeId});

  final String noticeId;

  @override
  ConsumerState<NoticeCompareScreen> createState() => _NoticeCompareScreenState();
}

class _NoticeCompareScreenState extends ConsumerState<NoticeCompareScreen> {
  Map<String, dynamic>? _data;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final res = await ref.read(apiClientProvider).getJson('/notices/${widget.noticeId}/versions');
      setState(() => _data = res['data'] as Map<String, dynamic>);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final comp = _data?['latest_comparison'] as Map<String, dynamic>?;
    final versions = (_data?['versions'] as List<dynamic>? ?? []).cast<Map<String, dynamic>>();

    return Scaffold(
      appBar: AppBar(title: Text(s.get('compareVersions'))),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (comp != null)
                  Card(
                    color: const Color(0xFFFEF3C7),
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            (comp['change_summary'] ?? 'Updated').toString(),
                            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
                          ),
                          const SizedBox(height: 8),
                          if (comp['previous_deadline'] != null)
                            Text('Previous deadline: ${comp['previous_deadline']}'),
                          if (comp['new_deadline'] != null)
                            Text('Updated deadline: ${comp['new_deadline']}'),
                          Text('Detected: ${comp['detected_at']}'),
                        ],
                      ),
                    ),
                  )
                else
                  EmptyStateView(
                    icon: Icons.history_rounded,
                    title: s.get('compareVersions'),
                    message: 'Only one version recorded so far.',
                  ),
                const SizedBox(height: 16),
                ...versions.map(
                  (v) => Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: Card(
                      child: ListTile(
                        leading: CircleAvatar(child: Text('v${v['version_number']}')),
                        title: Text((v['title'] ?? '').toString()),
                        subtitle: Text('${v['change_type']} • ${v['detected_at']}'),
                      ),
                    ),
                  ),
                ),
              ],
            ),
    );
  }
}

/// Screen 16: AI Notice Assistant ("Ask about this notice")
class NoticeAssistantScreen extends ConsumerStatefulWidget {
  const NoticeAssistantScreen({super.key, required this.noticeId});

  final String noticeId;

  @override
  ConsumerState<NoticeAssistantScreen> createState() => _NoticeAssistantScreenState();
}

class _NoticeAssistantScreenState extends ConsumerState<NoticeAssistantScreen> {
  final _ctrl = TextEditingController();
  final List<Map<String, dynamic>> _messages = [];
  bool _loading = false;

  static const _quickQuestions = [
    'क्या मैं आवेदन कर सकता हूं?',
    'फीस कितनी है?',
    'आखिरी तारीख क्या है?',
    'कौन-कौन से डॉक्यूमेंट चाहिए?',
    'आवेदन कैसे करना है?',
    'इस नोटिस में क्या बदला है?',
  ];

  Future<void> _ask(String q) async {
    if (q.trim().isEmpty) return;
    setState(() {
      _messages.add({'role': 'user', 'text': q});
      _loading = true;
      _ctrl.clear();
    });
    try {
      final lang = ref.read(prefsProvider).language;
      final res = await ref.read(apiClientProvider).postJson(
        '/ai/notices/${widget.noticeId}/ask',
        body: {'question': q, 'language': lang},
        includeAuth: false,
      );
      final data = res['data'] as Map<String, dynamic>;
      final ans = (data['answer'] ?? '').toString();
      setState(() => _messages.add({'role': 'bot', 'text': ans, 'found': data['found_in_notice']}));
      ref.read(voiceServiceProvider).speak(ans, locale: ref.read(stringsProvider).ttsLocale());
    } catch (e) {
      setState(() => _messages.add({'role': 'bot', 'text': e.toString()}));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(s.get('askAboutNotice'))),
      body: Column(
        children: [
          SizedBox(
            height: 52,
            child: ListView.separated(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              scrollDirection: Axis.horizontal,
              itemCount: _quickQuestions.length,
              separatorBuilder: (_, __) => const SizedBox(width: 8),
              itemBuilder: (_, i) => ActionChip(
                label: Text(_quickQuestions[i]),
                onPressed: () => _ask(_quickQuestions[i]),
              ),
            ),
          ),
          Expanded(
            child: ListView.builder(
              padding: const EdgeInsets.all(16),
              itemCount: _messages.length,
              itemBuilder: (context, i) {
                final m = _messages[i];
                final isUser = m['role'] == 'user';
                return Align(
                  alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
                  child: Container(
                    margin: const EdgeInsets.only(bottom: 10),
                    padding: const EdgeInsets.all(14),
                    constraints: const BoxConstraints(maxWidth: 320),
                    decoration: BoxDecoration(
                      color: isUser ? AppTheme.primaryBlue : Colors.white,
                      borderRadius: BorderRadius.circular(16),
                      border: isUser ? null : Border.all(color: const Color(0xFFE1E8F0)),
                    ),
                    child: Text(
                      (m['text'] ?? '').toString(),
                      style: TextStyle(color: isUser ? Colors.white : null, fontSize: 15),
                    ),
                  ),
                );
              },
            ),
          ),
          if (_loading) const LinearProgressIndicator(),
          SafeArea(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _ctrl,
                      onSubmitted: _ask,
                      decoration: InputDecoration(hintText: s.get('askAboutNotice')),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton.filled(
                    onPressed: () => _ask(_ctrl.text),
                    icon: const Icon(Icons.send_rounded),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
