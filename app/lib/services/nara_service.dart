import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:path_provider/path_provider.dart';

typedef NaraProgressCallback = void Function(double progress);
typedef NaraDocumentsDirectoryProvider = Future<Directory> Function();
typedef NaraFileDownloader = Future<void> Function({
  required Uri url,
  required File destination,
  required void Function(double progress) onProgress,
});

/// Flutter-side bridge and model-file manager for Nara Mini v1.
///
/// Android ONNX inference is supplied by the native implementation of
/// [channelName]. Until it is installed, synthesize creates a silent WAV
/// fallback so UI flows and tests can run offline.
class NaraService {
  NaraService({
    MethodChannel? channel,
    NaraDocumentsDirectoryProvider? documentsDirectoryProvider,
    NaraFileDownloader? downloader,
  })  : _channel = channel ?? const MethodChannel(channelName),
        _documentsDirectoryProvider =
            documentsDirectoryProvider ?? getApplicationDocumentsDirectory,
        _downloader = downloader ?? _downloadFile;

  static const String channelName = 'com.czai/nara_tts';
  static const String synthesizeMethod = 'synthesize';

  static const List<String> supportedVoices = [
    'Ko Banyar',
    'Htet Myat',
    'Shoon',
    'Thazin',
  ];

  // Placeholder URLs: replace with published Nara Mini v1 Hugging Face
  // repository paths before enabling first-run downloads in production.
  static const String configUrl =
      'https://huggingface.co/PLACEHOLDER/nara-mini-v1/resolve/main/config.json';
  static const String voicesUrl =
      'https://huggingface.co/PLACEHOLDER/nara-mini-v1/resolve/main/voices.npz';
  static const Map<String, String> voiceModelUrls = {
    'Ko Banyar':
        'https://huggingface.co/PLACEHOLDER/nara-mini-v1/resolve/main/ko_banyar.onnx',
    'Htet Myat':
        'https://huggingface.co/PLACEHOLDER/nara-mini-v1/resolve/main/htet_myat.onnx',
    'Shoon':
        'https://huggingface.co/PLACEHOLDER/nara-mini-v1/resolve/main/shoon.onnx',
    'Thazin':
        'https://huggingface.co/PLACEHOLDER/nara-mini-v1/resolve/main/thazin.onnx',
  };

  final MethodChannel _channel;
  final NaraDocumentsDirectoryProvider _documentsDirectoryProvider;
  final NaraFileDownloader _downloader;

  Directory? _modelDirectory;
  bool _isReady = false;
  bool _isDisposed = false;
  bool _usedMockFallback = false;

  Directory? get modelDirectory => _modelDirectory;
  bool get isReady => _isReady;
  bool get usedMockFallback => _usedMockFallback;

  /// Creates the app-private model directory and checks required model files.
  Future<void> init() async {
    _ensureNotDisposed();
    final documents = await _documentsDirectoryProvider();
    final directory = Directory(documents.path + '/nara_mini_v1');
    await directory.create(recursive: true);
    _modelDirectory = directory;
    _isReady = await _checkModelFiles();
  }

  /// Downloads only missing files. Progress is reported from 0.0 to 1.0.
  ///
  /// The downloader is injectable so tests can create local files without
  /// making any network request.
  Future<void> downloadModelsIfNeeded(
    NaraProgressCallback onProgress,
  ) async {
    _ensureNotDisposed();
    if (_modelDirectory == null) await init();

    final downloads = <({String name, String url})>[
      (name: 'config.json', url: configUrl),
      (name: 'voices.npz', url: voicesUrl),
      ...voiceModelUrls.entries.map(
        (entry) => (
          name: 'models/' + _voiceFileName(entry.key),
          url: entry.value,
        ),
      ),
    ];

    final pending = <({String name, String url})>[];
    for (final item in downloads) {
      final file = File(_modelDirectory!.path + '/' + item.name);
      if (!await file.exists()) pending.add(item);
    }

    if (pending.isEmpty) {
      _isReady = await _checkModelFiles();
      onProgress(1.0);
      return;
    }

    final progressByFile = List<double>.filled(pending.length, 0);
    onProgress(0.0);

    for (var index = 0; index < pending.length; index++) {
      final item = pending[index];
      final destination = File(_modelDirectory!.path + '/' + item.name);
      await destination.parent.create(recursive: true);
      await _downloader(
        url: Uri.parse(item.url),
        destination: destination,
        onProgress: (value) {
          progressByFile[index] = value.clamp(0.0, 1.0).toDouble();
          final total = progressByFile.fold<double>(
            0,
            (sum, progress) => sum + progress,
          );
          onProgress(total / pending.length);
        },
      );
      progressByFile[index] = 1.0;
      onProgress(
        progressByFile.fold<double>(0, (sum, value) => sum + value) /
            pending.length,
      );
    }

    _isReady = await _checkModelFiles();
    if (!_isReady) {
      throw StateError(
        'Nara model download finished but required files are missing.',
      );
    }
  }

