import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/models/models.dart';
import '../l10n/app_localizations.dart';
import '../services/api_client.dart';
import '../services/local_cache_service.dart';
import '../services/notification_service.dart';
import '../services/voice_service.dart';

final apiClientProvider = Provider<ApiClient>((ref) => ApiClient());
final localCacheProvider = Provider<LocalCacheService>((ref) => LocalCacheService());
final voiceServiceProvider = Provider<VoiceService>((ref) => VoiceService());
final notificationServiceProvider = Provider<NotificationService>((ref) => NotificationService());

class PrefsNotifier extends StateNotifier<UserPrefsModel> {
  PrefsNotifier(this._ref) : super(const UserPrefsModel()) {
    _hydrate();
  }

  final Ref _ref;
  static const _langKey = 'snt_lang';
  static const _onboardKey = 'snt_onboarded';
  static const _guidedKey = 'snt_guided';
  static const _themeKey = 'snt_theme';

  Future<void> _hydrate() async {
    final sp = await SharedPreferences.getInstance();
    state = state.copyWith(
      language: sp.getString(_langKey) ?? 'hi',
      onboardingCompleted: sp.getBool(_onboardKey) ?? false,
      guidedMode: sp.getBool(_guidedKey) ?? false,
      themeMode: sp.getString(_themeKey) ?? 'system',
    );
  }

  Future<void> ensureRegistered() async {
    final api = _ref.read(apiClientProvider);
    final existing = await api.getToken();
    if (existing != null && existing.isNotEmpty) return;
    try {
      final res = await api.postJson(
        '/installations/register',
        body: {'device_platform': 'android', 'app_version': '1.0.0', 'language': state.language},
        includeAuth: false,
      );
      final data = res['data'] as Map<String, dynamic>;
      await api.saveSession(data['installation_id'] as String, data['install_token'] as String);
    } catch (_) {
      // Offline on first open: keep working locally and retry registration when online
    }
  }

  Future<void> setLanguage(String code) async {
    final sp = await SharedPreferences.getInstance();
    await sp.setString(_langKey, code);
    state = state.copyWith(language: code);
    try {
      await _ref.read(apiClientProvider).patchJson('/installations/preferences', {'language': code});
    } catch (_) {}
  }

  Future<void> completeOnboarding(List<String> categories) async {
    final sp = await SharedPreferences.getInstance();
    await sp.setBool(_onboardKey, true);
    state = state.copyWith(onboardingCompleted: true, preferredCategories: categories);
    try {
      await _ref.read(apiClientProvider).patchJson('/installations/preferences', {
        'onboarding_completed': true,
        'preferred_categories': categories,
      });
    } catch (_) {}
  }

  Future<void> updatePrefs(Map<String, dynamic> patch, UserPrefsModel nextState) async {
    final sp = await SharedPreferences.getInstance();
    await sp.setBool(_guidedKey, nextState.guidedMode);
    await sp.setString(_themeKey, nextState.themeMode);
    state = nextState;
    try {
      await _ref.read(apiClientProvider).patchJson('/installations/preferences', patch);
    } catch (_) {}
  }
}

final prefsProvider = StateNotifierProvider<PrefsNotifier, UserPrefsModel>(
  (ref) => PrefsNotifier(ref),
);

final stringsProvider = Provider<AppStrings>(
  (ref) => AppStrings(ref.watch(prefsProvider).language),
);

