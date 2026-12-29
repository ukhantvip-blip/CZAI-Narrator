import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

/// HTTP client for CZAI recap jobs.
///
/// No requests are made until one of the methods is explicitly called.
class ApiService {
  ApiService({
    String baseUrl = defaultBaseUrl,
    http.Client? client,
    this.pollInterval = const Duration(seconds: 2),
    this.maxPollAttempts = 150,
    this.requestTimeout = const Duration(seconds: 30),
  })  : baseUrl = _normalizeBaseUrl(baseUrl),
        _client = client ?? http.Client();

  static const String defaultBaseUrl = 'http://10.0.2.2:8000';

  final String baseUrl;
  final http.Client _client;
  final Duration pollInterval;
  final int maxPollAttempts;
  final Duration requestTimeout;

  static String _normalizeBaseUrl(String value) {
    final trimmed = value.trim();
    if (trimmed.isEmpty) {
      throw ArgumentError.value(value, 'baseUrl', 'Base URL cannot be empty.');
    }
    return trimmed.replaceFirst(RegExp(r'/+$'), '');
  }

  Uri _endpoint(String path) => Uri.parse('$baseUrl$path');

  /// Uploads a local video and returns the queued recap job ID.
  Future<String> uploadVideo(File file) async {
    if (!await file.exists()) {
      throw ApiServiceException('Video file does not exist: ${file.path}');
    }

    final request = http.MultipartRequest('POST', _endpoint('/api/recap'))
      ..files.add(await http.MultipartFile.fromPath('video', file.path));

    try {
      final streamed = await _client.send(request).timeout(requestTimeout);
      final response = await http.Response.fromStream(streamed)
          .timeout(requestTimeout);
      if (response.statusCode != 200) {
        throw ApiServiceException(
          'Video upload failed (HTTP ${response.statusCode}): '
          '${_responseMessage(response.body)}',
          statusCode: response.statusCode,
        );
      }

      final Map<String, dynamic> data = _decodeObject(response.body);
      final jobId = data['job_id'];
      if (jobId is! String || jobId.isEmpty) {
        throw const ApiServiceException(
          'Video upload response did not contain a valid job_id.',
        );
      }
      return jobId;
    } on ApiServiceException {
      rethrow;
    } on Exception catch (error) {
      throw ApiServiceException('Video upload request failed: $error');
    }
  }

  /// Polls until the job is done or errored, with a bounded number of attempts.
  Future<Map<String, dynamic>> pollJob(String jobId) async {
    if (jobId.trim().isEmpty) {
      throw ArgumentError.value(jobId, 'jobId', 'Job ID cannot be empty.');
    }
    if (maxPollAttempts < 1) {
      throw ArgumentError.value(
        maxPollAttempts,
        'maxPollAttempts',
        'Must be at least 1.',
      );
    }

    for (var attempt = 0; attempt < maxPollAttempts; attempt++) {
      if (attempt > 0 && pollInterval > Duration.zero) {
        await Future<void>.delayed(pollInterval);
      }

      try {
        final response = await _client
            .get(_endpoint('/api/recap/${Uri.encodeComponent(jobId)}'))
            .timeout(requestTimeout);
        if (response.statusCode != 200) {
          throw ApiServiceException(
            'Job status request failed (HTTP ${response.statusCode}): '
            '${_responseMessage(response.body)}',
            statusCode: response.statusCode,
          );
        }

        final data = _decodeObject(response.body);
        final status = data['status'];
        if (status == 'done' || status == 'error') {
          return data;
        }
      } on ApiServiceException {
        rethrow;
      } on Exception catch (error) {
        throw ApiServiceException('Job polling failed: $error');
      }
    }

    throw TimeoutException(
      'Recap job $jobId did not finish after $maxPollAttempts attempts.',
    );
  }

  /// Downloads a result video to [savePath] and returns the saved file.
  ///
  /// [url] may be an absolute URL or a path relative to [baseUrl].
  Future<File> downloadResult(String url, String savePath) async {
    if (url.trim().isEmpty) {
      throw ArgumentError.value(url, 'url', 'Download URL cannot be empty.');
    }

    final uri = Uri.parse(url);
    final downloadUri = uri.hasScheme ? uri : Uri.parse(baseUrl).resolve(url);
    File? output;
    try {
      final response =
          await _client.get(downloadUri).timeout(requestTimeout);
      if (response.statusCode != 200) {
        throw ApiServiceException(
          'Video download failed (HTTP ${response.statusCode}): '
          '${_responseMessage(response.body)}',
          statusCode: response.statusCode,
        );
      }

      output = File(savePath);
      await output.parent.create(recursive: true);
      await output.writeAsBytes(response.bodyBytes, flush: true);
      return output;
    } on ApiServiceException {
      if (output != null && await output.exists()) {
        await output.delete();
      }
      rethrow;
    } on Exception catch (error) {
      if (output != null && await output.exists()) {
        await output.delete();
      }
      throw ApiServiceException('Video download failed: $error');
    }
  }

  static Map<String, dynamic> _decodeObject(String body) {
    try {
      final decoded = jsonDecode(body);
      if (decoded is Map<String, dynamic>) return decoded;
      throw const ApiServiceException('Server response must be a JSON object.');
    } on FormatException {
      throw const ApiServiceException('Server returned invalid JSON.');
    }
  }

  static String _responseMessage(String body) {
    if (body.isEmpty) return 'No error details provided.';
    try {
      final decoded = jsonDecode(body);
      if (decoded is Map && decoded['detail'] != null) {
        return decoded['detail'].toString();
      }
    } on FormatException {
      // Use the plain response body below.
    }
    return body;
  }
}

class ApiServiceException implements Exception {
  const ApiServiceException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}
