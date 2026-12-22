import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../l10n/app_localizations.dart';
import '../../services/providers.dart';
import '../../shared/widgets.dart';

/// Screen 1: Splash Screen
class SplashScreen extends ConsumerStatefulWidget {
  const SplashScreen({super.key});

  @override
  ConsumerState<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends ConsumerState<SplashScreen> {
  @override
  void initState() {
    super.initState();
    _boot();
  }

  Future<void> _boot() async {
    await ref.read(prefsProvider.notifier).ensureRegistered();
    await ref.read(notificationServiceProvider).initLocal();
    await Future<void>.delayed(const Duration(milliseconds: 600));
    if (!mounted) return;
    final done = ref.read(prefsProvider).onboardingCompleted;
    context.go(done ? '/home' : '/language');
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    return Scaffold(
      backgroundColor: AppTheme.primaryBlue,
      body: SafeArea(
        child: Center(
          child: Padding(
            padding: const EdgeInsets.all(32),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const SmartNoticeLogo(size: 96),
                const SizedBox(height: 24),
                Text(
                  s.get('appName'),
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 28,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 12),
                Text(
                  s.get('tagline'),
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: Colors.white.withValues(alpha: 0.9),
                    fontSize: 15,
                  ),
                ),
                const SizedBox(height: 36),
                const CircularProgressIndicator(color: AppTheme.secondaryTeal),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Screen 2: Language Selection (Hindi, English, Bhojpuri + Speaker Button)
class LanguageSelectionScreen extends ConsumerWidget {
  const LanguageSelectionScreen({super.key, this.fromSettings = false});

  final bool fromSettings;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final prefs = ref.watch(prefsProvider);
    final s = ref.watch(stringsProvider);
    final voice = ref.read(voiceServiceProvider);

    return Scaffold(
      appBar: AppBar(
        title: Text(s.get('chooseLanguage')),
        actions: [
          SpeakerButton(
            compact: true,
            label: s.get('listen'),
            onPressed: () => voice.speak(
              '${s.get('chooseLanguage')}. ${s.get('languageHint')}',
              locale: s.ttsLocale(),
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Center(child: SmartNoticeLogo(size: 64)),
              const SizedBox(height: 16),
              Text(
                s.get('languageHint'),
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodyLarge,
              ),
              const SizedBox(height: 12),
              Center(
                child: SpeakerButton(
                  label: s.get('listen'),
                  onPressed: () => voice.speak(
                    '${s.get('chooseLanguage')}. ${s.get('languageHint')}',
                    locale: s.ttsLocale(),
                  ),
                ),
              ),
              const SizedBox(height: 24),
              ...AppStrings.supportedLanguages.entries.map((entry) {
                final selected = prefs.language == entry.key;
                return Padding(
                  padding: const EdgeInsets.only(bottom: 14),
                  child: Semantics(
                    button: true,
                    selected: selected,
                    label: entry.value,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(18),
                      onTap: () => ref.read(prefsProvider.notifier).setLanguage(entry.key),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 20),
                        decoration: BoxDecoration(
                          color: selected
                              ? AppTheme.primaryBlue
                              : Theme.of(context).cardTheme.color ?? Colors.white,
                          borderRadius: BorderRadius.circular(18),
                          border: Border.all(
                            color: selected ? AppTheme.primaryBlue : const Color(0xFFCBD5E1),
                            width: 2,
                          ),
                        ),
                        child: Row(
                          children: [
                            Icon(
                              selected ? Icons.check_circle_rounded : Icons.language_rounded,
                              color: selected ? Colors.white : AppTheme.primaryBlue,
                              size: 28,
                            ),
                            const SizedBox(width: 16),
                            Expanded(
                              child: Text(
                                entry.value,
                                style: TextStyle(
                                  fontSize: 22,
                                  fontWeight: FontWeight.w700,
                                  color: selected ? Colors.white : null,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                );
              }),
              const Spacer(),
              FilledButton(
                onPressed: () {
                  if (fromSettings) {
                    context.pop();
                  } else {
                    context.go('/onboarding');
                  }
                },
                child: Text(s.get('continueBtn')),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Screen 3: Onboarding flow (3 steps -> Notification permission -> Choose interests)
class OnboardingFlowScreen extends ConsumerStatefulWidget {
  const OnboardingFlowScreen({super.key});

  @override
  ConsumerState<OnboardingFlowScreen> createState() => _OnboardingFlowScreenState();
}

class _OnboardingFlowScreenState extends ConsumerState<OnboardingFlowScreen> {
  int _step = 0; // 0: Explain 3 steps, 1: Notification permission, 2: Choose interests
  final Set<String> _selectedCategories = {'government_jobs', 'railway_recruitment'};

  void _speakStep(AppStrings s) {
    final voice = ref.read(voiceServiceProvider);
    final text = switch (_step) {
      0 => '${s.get('step1Title')}. ${s.get('step2Title')}. ${s.get('step3Title')}.',
      1 => '${s.get('notifPermTitle')}. ${s.get('notifPermDesc')}',
      _ => '${s.get('chooseInterests')}. ${s.get('interestsHint')}',
    };
    voice.speak(text, locale: s.ttsLocale());
  }

  @override
  Widget build(BuildContext context) {
    final s = ref.watch(stringsProvider);
    final lang = ref.watch(prefsProvider).language;
    final catsAsync = ref.watch(categoriesProvider);

    return Scaffold(
      appBar: AppBar(
        leading: _step > 0
            ? IconButton(
                icon: const Icon(Icons.arrow_back),
                onPressed: () => setState(() => _step -= 1),
              )
            : null,
        title: Text('${_step + 1} / 3'),
        actions: [
          SpeakerButton(compact: true, label: s.get('listen'), onPressed: () => _speakStep(s)),
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: switch (_step) {
            0 => _buildExplain(s),
            1 => _buildNotificationPermission(s),
            _ => _buildInterests(s, lang, catsAsync),
          },
        ),
      ),
    );
  }

  Widget _buildExplain(AppStrings s) {
    final steps = [
      (Icons.touch_app_rounded, s.get('step1Title'), s.get('step1Desc')),
      (Icons.radar_rounded, s.get('step2Title'), s.get('step2Desc')),
      (Icons.notifications_active_rounded, s.get('step3Title'), s.get('step3Desc')),
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Center(
          child: SpeakerButton(label: s.get('listen'), onPressed: () => _speakStep(s)),
        ),
        const SizedBox(height: 16),
        Expanded(
          child: ListView.separated(
            itemCount: steps.length,
            separatorBuilder: (_, __) => const SizedBox(height: 14),
            itemBuilder: (context, i) {
              final item = steps[i];
              return Card(
                child: Padding(
                  padding: const EdgeInsets.all(18),
                  child: Row(
                    children: [
                      CircleAvatar(
                        radius: 28,
                        backgroundColor: AppTheme.secondaryTeal.withValues(alpha: 0.14),
                        child: Icon(item.$1, color: AppTheme.primaryBlue, size: 30),
                      ),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(item.$2, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                            const SizedBox(height: 4),
                            Text(item.$3, style: Theme.of(context).textTheme.bodyMedium),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              );
            },
          ),
        ),
        FilledButton(
          onPressed: () => setState(() => _step = 1),
          child: Text(s.get('continueBtn')),
        ),
      ],
    );
  }

  Widget _buildNotificationPermission(AppStrings s) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Spacer(),
        const Icon(Icons.notifications_active_rounded, size: 84, color: AppTheme.secondaryTeal),
        const SizedBox(height: 20),
        Text(
          s.get('notifPermTitle'),
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 12),
        Text(
          s.get('notifPermDesc'),
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodyLarge,
        ),
        const SizedBox(height: 16),
        Center(child: SpeakerButton(label: s.get('listen'), onPressed: () => _speakStep(s))),
        const Spacer(),
        FilledButton.icon(
          icon: const Icon(Icons.check_rounded),
          label: Text(s.get('allowNotifications')),
          onPressed: () async {
            final ns = ref.read(notificationServiceProvider);
            await ns.requestPermissionOnly();
            final token = await ns.initFcmAndGetToken();
            if (token != null) {
              try {
                await ref.read(apiClientProvider).postJson('/notifications/token', body: {'fcm_token': token});
              } catch (_) {}
            }
            if (mounted) setState(() => _step = 2);
          },
        ),
        const SizedBox(height: 10),
        OutlinedButton(
          onPressed: () => setState(() => _step = 2),
          child: Text(s.get('skipBtn')),
        ),
      ],
    );
  }

  Widget _buildInterests(AppStrings s, String lang, AsyncValue catsAsync) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          s.get('chooseInterests'),
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 6),
        Text(s.get('interestsHint')),
        const SizedBox(height: 12),
        Expanded(
          child: catsAsync.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (_, __) => const SizedBox.shrink(),
            data: (cats) => GridView.builder(
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 12,
                mainAxisSpacing: 12,
                childAspectRatio: 1.45,
              ),
              itemCount: cats.length,
              itemBuilder: (context, i) {
                final c = cats[i];
                final active = _selectedCategories.contains(c.id);
                return InkWell(
                  borderRadius: BorderRadius.circular(16),
                  onTap: () => setState(() {
                    if (active) {
                      _selectedCategories.remove(c.id);
                    } else {
                      _selectedCategories.add(c.id);
                    }
                  }),
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: active ? AppTheme.primaryBlue : Colors.white,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(
                        color: active ? AppTheme.primaryBlue : const Color(0xFFCBD5E1),
                        width: 1.8,
                      ),
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(
                          categoryIcon(c.icon),
                          size: 30,
                          color: active ? Colors.white : AppTheme.primaryBlue,
                        ),
                        const SizedBox(height: 8),
                        Text(
                          c.labelFor(lang),
                          textAlign: TextAlign.center,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            color: active ? Colors.white : AppTheme.primaryBlue,
                            fontWeight: FontWeight.w700,
                            fontSize: 13.5,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
          ),
        ),
        const SizedBox(height: 12),
        FilledButton(
          onPressed: () async {
            await ref.read(prefsProvider.notifier).completeOnboarding(_selectedCategories.toList());
            if (mounted) context.go('/home');
          },
          child: Text(s.get('startTracking')),
        ),
      ],
    );
  }
}