  /// Synthesizes speech through the Android MethodChannel.
  ///
  /// If the native channel is not installed, returns a local silent WAV path.
  Future<String> synthesize({
    required String text,
    required String voice,
    double speed = 1.0,
  }) async {
    _ensureNotDisposed();
    if (text.trim().isEmpty) {
      throw ArgumentError.value(text, 'text', 'Text cannot be empty.');
    }
    if (!supportedVoices.contains(voice)) {
      throw ArgumentError.value(voice, 'voice', 'Unsupported Nara voice.');
    }
    if (speed <= 0) {
      throw ArgumentError.value(
        speed,
        'speed',
        'Speed must be greater than zero.',
      );
    }
    if (_modelDirectory == null) await init();

    try {
      final result = await _channel.invokeMethod<String>(
        synthesizeMethod,
        {
          'text': text,
          'voice': voice,
          'speed': speed,
          'modelDir': _modelDirectory!.path,
        },
      );
      if (result != null && result.isNotEmpty) return result;
    } on MissingPluginException {
      // Native Kotlin/ONNX implementation is not installed yet.
    } on PlatformException catch (error) {
      if (!{'unimplemented', 'unsupported_platform', 'unavailable'}
          .contains(error.code)) {
        rethrow;
      }
    }

    _usedMockFallback = true;
    return _createMockWav();
  }

  Future<bool> _checkModelFiles() async {
    final directory = _modelDirectory;
    if (directory == null) return false;

    final requiredFiles = <String>[
      'config.json',
      'voices.npz',
      ...voiceModelUrls.keys.map(
        (voice) => 'models/' + _voiceFileName(voice),
      ),
    ];

    for (final path in requiredFiles) {
      if (!await File(directory.path + '/' + path).exists()) return false;
    }
    return true;
  }

  Future<String> _createMockWav() async {
    final directory = Directory(_modelDirectory!.path + '/mock_audio');
    await directory.create(recursive: true);
    final file = File(
      directory.path +
          '/nara_preview_' +
          DateTime.now().microsecondsSinceEpoch.toString() +
          '.wav',
    );
    await file.writeAsBytes(_silentWavBytes, flush: true);
    return file.path;
  }

  static String _voiceFileName(String voice) {
    return voice.toLowerCase().replaceAll(' ', '_') + '.onnx';
  }

  static final Uint8List _silentWavBytes = Uint8List.fromList([
    0x52, 0x49, 0x46, 0x46, // RIFF
    0x24, 0x00, 0x00, 0x00, // Chunk size
    0x57, 0x41, 0x56, 0x45, // WAVE
    0x66, 0x6d, 0x74, 0x20, // fmt
    0x10, 0x00, 0x00, 0x00, // Subchunk1 size
    0x01, 0x00, // PCM
    0x01, 0x00, // Mono
    0x80, 0x3e, 0x00, 0x00, // 16000 Hz
    0x00, 0x7d, 0x00, 0x00, // Byte rate
    0x02, 0x00, // Block align
    0x10, 0x00, // 16 bits
    0x00, 0x00, 0x00, 0x00, // Data size
  ]);

  static Future<void> _downloadFile({
    required Uri url,
    required File destination,
    required void Function(double progress) onProgress,
  }) async {
    final client = HttpClient();
    IOSink? sink;
    try {
      final request = await client.getUrl(url);
      final response = await request.close();
      if (response.statusCode < 200 || response.statusCode >= 300) {
        throw HttpException(
          'Model download failed (HTTP ' +
              response.statusCode.toString() +
              ')',
          uri: url,
        );
      }

      final totalBytes = response.contentLength;
      var receivedBytes = 0;
      sink = destination.openWrite();
      await for (final chunk in response) {
        sink.add(chunk);
        receivedBytes += chunk.length;
        if (totalBytes > 0) {
          onProgress((receivedBytes / totalBytes).clamp(0.0, 1.0).toDouble());
        }
      }
      await sink.flush();
      await sink.close();
      sink = null;
      onProgress(1.0);
    } catch (_) {
      await sink?.close();
      if (await destination.exists()) await destination.delete();
      rethrow;
    } finally {
      client.close(force: true);
    }
  }

  void _ensureNotDisposed() {
    if (_isDisposed) throw StateError('NaraService has been disposed.');
  }

  /// Releases this service instance. No shared platform resources are closed.
  void dispose() {
    _isDisposed = true;
  }
}
