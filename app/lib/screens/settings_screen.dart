import 'package:flutter/material.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  final TextEditingController _backendUrlController =
      TextEditingController(text: 'http://10.0.2.2:8000');
  final TextEditingController _geminiKeyController = TextEditingController();
  final TextEditingController _huggingFaceTokenController =
      TextEditingController();

  @override
  void dispose() {
    _backendUrlController.dispose();
    _geminiKeyController.dispose();
    _huggingFaceTokenController.dispose();
    super.dispose();
  }

  void _savePlaceholder() {
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('Settings are currently stored only on this screen.'),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Text(
              'Backend',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _backendUrlController,
              keyboardType: TextInputType.url,
              decoration: const InputDecoration(
                labelText: 'Backend URL',
                hintText: 'http://10.0.2.2:8000',
                prefixIcon: Icon(Icons.dns_outlined),
              ),
            ),
            const SizedBox(height: 24),
            Text(
              'API keys (placeholders)',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _geminiKeyController,
              obscureText: true,
              decoration: const InputDecoration(
                labelText: 'Gemini API key',
                hintText: 'Not connected',
                prefixIcon: Icon(Icons.key_outlined),
              ),
            ),
            const SizedBox(height: 16),
            TextField(
              controller: _huggingFaceTokenController,
              obscureText: true,
              decoration: const InputDecoration(
                labelText: 'Hugging Face token',
                hintText: 'Not connected',
                prefixIcon: Icon(Icons.lock_outline),
              ),
            ),
            const SizedBox(height: 12),
            Text(
              'These fields are UI placeholders only. Values are not saved or '
              'sent anywhere.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 28),
            FilledButton(
              onPressed: _savePlaceholder,
              child: const Padding(
                padding: EdgeInsets.symmetric(vertical: 14),
                child: Text('Save'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
