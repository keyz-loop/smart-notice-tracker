class CategoryItem {
  const CategoryItem({
    required this.id,
    required this.labelEn,
    required this.labelHi,
    required this.labelBho,
    required this.icon,
  });

  final String id;
  final String labelEn;
  final String labelHi;
  final String labelBho;
  final String icon;

  String labelFor(String lang) => switch (lang) {
        'en' => labelEn,
        'bho' => labelBho,
        _ => labelHi,
      };

  factory CategoryItem.fromJson(Map<String, dynamic> j) => CategoryItem(
        id: j['id'] as String,
        labelEn: j['label_en'] as String,
        labelHi: j['label_hi'] as String,
        labelBho: j['label_bho'] as String,
        icon: (j['icon'] as String?) ?? 'article',
      );
}

class PublicSourceModel {
  const PublicSourceModel({
    required this.id,
    required this.url,
    required this.name,
    this.nameHi,
    this.description,
    required this.category,
    required this.country,
    this.state,
    this.district,
    this.institution,
    required this.sourceType,
    required this.isCatalogVerified,
    required this.lastStatus,
    this.lastErrorMessage,
    this.detectedNoticesCount = 0,
  });

  final String id;
  final String url;
  final String name;
  final String? nameHi;
  final String? description;
  final String category;
  final String country;
  final String? state;
  final String? district;
  final String? institution;
  final String sourceType;
  final bool isCatalogVerified;
  final String lastStatus;
  final String? lastErrorMessage;
  final int detectedNoticesCount;

  String displayName(String lang) =>
      (lang != 'en' && nameHi != null && nameHi!.isNotEmpty) ? nameHi! : name;

  factory PublicSourceModel.fromJson(Map<String, dynamic> j) => PublicSourceModel(
        id: j['id'] as String,
        url: j['url'] as String,
        name: j['name'] as String,
        nameHi: j['name_hi'] as String?,
        description: j['description'] as String?,
        category: j['category'] as String,
        country: (j['country'] as String?) ?? 'India',
        state: j['state'] as String?,
        district: j['district'] as String?,
        institution: j['institution'] as String?,
        sourceType: (j['source_type'] as String?) ?? 'html',
        isCatalogVerified: (j['is_catalog_verified'] as bool?) ?? false,
        lastStatus: (j['last_status'] as String?) ?? 'waiting_for_next_check',
        lastErrorMessage: j['last_error_message'] as String?,
        detectedNoticesCount: (j['detected_notices_count'] as int?) ?? 0,
      );
}

class TrackerModel {
  const TrackerModel({
    required this.id,
    required this.sourceId,
    required this.name,
    required this.sourceName,
    required this.sourceUrl,
    required this.category,
    required this.keywords,
    required this.updateTypes,
    required this.checkIntervalMinutes,
    required this.notificationPreference,
    required this.isPaused,
    required this.statusCode,
    required this.statusLabelHi,
    required this.statusLabelEn,
    required this.statusLabelBho,
    this.lastSuccessfulCheckAt,
    this.lastAttemptedCheckAt,
    this.nextCheckAt,
    required this.detectedNoticesCount,
    this.recentError,
    required this.shareCode,
    required this.createdVia,
  });

  final String id;
  final String sourceId;
  final String name;
  final String sourceName;
  final String sourceUrl;
  final String category;
  final List<String> keywords;
  final List<String> updateTypes;
  final int checkIntervalMinutes;
  final String notificationPreference;
  final bool isPaused;
  final String statusCode;
  final String statusLabelHi;
  final String statusLabelEn;
  final String statusLabelBho;
  final String? lastSuccessfulCheckAt;
  final String? lastAttemptedCheckAt;
  final String? nextCheckAt;
  final int detectedNoticesCount;
  final String? recentError;
  final String shareCode;
  final String createdVia;

  String statusLabel(String lang) => switch (lang) {
        'en' => statusLabelEn,
        'bho' => statusLabelBho,
        _ => statusLabelHi,
      };

  factory TrackerModel.fromJson(Map<String, dynamic> j) => TrackerModel(
        id: j['id'] as String,
        sourceId: j['source_id'] as String,
        name: j['name'] as String,
        sourceName: j['source_name'] as String,
        sourceUrl: j['source_url'] as String,
        category: j['category'] as String,
        keywords: (j['keywords'] as List<dynamic>? ?? []).cast<String>(),
        updateTypes: (j['update_types'] as List<dynamic>? ?? []).cast<String>(),
        checkIntervalMinutes: (j['check_interval_minutes'] as int?) ?? 120,
        notificationPreference: (j['notification_preference'] as String?) ?? 'all',
        isPaused: (j['is_paused'] as bool?) ?? false,
        statusCode: (j['status_code'] as String?) ?? 'active',
        statusLabelHi: (j['status_label_hi'] as String?) ?? 'चालू है',
        statusLabelEn: (j['status_label_en'] as String?) ?? 'Active',
        statusLabelBho: (j['status_label_bho'] as String?) ?? 'चालू बा',
        lastSuccessfulCheckAt: j['last_successful_check_at'] as String?,
        lastAttemptedCheckAt: j['last_attempted_check_at'] as String?,
        nextCheckAt: j['next_check_at'] as String?,
        detectedNoticesCount: (j['detected_notices_count'] as int?) ?? 0,
        recentError: j['recent_error'] as String?,
        shareCode: (j['share_code'] as String?) ?? '',
        createdVia: (j['created_via'] as String?) ?? 'catalog',
      );
}

