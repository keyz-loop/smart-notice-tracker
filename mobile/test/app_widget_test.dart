import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:smart_notice_tracker/core/models/models.dart';
import 'package:smart_notice_tracker/core/theme/app_theme.dart';
import 'package:smart_notice_tracker/features/onboarding/onboarding_screens.dart';
import 'package:smart_notice_tracker/l10n/app_localizations.dart';
import 'package:smart_notice_tracker/shared/widgets.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  test('AppStrings provides Hindi, English, and Bhojpuri translations', () {
    expect(AppStrings('hi').get('statusActive'), 'चालू है');
    expect(AppStrings('hi').get('statusPaused'), 'रुका हुआ');
    expect(AppStrings('hi').get('statusNew'), 'नई सूचना मिली');
    expect(AppStrings('hi').get('statusFailed'), 'वेबसाइट चेक नहीं हो सकी');
    expect(AppStrings('hi').get('statusRetrying'), 'दोबारा कोशिश होगी');
    expect(AppStrings('en').get('listen'), 'Listen & Understand');
    expect(AppStrings('bho').get('chooseLanguage'), 'आपन भाषा चुनीं');
  });

  test('TrackerModel parses status labels accurately', () {
    final model = TrackerModel.fromJson({
      'id': 't1',
      'source_id': 's1',
      'name': 'BPSC Watch',
      'source_name': 'BPSC Bihar',
      'source_url': 'https://bpsc.bihar.gov.in/',
      'category': 'state_government_recruitment',
      'keywords': ['70th'],
      'update_types': ['new_notice'],
      'check_interval_minutes': 120,
      'notification_preference': 'all',
      'is_paused': false,
      'status_code': 'retrying',
      'status_label_hi': 'दोबारा कोशिश होगी',
      'status_label_en': 'Will retry soon',
      'status_label_bho': 'फेर से कोशिश होई',
      'detected_notices_count': 12,
      'share_code': 'ABC123',
      'created_via': 'catalog',
    });
    expect(model.statusLabel('hi'), 'दोबारा कोशिश होगी');
    expect(model.statusLabel('en'), 'Will retry soon');
  });

  testWidgets('LanguageSelectionScreen displays Hindi, English, Bhojpuri and speaker button',
      (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          theme: AppTheme.light(),
          home: const LanguageSelectionScreen(),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('हिंदी'), findsOneWidget);
    expect(find.text('English'), findsOneWidget);
    expect(find.text('भोजपुरी'), findsOneWidget);
    expect(find.byIcon(Icons.volume_up_rounded), findsWidgets);
  });

  testWidgets('StatusBadge shows both icon and label for accessibility', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: StatusBadge(statusCode: 'check_failed', label: 'वेबसाइट चेक नहीं हो सकी'),
        ),
      ),
    );
    expect(find.byIcon(Icons.error_outline), findsOneWidget);
    expect(find.text('वेबसाइट चेक नहीं हो सकी'), findsOneWidget);
  });

  testWidgets('OfflineBanner and ErrorRetryView expose clear recovery actions', (tester) async {
    var retried = false;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Column(
            children: [
              const OfflineBanner(message: 'Offline mode'),
              Expanded(
                child: ErrorRetryView(
                  title: 'Failed',
                  message: 'Could not reach server',
                  retryLabel: 'Retry now',
                  onRetry: () => retried = true,
                ),
              ),
            ],
          ),
        ),
      ),
    );
    expect(find.text('Offline mode'), findsOneWidget);
    await tester.tap(find.text('Retry now'));
    expect(retried, isTrue);
  });
}
