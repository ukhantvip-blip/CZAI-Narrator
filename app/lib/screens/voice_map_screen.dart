import 'package:flutter/material.dart';

import '../main.dart';
import '../services/nara_service.dart';

class VoiceMapScreen extends StatefulWidget {
  const VoiceMapScreen({super.key});

  @override
  State<VoiceMapScreen> createState() => _VoiceMapScreenState();
}

class _VoiceMapScreenState extends State<VoiceMapScreen> {
  final NaraService _naraService = NaraService();

  final Map<String, String> _assignments = {
    'Speaker 1': 'Ko Banyar',
    'Speaker 2': 'Shoon',
    'Speaker 3': 'Htet Myat',
  };

  String? _previewingSpeaker;

  @override
  void dispose() {
    _naraService.dispose();
    super.dispose();
  }

  Future<void> _previewVoice(String speaker, String voice) async {
    setState(() => _previewingSpeaker = speaker);
    try {
      await _naraService.init();
      final path = await _naraService.synthesize(
        text: 'မင်္ဂလာပါ။ ဒါက CZAI အသံစမ်းသပ်မှု ဖြစ်ပါတယ်။',
        voice: voice,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Preview file ready: ' + path),
          duration: const Duration(seconds: 3),
        ),
      );
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Voice preview failed: ' + error.toString())),
      );
    } finally {
      if (mounted) setState(() => _previewingSpeaker = null);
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
              Text(
                'Choose a voice for each speaker',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: 8),
              Text(
                'Preview uses the Android Nara engine when available; '
                'otherwise it creates a local mock WAV file.',
                style: Theme.of(context).textTheme.bodyMedium,
              ),
              const SizedBox(height: 20),
              Expanded(
                child: ListView(
                  children: _assignments.keys.map((speaker) {
                    final voice = _assignments[speaker]!;
                    final isPreviewing = _previewingSpeaker == speaker;
                    return Card(
                      margin: const EdgeInsets.only(bottom: 12),
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              speaker,
                              style: Theme.of(context).textTheme.titleMedium,
                            ),
                            const SizedBox(height: 12),
                            DropdownButtonFormField<String>(
                              value: voice,
                              decoration: const InputDecoration(
                                labelText: 'Nara voice',
                              ),
                              items: NaraService.supportedVoices
                                  .map(
                                    (item) => DropdownMenuItem(
                                      value: item,
                                      child: Text(item),
                                    ),
                                  )
                                  .toList(),
                              onChanged: (selectedVoice) {
                                if (selectedVoice == null) return;
                                setState(
                                  () => _assignments[speaker] = selectedVoice,
                                );
                              },
                            ),
                            const SizedBox(height: 8),
                            Align(
                              alignment: Alignment.centerRight,
                              child: OutlinedButton.icon(
                                onPressed: _previewingSpeaker == null
                                    ? () => _previewVoice(speaker, voice)
                                    : null,
                                icon: isPreviewing
                                    ? const SizedBox(
                                        width: 16,
                                        height: 16,
                                        child: CircularProgressIndicator(
                                          strokeWidth: 2,
                                        ),
                                      )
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
                onPressed: () => Navigator.pushNamed(
                  context,
                  CzaiApp.previewRoute,
                ),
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
