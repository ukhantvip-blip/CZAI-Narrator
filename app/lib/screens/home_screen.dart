import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../services/api_service.dart';
import '../services/app_settings.dart';
import 'settings_screen.dart';
import 'voice_map_screen.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  String? _selectedFileName;
  String? _selectedFilePath;
  bool _busy = false;
  String _progress = '';

  Future<void> _pickVideo() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.video,
        allowMultiple: false,
      );
      if (!mounted || result == null || result.files.isEmpty) return;
      final selected = result.files.single;
      if (selected.path == null) {
        throw StateError('The selected file has no local path.');
      }
      setState(() {
        _selectedFileName = selected.name;
        _selectedFilePath = selected.path;
      });
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to select video: $error');
    }
  }

  Future<void> _startRecap() async {
    final path = _selectedFilePath;
    if (path == null) return;
    setState(() {
      _busy = true;
      _progress = 'Uploading video…';
    });
    final api = ApiService(baseUrl: AppSettings.backendBaseUrl);
    try {
      final jobId = await api.uploadVideo(File(path));
      if (!mounted) return;
      setState(() => _progress = 'Analyzing video and identifying speakers…');
      final state = await api.waitForAwaitingVoices(jobId);
      if (!mounted) return;
      if (state['status'] == 'error') {
        throw ApiServiceException(state['error']?.toString() ?? 'Analysis failed.');
      }
      if (state['status'] != 'awaiting_voices') {
        throw const ApiServiceException('Job finished before voice selection was available.');
      }
      final speakers = await api.getSpeakers(jobId);
      if (!mounted) return;
      await Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => VoiceMapScreen(
            jobId: jobId,
            speakers: speakers,
            apiService: api,
          ),
        ),
      );
    } catch (error) {
      if (mounted) _showMessage('Could not create recap: $error');
    } finally {
      if (mounted) setState(() {
        _busy = false;
        _progress = '';
      });
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    final hasVideo = _selectedFileName != null;
    return Scaffold(
      appBar: AppBar(
        title: const Text('CZAI Narrator'),
        actions: [
          IconButton(
            tooltip: 'Settings',
            onPressed: _busy
                ? null
                : () => Navigator.of(context).push(
                      MaterialPageRoute(builder: (_) => const SettingsScreen()),
                    ),
            icon: const Icon(Icons.settings_outlined),
          ),
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const SizedBox(height: 28),
              Icon(Icons.movie_creation_outlined, size: 72,
                  color: Theme.of(context).colorScheme.primary),
              const SizedBox(height: 20),
              Text('Create your movie recap',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                    fontWeight: FontWeight.bold,
                  )),
              const SizedBox(height: 8),
              Text('Choose a video to upload and analyze.',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodyLarge),
              const SizedBox(height: 32),
              OutlinedButton.icon(
                onPressed: _busy ? null : _pickVideo,
                icon: const Icon(Icons.video_library_outlined),
                label: const Text('Pick a video'),
                style: OutlinedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 18),
                ),
              ),
              if (hasVideo) ...[
                const SizedBox(height: 18),
                Card(child: ListTile(
                  leading: const Icon(Icons.video_file_outlined),
                  title: const Text('Selected video'),
                  subtitle: Text(_selectedFileName!,
                      maxLines: 2, overflow: TextOverflow.ellipsis),
                )),
              ],
              if (_busy) ...[
                const SizedBox(height: 18),
                const LinearProgressIndicator(),
                const SizedBox(height: 8),
                Text(_progress, textAlign: TextAlign.center),
              ],
              const Spacer(),
              FilledButton(
                onPressed: hasVideo && !_busy ? _startRecap : null,
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  child: Text(_busy ? 'Please wait…' : 'Upload and analyze'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
