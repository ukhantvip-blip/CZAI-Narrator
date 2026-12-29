import 'dart:io';

import 'package:flutter/material.dart';
import 'package:path_provider/path_provider.dart';
import 'package:video_player/video_player.dart';

import '../services/api_service.dart';

class PreviewScreen extends StatefulWidget {
  const PreviewScreen({
    super.key,
    required this.jobId,
    required this.apiService,
  });

  final String jobId;
  final ApiService apiService;

  @override
  State<PreviewScreen> createState() => _PreviewScreenState();
}

class _PreviewScreenState extends State<PreviewScreen> {
  VideoPlayerController? _controller;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _finishAndLoadVideo();
  }

  Future<void> _finishAndLoadVideo() async {
    try {
      final status = await widget.apiService.pollJob(widget.jobId);
      if (status['status'] == 'error') {
        throw ApiServiceException(status['error']?.toString() ?? 'Rendering failed.');
      }
      final resultUrl = status['result_url']?.toString();
      if (resultUrl == null || resultUrl.isEmpty) {
        throw const ApiServiceException('Backend did not return a result video URL.');
      }
      final directory = await getTemporaryDirectory();
      final file = await widget.apiService.downloadResult(
        resultUrl,
        '${directory.path}/czai_${widget.jobId}.mp4',
      );
      final controller = VideoPlayerController.file(File(file.path));
      await controller.initialize();
      await controller.setLooping(true);
      if (!mounted) {
        await controller.dispose();
        return;
      }
      setState(() {
        _controller = controller;
        _loading = false;
      });
    } catch (error) {
      if (mounted) setState(() {
        _error = error.toString();
        _loading = false;
      });
    }
  }

  @override
  void dispose() {
    _controller?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final controller = _controller;
    return Scaffold(
      appBar: AppBar(title: const Text('Preview')),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: _loading
              ? const Center(child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    CircularProgressIndicator(),
                    SizedBox(height: 12),
                    Text('Rendering and downloading your recap…'),
                  ],
                ))
              : _error != null
                  ? Center(child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(Icons.error_outline, size: 48),
                        const SizedBox(height: 12),
                        Text(_error!, textAlign: TextAlign.center),
                        const SizedBox(height: 16),
                        OutlinedButton(
                          onPressed: () => setState(() {
                            _loading = true;
                            _error = null;
                            _finishAndLoadVideo();
                          }),
                          child: const Text('Retry'),
                        ),
                      ],
                    ))
                  : Column(
                      children: [
                        Expanded(
                          child: Center(
                            child: AspectRatio(
                              aspectRatio: controller!.value.aspectRatio,
                              child: VideoPlayer(controller),
                            ),
                          ),
                        ),
                        const SizedBox(height: 16),
                        FilledButton.icon(
                          onPressed: () {
                            setState(() {
                              controller.value.isPlaying
                                  ? controller.pause()
                                  : controller.play();
                            });
                          },
                          icon: Icon(controller.value.isPlaying
                              ? Icons.pause : Icons.play_arrow),
                          label: Text(controller.value.isPlaying ? 'Pause' : 'Play'),
                        ),
                      ],
                    ),
        ),
      ),
    );
  }
}
