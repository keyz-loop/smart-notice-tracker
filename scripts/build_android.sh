#!/usr/bin/env bash
set -euo pipefail

# Build Android APK and Google Play AAB locally once Flutter & Android SDK are installed.
API_BASE_URL="${API_BASE_URL:-https://api.example.com/api/v1}"
WEBSITE_BASE_URL="${WEBSITE_BASE_URL:-https://smartnoticetracker.example.com}"

if ! command -v flutter >/dev/null 2>&1; then
  echo "ERROR: Flutter SDK not found on PATH." >&2
  echo "Install Flutter + Android SDK, or run .github/workflows/flutter-android-ci.yml on GitHub." >&2
  exit 1
fi

cd "$(dirname "$0")/../mobile"
flutter pub get
flutter analyze
flutter test
flutter build apk --release \
  --dart-define="API_BASE_URL=${API_BASE_URL}" \
  --dart-define="WEBSITE_BASE_URL=${WEBSITE_BASE_URL}"
flutter build appbundle --release \
  --dart-define="API_BASE_URL=${API_BASE_URL}" \
  --dart-define="WEBSITE_BASE_URL=${WEBSITE_BASE_URL}"

echo "APK: mobile/build/app/outputs/flutter-apk/app-release.apk"
echo "AAB: mobile/build/app/outputs/bundle/release/app-release.aab"