class NoticeModel {
  const NoticeModel({
    required this.id,
    required this.sourceId,
    required this.sourceName,
    required this.title,
    required this.url,
    required this.category,
    this.organization,
    this.publicationDate,
    this.applicationDeadline,
    this.examDate,
    required this.detectedAt,
    this.currentVersion = 1,
    this.hasChanges = false,
    this.changeSummary,
    this.isSaved = false,
    this.hasOcrUncertainty = false,
    this.confidenceLevel = 'confirmed',
    this.documentCount = 0,
    this.matchLabelHi = '',
    this.matchLabelEn = '',
    this.matchLabelBho = '',
    this.matchCode = 'verify_eligibility',
  });

  final String id;
  final String sourceId;
  final String sourceName;
  final String title;
  final String url;
  final String category;
  final String? organization;
  final String? publicationDate;
  final String? applicationDeadline;
  final String? examDate;
  final String detectedAt;
  final int currentVersion;
  final bool hasChanges;
  final String? changeSummary;
  final bool isSaved;
  final bool hasOcrUncertainty;
  final String confidenceLevel;
  final int documentCount;
  final String matchLabelHi;
  final String matchLabelEn;
  final String matchLabelBho;
  final String matchCode;

  String matchLabel(String lang) => switch (lang) {
        'en' => matchLabelEn,
        'bho' => matchLabelBho,
        _ => matchLabelHi,
      };

  factory NoticeModel.fromJson(Map<String, dynamic> j) {
    final m = (j['match'] as Map<String, dynamic>?) ?? const {};
    return NoticeModel(
      id: j['id'] as String,
      sourceId: j['source_id'] as String,
      sourceName: (j['source_name'] as String?) ?? '',
      title: j['title'] as String,
      url: j['url'] as String,
      category: (j['category'] as String?) ?? 'government_jobs',
      organization: j['organization'] as String?,
      publicationDate: j['publication_date'] as String?,
      applicationDeadline: j['application_deadline'] as String?,
      examDate: j['exam_date'] as String?,
      detectedAt: (j['detected_at'] as String?) ?? '',
      currentVersion: (j['current_version'] as int?) ?? 1,
      hasChanges: (j['has_changes'] as bool?) ?? false,
      changeSummary: j['change_summary'] as String?,
      isSaved: (j['is_saved'] as bool?) ?? false,
      hasOcrUncertainty: (j['has_ocr_uncertainty'] as bool?) ?? false,
      confidenceLevel: (j['confidence_level'] as String?) ?? 'confirmed',
      documentCount: (j['document_count'] as int?) ?? 0,
      matchLabelHi: (m['label_hi'] as String?) ?? '',
      matchLabelEn: (m['label_en'] as String?) ?? '',
      matchLabelBho: (m['label_bho'] as String?) ?? '',
      matchCode: (m['code'] as String?) ?? 'verify_eligibility',
    );
  }
}

class ReminderModel {
  const ReminderModel({
    required this.id,
    this.noticeId,
    required this.title,
    required this.eventType,
    required this.eventDate,
    required this.offsetDays,
    required this.isUserConfirmed,
    required this.isCompleted,
    this.notes,
    this.sourceUrl,
  });

  final String id;
  final String? noticeId;
  final String title;
  final String eventType;
  final String eventDate;
  final List<int> offsetDays;
  final bool isUserConfirmed;
  final bool isCompleted;
  final String? notes;
  final String? sourceUrl;

  factory ReminderModel.fromJson(Map<String, dynamic> j) => ReminderModel(
        id: j['id'] as String,
        noticeId: j['notice_id'] as String?,
        title: j['title'] as String,
        eventType: (j['event_type'] as String?) ?? 'application_deadline',
        eventDate: j['event_date'] as String,
        offsetDays: (j['offset_days'] as List<dynamic>? ?? [7, 3, 1, 0])
            .map((e) => (e as num).toInt())
            .toList(),
        isUserConfirmed: (j['is_user_confirmed'] as bool?) ?? false,
        isCompleted: (j['is_completed'] as bool?) ?? false,
        notes: j['notes'] as String?,
        sourceUrl: j['source_url'] as String?,
      );
}

