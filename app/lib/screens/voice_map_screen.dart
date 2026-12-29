import 'package:flutter/material.dart';

import '../services/api_service.dart';
import '../services/nara_service.dart';
import 'preview_screen.dart';

class VoiceMapScreen extends StatefulWidget {
  const VoiceMapScreen({
    super.key,
    required this.jobId,
    required this.speakers,
    required this.apiService,
  });

  final String jobId;
  final List<Map<String, dynamic>> speakers;
  final ApiService apiService;

  @override
  State<VoiceMapScreen> createState() => _VoiceMapScreenState();
}

class _VoiceMapScreenState extends State<VoiceMapScreen> {
  final NaraService _naraService = NaraService();
  late final Map<String, Map<String, dynamic>> _assignments;
  String? _previewingSpeaker;
  bool _submitting = false;

  @override
  void initState() {
    super.initState();
    _assignments = {
      for (final item in widget.speakers)
        item['speaker'].toString(): {
          'voice': item['voice']?.toString() ?? 'Ko Banyar',
          'speed': (item['speed'] as num?)?.toDouble() ?? 1.0,
        },
    };
  }

  @override
  void dispose() {
    _naraService.dispose();
    super.dispose();
  }

  Future<void> _previewVoice(String speaker) async {
    final assignment = _assignments[speaker]!;
    setState(() => _previewingSpeaker = speaker);
    try {
      await _naraService.init();
      final path = await _naraService.synthesize(
        text: 'မင်္ဂလာပါ။ ဒါက CZAI အသံစမ်းသပ်မှု ဖြစ်ပါတယ်။',
        voice: assignment['voice'] as String,
        speed: assignment['speed'] as double,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Local preview audio created: $path')),
      );
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Voice preview failed: $error')),
        );
      }
    } finally {
      if (mounted) setState(() => _previewingSpeaker = null);
    }
  }

  Future<void> _confirmVoices() async {
    setState(() => _submitting = true);
    try {
      await widget.apiService.submitVoices(widget.jobId, _assignments);
      if (!mounted) return;
      await Navigator.of(context).pushReplacement(
        MaterialPageRoute(
          builder: (_) => PreviewScreen(
            jobId: widget.jobId,
            apiService: widget.apiService,
          ),
        ),
      );
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not submit voices: $error')),
        );
      }
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Voice Mapping')),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Choose a voice for each speaker',
                  style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
              const Text('Suggested voices are preselected. You can change the voice and speed.'),
              const SizedBox(height: 16),
              Expanded(
                child: ListView(
                  children: widget.speakers.map((speakerData) {
                    final speaker = speakerData['speaker'].toString();
                    final assignment = _assignments[speaker]!;
                    final voice = assignment['voice'] as String;
                    final speed = assignment['speed'] as double;
                    return Card(
                      margin: const EdgeInsets.only(bottom: 12),
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(speaker,
                                style: Theme.of(context).textTheme.titleMedium),
                            Text('Gender: ${speakerData['gender'] ?? 'unknown'}'),
                            const SizedBox(height: 12),
                            DropdownButtonFormField<String>(
                              value: voice,
                              decoration: const InputDecoration(labelText: 'Nara voice'),
                              items: NaraService.supportedVoices.map((item) =>
                                DropdownMenuItem(value: item, child: Text(item))).toList(),
                              onChanged: _submitting ? null : (value) {
                                if (value != null) setState(() => assignment['voice'] = value);
                              },
                            ),
                            const SizedBox(height: 8),
                            DropdownButtonFormField<double>(
                              value: speed,
                              decoration: const InputDecoration(labelText: 'Speech speed'),
                              items: const [0.8, 0.9, 1.0, 1.1, 1.2].map((value) =>
                                DropdownMenuItem(value: value, child: Text('${value}x'))).toList(),
                              onChanged: _submitting ? null : (value) {
                                if (value != null) setState(() => assignment['speed'] = value);
                              },
                            ),
                            Align(
                              alignment: Alignment.centerRight,
                              child: OutlinedButton.icon(
                                onPressed: _previewingSpeaker == null && !_submitting
                                    ? () => _previewVoice(speaker) : null,
                                icon: _previewingSpeaker == speaker
                                    ? const SizedBox(width: 16, height: 16,
                                        child: CircularProgressIndicator(strokeWidth: 2))
                                    : const Icon(Icons.play_arrow),
                                label: const Text('Preview'),
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  }).toList(),
                ),
              ),
              FilledButton(
                onPressed: _submitting ? null : _confirmVoices,
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  child: Text(_submitting ? 'Submitting…' : 'Confirm voices and render'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
