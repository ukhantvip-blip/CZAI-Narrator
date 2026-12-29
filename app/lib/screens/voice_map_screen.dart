import 'package:flutter/material.dart';

import '../main.dart';

class VoiceMapScreen extends StatefulWidget {
  const VoiceMapScreen({super.key});

  @override
  State<VoiceMapScreen> createState() => _VoiceMapScreenState();
}

class _VoiceMapScreenState extends State<VoiceMapScreen> {
  static const List<String> _voices = [
    'Ko Banyar',
    'Htet Myat',
    'Shoon',
    'Thazin',
  ];

  final Map<String, String> _assignments = {
    'Speaker 1': 'Ko Banyar',
    'Speaker 2': 'Shoon',
    'Speaker 3': 'Htet Myat',
  };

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
                'Sample speakers are placeholders for the app skeleton.',
                style: Theme.of(context).textTheme.bodyMedium,
              ),
              const SizedBox(height: 20),
              Expanded(
                child: ListView(
                  children: _assignments.keys.map((speaker) {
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
                              value: _assignments[speaker],
                              decoration: const InputDecoration(
                                labelText: 'Nara voice',
                              ),
                              items: _voices
                                  .map(
                                    (voice) => DropdownMenuItem(
                                      value: voice,
                                      child: Text(voice),
                                    ),
                                  )
                                  .toList(),
                              onChanged: (voice) {
                                if (voice == null) return;
                                setState(() => _assignments[speaker] = voice);
                              },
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
