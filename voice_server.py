#!/usr/bin/env python3
"""
Voice assistant lokal - bicara dari HP, dijawab model lokal, dibacakan di PC.

Hanya standard library:
  - STT : Web Speech API di browser HP (Chrome/Android) - tanpa kirim audio ke server
  - LLM : Ollama (http://127.0.0.1:11434)
  - TTS : suara Windows (System.Speech) di speaker PC

Jalankan:  python voice_server.py
Lalu buka http://IP-PC:8752/ dari HP.
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get('PORT', '8752'))
OLLAMA = os.environ.get('OLLAMA_URL', 'http://127.0.0.1:11434')
SILENT = os.environ.get('VOICE_SILENT', '') == '1'  # untuk tes: TTS ke file WAV

MIME = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.svg': 'image/svg+xml',
}


# ------------------------------------------------------------------ ollama
def ollama_models():
    try:
        with urllib.request.urlopen(OLLAMA.rstrip('/') + '/api/tags', timeout=3) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        return [m.get('name', '') for m in data.get('models', []) if m.get('name')]
    except Exception:  # noqa: BLE001
        return []


def ollama_chat(text):
    models = ollama_models()
    if not models:
        raise RuntimeError('Tidak ada model Ollama. Jalankan "ollama serve" dan pasang model.')
    model = models[0]
    prompt = ('Kamu asisten suara yang ramah. Jawab singkat (maksimal 3 kalimat) dalam bahasa Indonesia, '
              'karena jawabanmu akan dibacakan.\n\nUser: ' + text + '\nAsisten:')
    payload = json.dumps({'model': model, 'prompt': prompt, 'stream': False,
                          'options': {'temperature': 0.5}}).encode('utf-8')
    req = urllib.request.Request(OLLAMA.rstrip('/') + '/api/generate', data=payload,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    answer = (data.get('response') or '').strip()
    if not answer:
        raise RuntimeError('Model tidak memberi jawaban')
    return model, answer


# ------------------------------------------------------------------ TTS
def speak(text):
    """Ucapkan teks di PC. Mode SILENT menulis WAV (untuk tes) dan mengembalikan path."""
    encoded = base64.b64encode(text.encode('utf-8')).decode('ascii')
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$t = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('%s')); "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    ) % encoded

    if SILENT:
        wav = os.path.join(tempfile.gettempdir(), 'voice_tts_%d.wav' % time.time_ns())
        script += "$s.SetOutputToWaveFile('%s'); " % wav.replace("'", "''")
        script += "$s.Speak($t); $s.Dispose(); Write-Output 'done'"
        proc = subprocess.run(
            ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', script],
            capture_output=True, text=True, timeout=60,
        )
        if proc.returncode != 0 or not os.path.isfile(wav):
            raise RuntimeError((proc.stderr or 'TTS gagal').strip()[:300])
        return {'ok': True, 'spoken': False, 'wav': wav}
    else:
        script += "$s.Speak($t); $s.Dispose()"
        # jalankan di background supaya respons HTTP tidak menunggu ucapan selesai
        subprocess.Popen(
            ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', script],
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        return {'ok': True, 'spoken': True}


# ------------------------------------------------------------------ HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = 'VoiceAssistant/1.0'

    def log_message(self, fmt, *args):
        sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % args))

    def _send(self, code, body=b'', ctype='application/json; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj).encode('utf-8'))

    def _read_json(self):
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length else b''
        try:
            return json.loads(raw.decode('utf-8')) if raw else {}
        except (ValueError, UnicodeDecodeError):
            return None

    def do_GET(self):
        path = self.path.split('?')[0]
        if path == '/api/info':
            models = ollama_models()
            self._json({'ok': True, 'models': models, 'tts': 'windows', 'stt': 'browser'})
            return
        if path == '/':
            path = '/index.html'
        rel = path.lstrip('/')
        full = os.path.abspath(os.path.join(HERE, rel))
        if os.path.commonpath([full, HERE]) != HERE or not os.path.isfile(full):
            self._send(404, b'Not found', 'text/plain; charset=utf-8')
            return
        ext = os.path.splitext(full)[1].lower()
        with open(full, 'rb') as fh:
            body = fh.read()
        self._send(200, body, MIME.get(ext, 'application/octet-stream'))

    def do_POST(self):
        path = self.path.split('?')[0]
        payload = self._read_json()
        if payload is None:
            self._json({'ok': False, 'message': 'Body bukan JSON valid'}, 400)
            return
        try:
            if path == '/api/ask':
                text = str(payload.get('text', '')).strip()
                if not text:
                    self._json({'ok': False, 'message': 'Teks kosong'}, 400)
                    return
                model, answer = ollama_chat(text)
                self._json({'ok': True, 'model': model, 'answer': answer})
            elif path == '/api/speak':
                text = str(payload.get('text', '')).strip()
                if not text:
                    self._json({'ok': False, 'message': 'Teks kosong'}, 400)
                    return
                result = speak(text)
                result['ok'] = True
                self._json(result)
            else:
                self._json({'ok': False, 'message': 'Tidak ada'}, 404)
        except Exception as err:  # noqa: BLE001
            self._json({'ok': False, 'message': str(err)}, 500)


def main():
    server = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    print('Voice assistant siap: http://<IP-PC>:%d/' % PORT)
    print('  Ollama : %s' % OLLAMA)
    print('  TTS    : Windows System.Speech%s' % (' (mode tes: file WAV)' if SILENT else ''))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
