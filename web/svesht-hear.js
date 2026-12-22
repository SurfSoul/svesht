'use strict';
/* Свещ: spoken questions. A microphone button in Chat's question box and in the search box at the top. Press it, say the
   question, press it again: the sound goes to this app's own engine (svesht/pipeline/hear.py), which turns it into text with a
   recogniser and a model on this computer, and the text is put into the box. It is never sent or searched from here: the
   person reads what was heard, corrects it, and sends it as any typed question. Speech recognition gets words wrong, so
   nothing is answered from sound alone.
   The button shows only when the engine says the recogniser and its model are here (an add-on: svesht/pipeline/add_voice.py).
   Nothing reaches the network, and the sound is not kept anywhere: not in this page after it is sent, not on disk. */
(() => {
  const RATE = 16000, MAX_MS = 20000, PIECE = 120000;   // bytes of sound per request: its JSON stays under the engine's and the window's limits
  const MIC = '<svg viewBox="0 0 24 24" aria-hidden="true" class="i-mic"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/></svg><svg viewBox="0 0 24 24" aria-hidden="true" class="i-stop"><rect x="6.5" y="6.5" width="11" height="11" rx="2"/></svg>';
  const SAY = { idle: 'Кажете въпроса си на глас', rec: 'Слушам. Натиснете, за да спра', work: 'Разпознавам какво казахте…' };
  const media = navigator.mediaDevices, Ctx = window.AudioContext || window.webkitAudioContext;
  if (!media || !media.getUserMedia || !Ctx) return;
  const say = msg => { if (typeof toast === 'function') toast(msg) };
  let ready = null, active = null;   // active: the one recording or recognition going on, { btn, cancel }

  const check = () => ready = ready || fetch('/api/svesht/hear').then(r => r.ok ? r.json() : {}).then(d => !!d.ready).catch(() => false);

  function b64(bytes) {
    let s = '';
    for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(s);
  }
  // What the microphone gave, at its own rate, as 16 kHz 16-bit mono: the form the recogniser reads.
  async function pcm16(chunks, rate) {
    const n = chunks.reduce((a, c) => a + c.length, 0);
    if (!n) return new Uint8Array(0);
    const off = new (window.OfflineAudioContext || window.webkitOfflineAudioContext)(1, Math.max(1, Math.ceil(n * RATE / rate)), RATE);
    const buf = off.createBuffer(1, n, rate), ch = buf.getChannelData(0);
    let at = 0; for (const c of chunks) { ch.set(c, at); at += c.length }
    const src = off.createBufferSource(); src.buffer = buf; src.connect(off.destination); src.start();
    const out = (await off.startRendering()).getChannelData(0), pcm = new DataView(new ArrayBuffer(out.length * 2));
    for (let i = 0; i < out.length; i++) pcm.setInt16(i * 2, Math.max(-32768, Math.min(32767, Math.round(out[i] * 32767))), true);
    return new Uint8Array(pcm.buffer);
  }
  async function send(bytes, alive) {
    const id = Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2, '0')).join('');
    for (let at = 0; ; at += PIECE) {
      const last = at + PIECE >= bytes.length;
      const r = await fetch('/api/svesht/hear', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, data: b64(bytes.subarray(at, at + PIECE)), last }) });
      if (!alive()) return null;
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.error || 'error');
      if (last) return d;
    }
  }

  function show(btn, state) {
    btn.dataset.state = state; btn.title = SAY[state]; btn.setAttribute('aria-label', SAY[state]);
    btn.classList.toggle('reading', state === 'rec');   // the stop square, as on Read aloud
    btn.disabled = state === 'work';
  }
  function put(box, text) {
    const had = box.value.trim();
    box.value = had ? had + ' ' + text : text;
    box.dispatchEvent(new Event('input', { bubbles: true }));   // the box grows; the top search shows what it finds, as for typed words
    box.focus();
    try { box.setSelectionRange(box.value.length, box.value.length) } catch { }
  }

  async function record(btn, box) {
    if (active) { if (active.btn === btn) active.stop(); return }
    if (typeof Speak !== 'undefined') Speak.stop();   // the app's own voice would be heard as the question
    let stream;
    try { stream = await media.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } }) }
    catch { return say('Свещ няма достъп до микрофона. Разрешете го в настройките на компютъра и опитайте отново.') }
    const ctx = new Ctx(), src = ctx.createMediaStreamSource(stream), tap = ctx.createScriptProcessor(4096, 1, 1), mute = ctx.createGain();
    const chunks = []; let gone = false;
    mute.gain.value = 0;   // the tap has to lead somewhere to run; nothing is played back
    tap.onaudioprocess = e => chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    src.connect(tap); tap.connect(mute); mute.connect(ctx.destination);
    const close = () => { clearTimeout(timer); tap.onaudioprocess = null; try { src.disconnect(); tap.disconnect() } catch { } stream.getTracks().forEach(t => t.stop()); ctx.close().catch(() => { }) };
    const end = () => { active = null; document.removeEventListener('keydown', onKey); if (btn.isConnected) show(btn, 'idle') };
    const cancel = () => { if (gone) return; gone = true; close(); end() };
    const onKey = e => { if (e.key === 'Escape') cancel() };   // Escape: nothing is sent
    const stop = async () => {
      if (gone || btn.dataset.state !== 'rec') return;
      close(); show(btn, 'work');
      try {
        const d = await send(await pcm16(chunks.splice(0), ctx.sampleRate), () => !gone && btn.isConnected);
        if (gone) return;
        if (d && d.text) { put(box, d.text); say('Проверете какво чух и го поправете, преди да изпратите.') }
        else if (d) say('Не чух нищо. Опитайте отново, по-близо до микрофона.');
      } catch { if (!gone) say('Не успях да разпозная казаното. Опитайте отново или напишете въпроса.') }
      if (!gone) { gone = true; end() }
    };
    const timer = setTimeout(stop, MAX_MS);
    active = { btn, stop, cancel };
    document.addEventListener('keydown', onKey);
    show(btn, 'rec');
  }

  function add(row, box, before) {
    if (!row || !box || row.querySelector('.sv-mic')) return;
    const btn = document.createElement('button');
    btn.type = 'button'; btn.className = 'sv-mic'; btn.innerHTML = MIC;
    show(btn, 'idle');
    btn.addEventListener('click', () => record(btn, box));
    if (before) row.insertBefore(btn, before); else row.append(btn);
  }
  function place() {
    if (active && !active.btn.isConnected) active.cancel();   // the page with the button is gone: stop listening
    add(document.querySelector('#composer .comp-row'), document.getElementById('chatIn'), document.getElementById('sendBtn'));
    add(document.getElementById('topSearch'), document.getElementById('topQ'), null);
  }
  const start = async () => {
    if (!(await check())) return;
    document.documentElement.classList.add('sv-hears');
    place();
    new MutationObserver(place).observe(document.body, { childList: true, subtree: true });
  };
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();