final categoriesProvider = FutureProvider<List<CategoryItem>>((ref) async {
  try {
    final res = await ref.read(apiClientProvider).getJson('/sources/categories');
    return (res['data'] as List<dynamic>)
        .map((e) => CategoryItem.fromJson(e as Map<String, dynamic>))
        .toList();
  } catch (_) {
    return const [
      CategoryItem(id: 'government_jobs', labelEn: 'Government Jobs', labelHi: 'सरकारी नौकरी', labelBho: 'सरकारी नौकरी', icon: 'work'),
      CategoryItem(id: 'railway_recruitment', labelEn: 'Railway Recruitment', labelHi: 'रेलवे भर्ती', labelBho: 'रेलवे भर्ती', icon: 'train'),
      CategoryItem(id: 'banking_recruitment', labelEn: 'Banking Recruitment', labelHi: 'बैंकिंग भर्ती', labelBho: 'बैंक भर्ती', icon: 'account_balance'),
      CategoryItem(id: 'ssc_examinations', labelEn: 'SSC Examinations', labelHi: 'SSC परीक्षा', labelBho: 'SSC परीक्षा', icon: 'assignment'),
      CategoryItem(id: 'state_government_recruitment', labelEn: 'State Govt Jobs', labelHi: 'राज्य सरकारी भर्ती', labelBho: 'राज्य सरकारी भर्ती', icon: 'location_city'),
      CategoryItem(id: 'university_results', labelEn: 'University Results', labelHi: 'यूनिवर्सिटी रिजल्ट', labelBho: 'रिजल्ट', icon: 'school'),
      CategoryItem(id: 'admit_cards', labelEn: 'Admit Cards', labelHi: 'प्रवेश पत्र', labelBho: 'एडमिट कार्ड', icon: 'badge'),
      CategoryItem(id: 'examination_schedules', labelEn: 'Exam Schedules', labelHi: 'परीक्षा समय सारणी', labelBho: 'परीक्षा तारीख', icon: 'event'),
      CategoryItem(id: 'scholarships', labelEn: 'Scholarships', labelHi: 'छात्रवृत्ति', labelBho: 'स्कॉलरशिप', icon: 'volunteer_activism'),
      CategoryItem(id: 'college_notices', labelEn: 'College Notices', labelHi: 'कॉलेज सूचना', labelBho: 'कॉलेज सूचना', icon: 'menu_book'),
      CategoryItem(id: 'internships', labelEn: 'Internships', labelHi: 'इंटर्नशिप', labelBho: 'इंटर्नशिप', icon: 'laptop_mac'),
      CategoryItem(id: 'government_schemes', labelEn: 'Government Schemes', labelHi: 'सरकारी योजना', labelBho: 'सरकारी योजना', icon: 'policy'),
      CategoryItem(id: 'public_tenders', labelEn: 'Public Tenders', labelHi: 'सरकारी निविदा', labelBho: 'टेंडर', icon: 'gavel'),
    ];
  }
});

final offlineModeProvider = StateProvider<bool>((ref) => false);

final trackersProvider = FutureProvider<List<TrackerModel>>((ref) async {
  final api = ref.read(apiClientProvider);
  final cache = ref.read(localCacheProvider);
  try {
    final res = await api.getJson('/trackers');
    final list = (res['data'] as List<dynamic>).cast<Map<String, dynamic>>();
    ref.read(offlineModeProvider.notifier).state = false;
    await cache.cacheTrackers(list);
    return list.map(TrackerModel.fromJson).toList();
  } catch (_) {
    ref.read(offlineModeProvider.notifier).state = true;
    final cached = await cache.getCachedTrackers();
    return cached.map(TrackerModel.fromJson).toList();
  }
});

final noticesProvider = FutureProvider.family<List<NoticeModel>, String>((ref, filter) async {
  final api = ref.read(apiClientProvider);
  final cache = ref.read(localCacheProvider);
  try {
    final query = <String, String>{'page_size': '40'};
    if (filter == 'saved') query['only_saved'] = 'true';
    if (filter == 'tracked') query['only_tracked'] = 'true';
    if (filter.startsWith('cat:')) query['category'] = filter.substring(4);
    final res = await api.getJson('/notices', query: query);
    final items = (res['items'] as List<dynamic>).cast<Map<String, dynamic>>();
    ref.read(offlineModeProvider.notifier).state = false;
    await cache.cacheNotices(items);
    return items.map(NoticeModel.fromJson).toList();
  } catch (_) {
    ref.read(offlineModeProvider.notifier).state = true;
    final cached = await cache.getCachedNotices(onlySaved: filter == 'saved');
    return cached.map(NoticeModel.fromJson).toList();
  }
});

final remindersProvider = FutureProvider<List<ReminderModel>>((ref) async {
  try {
    final res = await ref.read(apiClientProvider).getJson('/reminders');
    return (res['data'] as List<dynamic>)
        .map((e) => ReminderModel.fromJson(e as Map<String, dynamic>))
        .toList();
  } catch (_) {
    return const [];
  }
});
