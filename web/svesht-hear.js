'use strict';
/* Свещ: spoken questions. A microphone button in Chat's question box and in the search box at the top. Press it and say the
   question; it stops by itself when the person falls silent (or at a second press): the sound goes to this app's own engine (svesht/pipeline/hear.py), which turns it into text with a
   recogniser and a model on this computer, and the text is put into the box. It is never sent or searched from here: the
   person reads what was heard, corrects it, and sends it as any typed question. Speech recognition gets words wrong, so
   nothing is answered from sound alone.
   The recogniser's model is an add-on (svesht/pipeline/add_voice.py). Without it the button still shows, and pressing it says
   what is missing and where the file goes. Whatever goes wrong is said in a panel that stays until closed, not in a passing line.
   Nothing reaches the network, and the sound is not kept anywhere: not in this page after it is sent, not on disk. */
(() => {
  const RATE = 16000, MAX_MS = 20000, PIECE = 120000;   // bytes of sound per request: its JSON stays under the engine's and the window's limits
  // Recording ends by itself: SILENCE_MS after the person stops talking, or WAIT_MS in if nobody has spoken at all. A second
  // press still ends it at once. "Talking" is sound well over the room's own level, which the first moments of a recording give.
  const SILENCE_MS = 1400, WAIT_MS = 7000, LOUD = 0.012, OVER_ROOM = 3;
  const MIC = '<svg viewBox="0 0 24 24" aria-hidden="true" class="i-mic"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/></svg><svg viewBox="0 0 24 24" aria-hidden="true" class="i-stop"><rect x="6.5" y="6.5" width="11" height="11" rx="2"/></svg>';
  const SAY = { idle: 'Кажете въпроса си на глас', rec: 'Слушам. Спирам сам, когато замълчите', work: 'Разпознавам какво казахте…' };
  const media = navigator.mediaDevices, Ctx = window.AudioContext || window.webkitAudioContext;
  if (!media || !media.getUserMedia || !Ctx) return;
  const say = msg => { if (typeof toast === 'function') toast(msg) };
  const esc = t => String(t).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  let active = null;   // the one recording or recognition going on, { btn, stop, cancel }

  const status = () => fetch('/api/svesht/hear').then(r => r.ok ? r.json() : null).catch(() => null);   // asked at each press: the file may have been put in since
  const log = note => fetch('/api/svesht/hear', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ note }) }).catch(() => { });

  // A panel that stays until closed: what went wrong, or what is missing, in words a person can act on.
  function tell(title, html) {
    let p = document.querySelector('.sv-hear-note');
    if (!p) {
      p = document.createElement('div'); p.className = 'sv-hear-note'; p.setAttribute('role', 'alertdialog'); p.setAttribute('aria-labelledby', 'svHearT');
      p.innerHTML = '<button type="button" class="sv-hear-x" aria-label="Затваряне" title="Затваряне">×</button><h2 id="svHearT"></h2><div class="sv-hear-b"></div>';
      p.querySelector('.sv-hear-x').addEventListener('click', () => p.remove());
      p.addEventListener('keydown', e => { if (e.key === 'Escape') p.remove() });
      document.body.append(p);
    }
    p.querySelector('h2').textContent = title; p.querySelector('.sv-hear-b').innerHTML = html;
    p.querySelector('.sv-hear-x').focus();
  }
  const untell = () => { const p = document.querySelector('.sv-hear-note'); if (p) p.remove() };
  function missing(st) {
    const mac = /Mac/.test(navigator.userAgent || '');
    if (!st) return tell('Въпроси на глас', '<p>Свещ не успя да провери дали разпознаването на реч е налично. Затворете я и я отворете отново.</p>');
    let h = '<p>За да питате на глас, Свещ има нужда от добавка за разпознаване на реч. Тя работи без интернет, след като веднъж я сложите на компютъра.</p>';
    if (!st.model) h += `<p><b>Липсва файлът с модела</b> (547 MB):</p><ol><li>От компютър с интернет изтеглете файла <code>${esc(st.want)}</code> от <code>${esc(st.page)}</code>.</li><li>Преместете го в папката <code>${esc(st.folder)}</code>.${/Mac|Windows/.test(navigator.userAgent || '') ? ' <button type="button" class="btn plain sv-hear-open">Отваряне на папката</button>' : ''}</li><li>Натиснете микрофона отново.</li></ol>`;
    if (!st.runner) h += '<p><b>Липсва програмата за разпознаване.</b> Тази версия на Свещ още не я съдържа' + (mac ? '; ако стартирате Свещ от Terminal, инсталирайте я с <code>brew install whisper-cpp</code> и отворете Свещ отново.' : '.') + '</p>';
    tell('Въпроси на глас', h);
    const open = document.querySelector('.sv-hear-open');
    if (open) open.addEventListener('click', () => fetch('/api/svesht/hear', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ open: true }) }).catch(() => { }));
  }
  function refused(e) {
    const name = e && e.name || 'Error', mac = /Mac/.test(navigator.userAgent || '');
    log('getUserMedia ' + name + ' ' + (e && e.message || ''));
    if (name === 'NotFoundError' || name === 'OverconstrainedError') return tell('Няма микрофон', '<p>Свещ не намери микрофон на този компютър. Включете микрофон и опитайте отново.</p>');
    tell('Няма достъп до микрофона', '<p>Свещ не получи достъп до микрофона, затова не чу нищо.</p>'
      + (mac ? '<p>Отворете System Settings → Privacy &amp; Security → Microphone и разрешете достъпа за „Свещ“ (или за Terminal, ако стартирате Свещ оттам). После затворете Свещ и я отворете отново.</p>'
        : '<p>Отворете Настройки → Поверителност и защита → Микрофон и разрешете достъпа за приложенията. После опитайте отново.</p>')
      + `<p class="sv-hear-why">Причина: ${esc(name)}</p>`);
  }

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
    if (box.type === 'search') text = text.replace(/[.!…]+$/, '');   // a search is words, not a sentence: „Наводнение.“ is looked up as „Наводнение“
    const had = box.value.trim();
    box.value = had ? had + ' ' + text : text;
    box.dispatchEvent(new Event('input', { bubbles: true }));   // the box grows; the top search shows what it finds, as for typed words
    box.focus();
    try { box.setSelectionRange(box.value.length, box.value.length) } catch { }
  }

  async function record(btn, box) {
    if (active) { if (active.btn === btn) active.stop(); return }
    if (btn.dataset.state !== 'idle') return;
    untell();
    show(btn, 'work');   // asking the engine, then the system for the microphone: a second press in between does nothing
    const st = await status();
    if (!st || !st.ready) { show(btn, 'idle'); return missing(st) }
    if (typeof Speak !== 'undefined') Speak.stop();   // the app's own voice would be heard as the question
    let stream;
    try { stream = await media.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } }) }
    catch (e) { show(btn, 'idle'); return refused(e) }
    if (active || !btn.isConnected) { stream.getTracks().forEach(t => t.stop()); if (btn.isConnected) show(btn, 'idle'); return }
    const ctx = new Ctx(), src = ctx.createMediaStreamSource(stream), tap = ctx.createScriptProcessor(4096, 1, 1), mute = ctx.createGain();
    const chunks = []; let gone = false;
    mute.gain.value = 0;   // the tap has to lead somewhere to run; nothing is played back
    let room = null, spoke = 0, lastVoice = 0;   // the room's level; when speech began and was last heard, in ms of sound
    tap.onaudioprocess = e => {
      const d = e.inputBuffer.getChannelData(0);
      chunks.push(new Float32Array(d));
      let sum = 0; for (let i = 0; i < d.length; i++) sum += d[i] * d[i];
      const level = Math.sqrt(sum / d.length), at = chunks.length * d.length / ctx.sampleRate * 1000;
      room = room === null ? level : Math.min(room * 1.02 + 1e-5, Math.max(level, 1e-5));   // follows the quietest moments, and creeps up so a noise that stays becomes the room
      if (level > Math.max(LOUD, room * OVER_ROOM)) { if (!spoke) spoke = at; lastVoice = at }
      if (spoke ? at - lastVoice > SILENCE_MS : at > WAIT_MS) stop();
    };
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
        else if (d) tell('Не чух нищо', '<p>Микрофонът не улови глас. Говорете по-близо до него и опитайте отново. Ако пак не стане, проверете в настройките на компютъра кой микрофон е избран и дали не е заглушен.</p>');
      } catch (e) { if (!gone) tell('Не успях да разпозная казаното', `<p>Разпознаването на реч не се справи. Опитайте отново или напишете въпроса.</p><p class="sv-hear-why">Причина: ${esc(e && e.message || 'грешка')}</p>`) }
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
    for (const f of document.querySelectorAll('form.bigsearch')) { const box = f.querySelector('input'); add(f, box, box && box.nextElementSibling) }   // the large search box of a page (Наръчници, search, Уикипедия)
  }
  const start = async () => {
    const st = await status();
    if (!st) return;   // an engine without this part: no button
    document.documentElement.classList.add('sv-hears');
    place();
    new MutationObserver(place).observe(document.body, { childList: true, subtree: true });
  };
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();
