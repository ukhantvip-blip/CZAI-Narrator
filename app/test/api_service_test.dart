import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import '../lib/services/api_service.dart';

void main() {
  group('ApiService', () {
    late Directory tempDirectory;

    setUp(() async {
      tempDirectory = await Directory.systemTemp.createTemp('czai_api_test_');
    });

    tearDown(() async {
      if (await tempDirectory.exists()) {
        await tempDirectory.delete(recursive: true);
      }
    });

    test('uploadVideo sends multipart video and returns job_id', () async {
      final video = File('${tempDirectory.path}/sample.mp4');
      await video.writeAsBytes([0, 1, 2, 3]);
      final client = MockClient((request) async {
        expect(request.method, 'POST');
        expect(request.url.path, '/api/recap');
        expect(request.headers['content-type'], startsWith('multipart/form-data;'));
        expect(request.bodyBytes, isNotEmpty);
        return http.Response(jsonEncode({'job_id': 'job-123', 'status': 'queued'}), 200);
      });
      final service = ApiService(baseUrl: 'http://localhost:8000/', client: client);
      expect(await service.uploadVideo(video), 'job-123');
      client.close();
    });

    test('waitForAwaitingVoices polls queued/processing until speakers are ready', () async {
      var calls = 0;
      final client = MockClient((request) async {
        calls++;
        expect(request.url.path, '/api/recap/job-123');
        final status = calls == 1 ? 'processing' : 'awaiting_voices';
        return http.Response(jsonEncode({'status': status}), 200);
      });
      final service = ApiService(
        client: client,
        pollInterval: Duration.zero,
        maxPollAttempts: 3,
      );
      final result = await service.waitForAwaitingVoices('job-123');
      expect(result['status'], 'awaiting_voices');
      expect(calls, 2);
      client.close();
    });

    test('getSpeakers decodes suggested voice and gender', () async {
      final client = MockClient((request) async {
        expect(request.method, 'GET');
        expect(request.url.path, '/api/recap/job-123/speakers');
        return http.Response(jsonEncode({
          'speakers': [
            {'speaker': 'Narrator', 'gender': 'm', 'voice': 'Ko Banyar', 'speed': 1.0}
          ]
        }), 200);
      });
      final service = ApiService(client: client);
      final speakers = await service.getSpeakers('job-123');
      expect(speakers.single['speaker'], 'Narrator');
      expect(speakers.single['voice'], 'Ko Banyar');
      client.close();
    });

    test('submitVoices sends confirmed assignments as JSON', () async {
      final client = MockClient((request) async {
        expect(request.method, 'POST');
        expect(request.url.path, '/api/recap/job-123/voices');
        expect(jsonDecode(request.body), {
          'Narrator': {'voice': 'Htet Myat', 'speed': 1.1}
        });
        return http.Response(jsonEncode({'job_id': 'job-123', 'status': 'processing'}), 200);
      });
      final service = ApiService(client: client);
      await service.submitVoices('job-123', {
        'Narrator': {'voice': 'Htet Myat', 'speed': 1.1}
      });
      client.close();
    });

    test('pollJob repeats until done and returns final job map', () async {
      var calls = 0;
      final client = MockClient((request) async {
        calls++;
        expect(request.method, 'GET');
        expect(request.url.path, '/api/recap/job-123');
        return http.Response(jsonEncode({
          'status': calls == 1 ? 'processing' : 'done',
          'result_url': '/outputs/result.mp4',
        }), 200);
      });
      final service = ApiService(client: client, pollInterval: Duration.zero, maxPollAttempts: 3);
      final result = await service.pollJob('job-123');
      expect(result['status'], 'done');
      expect(calls, 2);
      client.close();
    });

    test('pollJob returns final error job map', () async {
      final client = MockClient((_) async => http.Response(
        jsonEncode({'status': 'error', 'error': 'processing failed'}), 200));
      final service = ApiService(client: client, pollInterval: Duration.zero);
      final result = await service.pollJob('job-123');
      expect(result['status'], 'error');
      expect(result['error'], 'processing failed');
      client.close();
    });

    test('pollJob stops after maximum attempts', () async {
      final client = MockClient((_) async =>
        http.Response(jsonEncode({'status': 'processing'}), 200));
      final service = ApiService(client: client, pollInterval: Duration.zero, maxPollAttempts: 2);
      await expectLater(service.pollJob('job-123'), throwsA(isA<TimeoutException>()));
      client.close();
    });

    test('downloadResult saves bytes to local path', () async {
      final client = MockClient((_) async => http.Response.bytes([4, 5, 6], 200));
      final service = ApiService(baseUrl: 'http://localhost:8000', client: client);
      final path = '${tempDirectory.path}/nested/result.mp4';
      final result = await service.downloadResult('/outputs/result.mp4', path);
      expect(await result.exists(), isTrue);
      expect(await result.readAsBytes(), [4, 5, 6]);
      client.close();
    });

    test('downloadResult throws on HTTP failure', () async {
      final client = MockClient((_) async => http.Response('not found', 404));
      final service = ApiService(client: client);
      await expectLater(
        service.downloadResult('http://localhost:8000/outputs/missing.mp4',
          '${tempDirectory.path}/missing.mp4'),
        throwsA(isA<ApiServiceException>()),
      );
      client.close();
    });
  });
}
