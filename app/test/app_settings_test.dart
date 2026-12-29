import 'package:flutter_test/flutter_test.dart';

import '../lib/services/app_settings.dart';

void main() {
  group('AppSettings', () {
    test('saves a normalized backend base URL in memory', () {
      AppSettings.saveBackendBaseUrl('http://localhost:8000///');
      expect(AppSettings.backendBaseUrl, 'http://localhost:8000');
    });

    test('rejects an invalid backend URL', () {
      expect(
        () => AppSettings.saveBackendBaseUrl('not-a-url'),
        throwsArgumentError,
      );
    });
  });
}
