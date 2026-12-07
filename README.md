# Local Voice Assistant

[![Platform](https://img.shields.io/badge/platform-Windows-0078D4)](#requirements)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](#requirements)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Talk from your phone, get answered by a local model (Ollama), and hear the answer on your
PC speakers. No cloud.

```
Phone (browser)                          PC
  microphone -> browser STT (Web Speech API)
  text ──────────────────────────────►  voice_server.py ──► Ollama (local model)
  answer ◄───────────────────────────  answer
                                        Windows TTS (System.Speech) ──► PC speakers
```

## Requirements

- Windows 10/11 (TTS uses `System.Speech`)
- Python 3.9+ (standard library only)
- [Ollama](https://ollama.com/) running locally with at least one model
- A phone on the same Wi-Fi network (Chrome on Android supports browser speech recognition)

## Running

```powershell
python voice_server.py
```

Then open `http://PC-IP:8752/` from your phone (Chrome/Android supports browser speech
recognition; if not, just type the text).

## Configuration (env)

| Variable | Meaning |
| --- | --- |
| `PORT` | web port (default 8752) |
| `OLLAMA_URL` | Ollama address (default http://127.0.0.1:11434) |
| `VOICE_SILENT=1` | test mode: TTS is written to a WAV file instead of the speakers |

## API

| Endpoint | Method | Body | Result |
| --- | --- | --- | --- |
| `/api/ask` | POST | `{"text": "..."}` | `{"ok", "model", "answer"}` |
| `/api/speak` | POST | `{"text": "..."}` | `{"ok", "spoken"}` |
| `/api/info` | GET | - | models & capabilities |

## Tested

On the PC (TTS-to-WAV mode): the local model answers questions, `/api/speak` produces a
119 KB WAV file through System.Speech, and empty text is rejected with 400. UI: the model
status shows, the LED is green, typed input is sent and the answer appears in the conversation log.

## Tests

The HTTP server is tested with a mocked Ollama and mocked TTS (no model, no speakers needed):

```powershell
pip install pytest
python -m pytest -q
```

## Limitations

- STT uses the browser Web Speech API - on some browsers it runs on an online service
  (outside our control). For fully local STT it could be replaced with whisper.cpp.
- TTS uses Windows voices (System.Speech) - the voice depends on the installed languages.
- Model answers can be wrong; don't use them for important decisions without checking.

## License

MIT - see [LICENSE](LICENSE).

## Wake word hands-free (opsional)

`wake_listen.py` - ucapkan **"Hey Jarvis"**, lalu bicara bebas:
mikrofon -> wake word (openWakeWord) -> rekam sampai senyap -> whisper (STT) ->
Ollama -> suara PC (TTS).

Setup sekali:

```powershell
python -m venv .venv
.venv\Scripts\pip install openwakeword sounddevice
.venv\Scripts\python -c "from openwakeword.utils import download_models; download_models()"
```

Pakai (butuh whisper.cpp + model ggml, lihat repo subtitle-gen):

```powershell
.venv\Scripts\python wake_listen.py --whisper tools\whisper-cli.exe --model tools\ggml-base.bin
# uji deteksi tanpa mikrofon:
.venv\Scripts\python wake_listen.py --test-wav hey.wav
```

Hasil uji di mesin pengembangan:

| Audio (sintetis) | Skor maks | Frame di atas ambang |
| --- | --- | --- |
| "Hey Jarvis" | **0.998** | 8 |
| "Selamat pagi semuanya" (kontrol) | 0.001 | 0 |

Stream mikrofon (Realtek) terbuka tanpa error; deteksi langsung dari suara asli
belum diuji karena tidak ada yang berbicara ke mikrofon saat tes.
