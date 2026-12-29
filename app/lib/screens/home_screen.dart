import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../main.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  String? _selectedFileName;
  bool _isPicking = false;

  Future<void> _pickVideo() async {
    setState(() => _isPicking = true);
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.video,
        allowMultiple: false,
      );
      if (!mounted) return;
      if (result != null && result.files.isNotEmpty) {
        setState(() => _selectedFileName = result.files.single.name);
      }
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Unable to select a video file.')),
      );
    } finally {
      if (mounted) setState(() => _isPicking = false);
    }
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
            onPressed: () => Navigator.pushNamed(
              context,
              CzaiApp.settingsRoute,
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
              Icon(
                Icons.movie_creation_outlined,
                size: 72,
                color: Theme.of(context).colorScheme.primary,
              ),
              const SizedBox(height: 20),
              Text(
                'Create your movie recap',
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                      fontWeight: FontWeight.bold,
                    ),
              ),
              const SizedBox(height: 8),
              Text(
                'Choose a video to start building your narration.',
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodyLarge,
              ),
              const SizedBox(height: 32),
              OutlinedButton.icon(
                onPressed: _isPicking ? null : _pickVideo,
                icon: const Icon(Icons.video_library_outlined),
                label: Text(_isPicking ? 'Choosing video…' : 'Pick a video'),
                style: OutlinedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 18),
                ),
              ),
              if (hasVideo) ...[
                const SizedBox(height: 18),
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.video_file_outlined),
                    title: const Text('Selected video'),
                    subtitle: Text(
                      _selectedFileName!,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                ),
              ],
              const Spacer(),
              FilledButton(
                onPressed: hasVideo
                    ? () => Navigator.pushNamed(
                          context,
                          CzaiApp.voiceMapRoute,
                        )
                    : null,
                child: const Padding(
                  padding: EdgeInsets.symmetric(vertical: 14),
                  child: Text('Next'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
