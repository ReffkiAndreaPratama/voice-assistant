#!/usr/bin/env python3
"""
Wake word hands-free untuk Voice Assistant:
  "Hey Jarvis" -> rekam perintah -> whisper (STT) -> Ollama -> suara PC (TTS)

Butuh (di .venv project ini):
  pip install openwakeword sounddevice
  whisper.cpp + model ggml (lihat README subtitle-gen)

Contoh:
  .venv\\Scripts\\python wake_listen.py --test-wav hey.wav
  .venv\\Scripts\\python wake_listen.py --whisper tools\\whisper-cli.exe --model tools\\ggml-base.bin
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave

import numpy as np
from openwakeword.model import Model

FRAME = 1280          # 80 ms @ 16 kHz
RATE = 16000


# ------------------------------------------------------------------ util
def read_wav_16k(path):
    with wave.open(path, 'rb') as fh:
        if fh.getframerate() != RATE or fh.getnchannels() != 1:
            raise SystemExit('WAV harus 16 kHz mono: %s' % path)
        raw = fh.readframes(fh.getnframes())
    return np.frombuffer(raw, dtype=np.int16)


def detect_on_wav(model, data, threshold):
    scores = []
    for i in range(0, len(data) - FRAME, FRAME):
        pred = model.predict(data[i:i + FRAME])
        scores.append(max(pred.values()))
    scores = scores or [0.0]
    return max(scores), sum(1 for s in scores if s >= threshold)


def post_json(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode('utf-8'))


def rms(frame):
    return float(np.sqrt(np.mean(frame.astype(np.float32) ** 2)))


# ------------------------------------------------------------------ mic
def record_command(stream_queue, max_seconds=10.0, silence_seconds=1.2, silence_rms=350.0):
    frames = []
    silent_for = 0.0
    started = time.time()
    while time.time() - started < max_seconds:
        frame = stream_queue.get().flatten()
        frames.append(frame)
        if rms(frame) < silence_rms:
            silent_for += len(frame) / RATE
            if frames and silent_for >= silence_seconds:
                break
        else:
            silent_for = 0.0
    if not frames:
        return None
    return np.concatenate(frames)


def write_wav(path, data):
    with wave.open(path, 'wb') as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(RATE)
        fh.writeframes(data.tobytes())


def transcribe(whisper, model, wav_path, lang):
    prefix = wav_path + '.out'
    cmd = [whisper, '-m', model, '-f', wav_path, '-l', lang, '-otxt', '-of', prefix, '-nt']
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    txt = prefix + '.txt'
    if not os.path.isfile(txt):
        return ''
    with open(txt, 'r', encoding='utf-8', errors='replace') as fh:
        text = fh.read().strip()
    for p in (txt, prefix + '.json'):
        if os.path.isfile(p):
            os.remove(p)
    return text


def mic_loop(args):
    import queue
    import sounddevice as sd

    model = Model(wakeword_models=[args.wake_model], inference_framework='onnx')
    audio_queue = queue.Queue()

    def callback(indata, frames, time_info, status):
        audio_queue.put(indata.copy())

    print('Menunggu wake word "%s" … (Ctrl+C untuk berhenti)' % args.wake_model)
    with sd.InputStream(samplerate=RATE, channels=1, dtype='int16', blocksize=FRAME, callback=callback):
        while True:
            frame = audio_queue.get().flatten()
            score = max(model.predict(frame).values())
            if score < args.threshold:
                continue

            print('Wake word terdeteksi (%.2f)! Bicara…' % score)
            try:
                import winsound
                winsound.Beep(880, 120)
            except Exception:  # noqa: BLE001
                pass
            model.reset()

            audio = record_command(audio_queue)
            if audio is None:
                continue

            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as fh:
                wav_path = fh.name
            try:
                write_wav(wav_path, audio)
                text = transcribe(args.whisper, args.model, wav_path, args.lang)
                print('Kamu:', text or '(tidak terdengar)')
                if not text:
                    continue
                result = post_json(args.server.rstrip('/') + '/api/ask', {'text': text})
                answer = result.get('answer', '')
                print('Asisten:', answer)
                if answer:
                    post_json(args.server.rstrip('/') + '/api/speak', {'text': answer})
            finally:
                os.remove(wav_path)
            print('Menunggu wake word lagi…')


# ------------------------------------------------------------------ main
def main():
    parser = argparse.ArgumentParser(description='Wake word + STT + LLM + TTS lokal')
    parser.add_argument('--test-wav', default='', help='uji deteksi pada file WAV 16k mono lalu keluar')
    parser.add_argument('--wake-model', default='hey_jarvis')
    parser.add_argument('--threshold', type=float, default=0.5)
    parser.add_argument('--whisper', default='', help='path whisper-cli.exe')
    parser.add_argument('--model', default='', help='model ggml whisper')
    parser.add_argument('--lang', default='id')
    parser.add_argument('--server', default='http://127.0.0.1:8752', help='voice_server.py')
    args = parser.parse_args()

    if args.test_wav:
        model = Model(wakeword_models=[args.wake_model], inference_framework='onnx')
        data = read_wav_16k(args.test_wav)
        best, hits = detect_on_wav(model, data, args.threshold)
        print('skor maks %.3f, %d frame di atas ambang %.2f' % (best, hits, args.threshold))
        return 0

    if not args.whisper or not args.model:
        print('Butuh --whisper dan --model untuk mode mikrofon.', file=sys.stderr)
        return 1
    try:
        mic_loop(args)
    except KeyboardInterrupt:
        print('\nBerhenti.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
