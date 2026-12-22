/// Environment-driven mobile app configuration.
/// Override via:
///   flutter build apk --dart-define=API_BASE_URL=https://your-api.example.com/api/v1
class AppConfig {
  const AppConfig._();

  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000/api/v1',
  );

  static const String websiteBaseUrl = String.fromEnvironment(
    'WEBSITE_BASE_URL',
    defaultValue: 'http://localhost:5174',
  );

  static const String appVersion = '1.0.0';
}
