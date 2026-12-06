/* Voice Assistant - logika */
(function () {
  'use strict';

  const $ = (sel) => document.querySelector(sel);
  const logEl = $('#log');
  const micBtn = $('#micBtn');
  const textInput = $('#textInput');
  const sendBtn = $('#sendBtn');
  const speakToggle = $('#speakToggle');
  const statusText = $('#statusText');
  const led = $('#led');

  let busy = false;
  let recognition = null;
  let listening = false;

  let toastTimer = null;
  function toast(message, isError) {
    const el = $('#toast');
    el.textContent = message;
    el.classList.toggle('error', !!isError);
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 2600);
  }

  function addBubble(text, cls) {
    const el = document.createElement('div');
    el.className = 'bubble ' + cls;
    el.textContent = text;
    logEl.appendChild(el);
    logEl.scrollTop = logEl.scrollHeight;
    return el;
  }

  // ---------------- STT (Web Speech API) ----------------
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.lang = 'id-ID';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event) => {
      const text = event.results[0][0].transcript.trim();
      if (text) ask(text);
    };
    recognition.onerror = (event) => {
      toast('Mikrofon: ' + event.error, true);
    };
    recognition.onend = () => {
      listening = false;
      micBtn.classList.remove('listening');
    };

    micBtn.addEventListener('click', () => {
      if (listening) {
        recognition.stop();
        return;
      }
      try {
        recognition.start();
        listening = true;
        micBtn.classList.add('listening');
      } catch (err) {
        toast('Tidak bisa memulai mikrofon', true);
      }
    });
  } else {
    micBtn.addEventListener('click', () => {
      toast('Browser ini tidak mendukung mikrofon - ketik saja di bawah', true);
      textInput.focus();
    });
  }

  // ---------------- tanya & jawab ----------------
  async function ask(text) {
    if (busy) { toast('Tunggu jawaban sebelumnya…', true); return; }
    busy = true;
    addBubble(text, 'user');
    const thinking = addBubble('…', 'thinking');

    try {
      const res = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      });
      const data = await res.json();
      thinking.remove();
      if (!res.ok || !data.ok) throw new Error(data.message || 'HTTP ' + res.status);

      const bubble = addBubble(data.answer, 'assistant');
      const note = document.createElement('span');
      note.className = 'small';
      note.textContent = data.model;
      bubble.appendChild(note);

      if (speakToggle.checked) {
        fetch('/api/speak', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: data.answer }),
        }).catch(() => {});
      }
    } catch (err) {
      thinking.remove();
      addBubble('Gagal: ' + err.message, 'error');
    } finally {
      busy = false;
    }
  }

  function submitText() {
    const text = textInput.value.trim();
    if (!text) return;
    textInput.value = '';
    ask(text);
  }
  sendBtn.addEventListener('click', submitText);
  textInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') submitText(); });

  // ---------------- info ----------------
  (async function init() {
    try {
      const info = await fetch('/api/info', { cache: 'no-store' }).then((r) => r.json());
      led.className = 'led' + (info.models && info.models.length ? ' on' : '');
      statusText.textContent = info.models && info.models.length
        ? 'model: ' + info.models[0] + ' · TTS PC · STT browser'
        : 'tidak ada model Ollama - pasang model dulu';
    } catch (err) {
      statusText.textContent = 'server tidak merespons';
    }
  })();
})();
