import 'package:flutter_tts/flutter_tts.dart';
import 'package:speech_to_text/speech_to_text.dart' as stt;

/// Accessible Text-to-Speech and Speech-to-Text wrapper for Hindi, English, and Bhojpuri.
class VoiceService {
  VoiceService()
      : _tts = FlutterTts(),
        _stt = stt.SpeechToText();

  final FlutterTts _tts;
  final stt.SpeechToText _stt;
  bool _sttInitialized = false;

  Future<void> speak(String text, {String locale = 'hi-IN'}) async {
    try {
      await _tts.stop();
      await _tts.setLanguage(locale);
      await _tts.setSpeechRate(0.45);
      await _tts.setPitch(1.0);
      await _tts.speak(text);
    } catch (_) {
      // Gracefully ignore when device TTS engine is unavailable (e.g. emulator without voice pack)
    }
  }

  Future<void> stopSpeaking() async {
    try {
      await _tts.stop();
    } catch (_) {}
  }

  Future<bool> initSpeech() async {
    if (_sttInitialized) return _stt.isAvailable;
    try {
      _sttInitialized = await _stt.initialize();
      return _sttInitialized;
    } catch (_) {
      return false;
    }
  }

  Future<void> startListening({
    required void Function(String recognizedWords, bool isFinal) onResult,
    String localeId = 'hi_IN',
  }) async {
    final ok = await initSpeech();
    if (!ok) return;
    await _stt.listen(
      localeId: localeId,
      onResult: (res) => onResult(res.recognizedWords, res.finalResult),
      listenFor: const Duration(seconds: 25),
      pauseFor: const Duration(seconds: 4),
    );
  }

  Future<void> stopListening() async {
    try {
      await _stt.stop();
    } catch (_) {}
  }

  bool get isListening => _stt.isListening;
}
