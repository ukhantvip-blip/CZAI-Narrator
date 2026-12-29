import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import '../lib/services/nara_service.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const channel = MethodChannel(NaraService.channelName);

  group('NaraService', () {
    late Directory tempDirectory;
    late NaraService service;

    setUp(() async {
      tempDirectory = await Directory.systemTemp.createTemp('czai_nara_test_');
      service = NaraService(
        channel: channel,
        documentsDirectoryProvider: () async => tempDirectory,
        downloader: ({
          required Uri url,
          required File destination,
          required void Function(double progress) onProgress,
        }) async {
          // Offline fake downloader: create a small local stand-in file.
          await destination.parent.create(recursive: true);
          await destination.writeAsBytes([1, 2, 3], flush: true);
          onProgress(1.0);
        },
      );
    });

    tearDown(() async {
      channel.setMockMethodCallHandler(null);
      service.dispose();
      if (await tempDirectory.exists()) {
        await tempDirectory.delete(recursive: true);
      }
    });

    test('supported voice list contains the four Nara voices', () {
      expect(
        NaraService.supportedVoices,
        ['Ko Banyar', 'Htet Myat', 'Shoon', 'Thazin'],
      );
    });

    test('synthesize uses MethodChannel and returns a mock WAV path offline',
        () async {
      final calls = <MethodCall>[];
      channel.setMockMethodCallHandler((call) async {
        calls.add(call);
        expect(call.method, NaraService.synthesizeMethod);
        expect(call.arguments['text'], 'မင်္ဂလာပါ');
        expect(call.arguments['voice'], 'Ko Banyar');
        expect(call.arguments['speed'], 1.0);
        expect(call.arguments['modelDir'], isA<String>());
        // Null simulates a platform without the native implementation.
        return null;
      });

      final path = await service.synthesize(
        text: 'မင်္ဂလာပါ',
        voice: 'Ko Banyar',
      );

      expect(calls, hasLength(1));
      expect(path, endsWith('.wav'));
      expect(await File(path).exists(), isTrue);
      expect(service.usedMockFallback, isTrue);
    });

    test('downloadModelsIfNeeded downloads missing files and reports progress',
        () async {
      final progress = <double>[];

      await service.init();
      expect(service.isReady, isFalse);

      await service.downloadModelsIfNeeded(progress.add);

      expect(service.isReady, isTrue);
      expect(progress, isNotEmpty);
      expect(progress.first, 0.0);
      expect(progress.last, 1.0);
      expect(
        await File(service.modelDirectory!.path + '/config.json').exists(),
        isTrue,
      );
      expect(
        await File(service.modelDirectory!.path + '/voices.npz').exists(),
        isTrue,
      );
      expect(
        await File(
          service.modelDirectory!.path + '/models/ko_banyar.onnx',
        ).exists(),
        isTrue,
      );
    });

    test('downloadModelsIfNeeded skips files already present', () async {
      await service.init();
      final progress = <double>[];
      await service.downloadModelsIfNeeded(progress.add);
      progress.clear();

      await service.downloadModelsIfNeeded(progress.add);

      expect(service.isReady, isTrue);
      expect(progress, [1.0]);
    });
  });
}
