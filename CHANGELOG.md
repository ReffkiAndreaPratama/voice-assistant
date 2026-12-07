# Changelog

All notable changes to Voice Assistant are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project uses [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-06

### Added

- Hands-free mode: `wake_listen.py` listens for a wake word with
  [openWakeWord](https://github.com/dscripka/openWakeWord) and forwards to the
  assistant. Documented in the README.

## [1.0.0] - 2026-12-06

### Added

- Local voice assistant web app: browser speech-to-text from the phone, Ollama for the
  answer, Windows TTS on the PC speakers.
- `/api/ask`, `/api/speak` and `/api/info` endpoints with JSON errors.
- Static file server with path-traversal protection.
- `VOICE_SILENT=1` test mode that writes TTS to a WAV file.
- Pytest suite for the HTTP API with mocked Ollama and TTS.
- GitHub Actions CI workflow.
- English and Indonesian READMEs, MIT license.

[1.0.0]: https://github.com/ReffkiAndreaPratama/voice-assistant/releases/tag/v1.0.0
