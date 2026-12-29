/// Lightweight in-memory app settings. Values survive navigation, not app restarts.
class AppSettings {
  AppSettings._();

  static String backendBaseUrl = 'http://10.0.2.2:8000';

  static void saveBackendBaseUrl(String value) {
    final normalized = value.trim().replaceFirst(RegExp(r'/+$'), '');
    if (normalized.isEmpty) {
      throw ArgumentError.value(value, 'value', 'Backend URL cannot be empty.');
    }
    final uri = Uri.tryParse(normalized);
    if (uri == null || !uri.hasScheme || uri.host.isEmpty) {
      throw ArgumentError.value(value, 'value', 'Enter a valid backend URL.');
    }
    backendBaseUrl = normalized;
  }
}