class UserPrefsModel {
  const UserPrefsModel({
    this.language = 'hi',
    this.onboardingCompleted = false,
    this.guidedMode = false,
    this.themeMode = 'system',
    this.reducedMotion = false,
    this.notificationMode = 'all',
    this.quietHoursEnabled = false,
    this.quietHoursStart = '22:00',
    this.quietHoursEnd = '07:00',
    this.deadlineRemindersEnabled = true,
    this.soundEnabled = true,
    this.vibrationEnabled = true,
    this.lowDataMode = false,
    this.downloadPdfWifiOnly = true,
    this.matchingEnabled = true,
    this.state,
    this.district,
    this.educationLevel,
    this.preferredCategories = const [],
    this.keywords = const [],
    this.ageRange,
  });

  final String language;
  final bool onboardingCompleted;
  final bool guidedMode;
  final String themeMode;
  final bool reducedMotion;
  final String notificationMode;
  final bool quietHoursEnabled;
  final String quietHoursStart;
  final String quietHoursEnd;
  final bool deadlineRemindersEnabled;
  final bool soundEnabled;
  final bool vibrationEnabled;
  final bool lowDataMode;
  final bool downloadPdfWifiOnly;
  final bool matchingEnabled;
  final String? state;
  final String? district;
  final String? educationLevel;
  final List<String> preferredCategories;
  final List<String> keywords;
  final String? ageRange;

  UserPrefsModel copyWith({
    String? language,
    bool? onboardingCompleted,
    bool? guidedMode,
    String? themeMode,
    bool? reducedMotion,
    String? notificationMode,
    bool? quietHoursEnabled,
    bool? deadlineRemindersEnabled,
    bool? soundEnabled,
    bool? vibrationEnabled,
    bool? lowDataMode,
    bool? downloadPdfWifiOnly,
    bool? matchingEnabled,
    String? state,
    String? district,
    String? educationLevel,
    List<String>? preferredCategories,
    List<String>? keywords,
    String? ageRange,
  }) =>
      UserPrefsModel(
        language: language ?? this.language,
        onboardingCompleted: onboardingCompleted ?? this.onboardingCompleted,
        guidedMode: guidedMode ?? this.guidedMode,
        themeMode: themeMode ?? this.themeMode,
        reducedMotion: reducedMotion ?? this.reducedMotion,
        notificationMode: notificationMode ?? this.notificationMode,
        quietHoursEnabled: quietHoursEnabled ?? this.quietHoursEnabled,
        quietHoursStart: quietHoursStart,
        quietHoursEnd: quietHoursEnd,
        deadlineRemindersEnabled: deadlineRemindersEnabled ?? this.deadlineRemindersEnabled,
        soundEnabled: soundEnabled ?? this.soundEnabled,
        vibrationEnabled: vibrationEnabled ?? this.vibrationEnabled,
        lowDataMode: lowDataMode ?? this.lowDataMode,
        downloadPdfWifiOnly: downloadPdfWifiOnly ?? this.downloadPdfWifiOnly,
        matchingEnabled: matchingEnabled ?? this.matchingEnabled,
        state: state ?? this.state,
        district: district ?? this.district,
        educationLevel: educationLevel ?? this.educationLevel,
        preferredCategories: preferredCategories ?? this.preferredCategories,
        keywords: keywords ?? this.keywords,
        ageRange: ageRange ?? this.ageRange,
      );

  factory UserPrefsModel.fromJson(Map<String, dynamic> j) => UserPrefsModel(
        language: (j['language'] as String?) ?? 'hi',
        onboardingCompleted: (j['onboarding_completed'] as bool?) ?? false,
        guidedMode: (j['guided_mode'] as bool?) ?? false,
        themeMode: (j['theme_mode'] as String?) ?? 'system',
        reducedMotion: (j['reduced_motion'] as bool?) ?? false,
        notificationMode: (j['notification_mode'] as String?) ?? 'all',
        quietHoursEnabled: (j['quiet_hours_enabled'] as bool?) ?? false,
        quietHoursStart: (j['quiet_hours_start'] as String?) ?? '22:00',
        quietHoursEnd: (j['quiet_hours_end'] as String?) ?? '07:00',
        deadlineRemindersEnabled: (j['deadline_reminders_enabled'] as bool?) ?? true,
        soundEnabled: (j['sound_enabled'] as bool?) ?? true,
        vibrationEnabled: (j['vibration_enabled'] as bool?) ?? true,
        lowDataMode: (j['low_data_mode'] as bool?) ?? false,
        downloadPdfWifiOnly: (j['download_pdf_wifi_only'] as bool?) ?? true,
        matchingEnabled: (j['matching_enabled'] as bool?) ?? true,
        state: j['state'] as String?,
        district: j['district'] as String?,
        educationLevel: j['education_level'] as String?,
        preferredCategories: (j['preferred_categories'] as List<dynamic>? ?? []).cast<String>(),
        keywords: (j['keywords'] as List<dynamic>? ?? []).cast<String>(),
        ageRange: j['age_range'] as String?,
      );
}
