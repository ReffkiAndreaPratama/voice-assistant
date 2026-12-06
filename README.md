# Voice Assistant Lokal

Bicara dari HP, dijawab model lokal (Ollama), dan dibacakan di speaker PC.
Tanpa cloud.

```
HP (browser)                              PC
  mikrofon -> STT browser (Web Speech API)
  teks ──────────────────────────────►  voice_server.py ──► Ollama (model lokal)
  jawaban ◄───────────────────────────  jawaban
                                        TTS Windows (System.Speech) ──► speaker PC
```

## Menjalankan

```powershell
python voice_server.py
```

Buka `http://IP-PC:8752/` dari HP (Chrome/Android mendukung pengenalan suara
browser; jika tidak, ketik teksnya).

## Konfigurasi (env)

| Variabel | Arti |
| --- | --- |
| `PORT` | port web (default 8752) |
| `OLLAMA_URL` | alamat Ollama (default http://127.0.0.1:11434) |
| `VOICE_SILENT=1` | mode tes: TTS ditulis ke file WAV, bukan speaker |

## API

| Endpoint | Method | Body | Hasil |
| --- | --- | --- | --- |
| `/api/ask` | POST | `{"text": "..."}` | `{"ok", "model", "answer"}` |
| `/api/speak` | POST | `{"text": "..."}` | `{"ok", "spoken"}` |
| `/api/info` | GET | - | model & kemampuan |

## Sudah diuji

Di PC (mode TTS ke WAV): model lokal menjawab pertanyaan, `/api/speak` menghasilkan
file WAV 119 KB lewat System.Speech, teks kosong ditolak 400. UI: status model
tampil, LED hijau, input teks terkirim dan jawaban muncul di log percakapan.

## Batasan

- STT memakai Web Speech API browser - pada beberapa browser dijalankan oleh layanan
  daring (di luar kendali kita). Untuk STT lokal sepenuhnya, bisa diganti dengan whisper.cpp.
- TTS memakai suara Windows (System.Speech) - suara tergantung bahasa yang terpasang.
- Jawaban model bisa salah; jangan gunakan untuk keputusan penting tanpa cek.
