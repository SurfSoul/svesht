'use strict';
/* Свещ: „Добавки“, the page where a person chooses what to download while there is internet: the Bulgarian Wikipedia and the
   speech model for spoken questions (the map of Bulgaria is shown as coming). It opens by itself at the first start, once, and
   stays in the sidebar afterwards. The guides are already in the app and need none of this.
   This page asks only this app's own engine (svesht/pipeline/extras.py). The engine reaches the network only after the person
   presses „Изтегляне“, only for the files ticked, and only through the app's one download module. Opening the page, or the
   app, contacts nobody. */
window.SveshtExtras = (() => {
  const MONTHS = ['януари', 'февруари', 'март', 'април', 'май', 'юни', 'юли', 'август', 'септември', 'октомври', 'ноември', 'декември'];
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = (n, d) => n.toFixed(d).replace('.', ',');
  const gb = b => b >= 995e6 ? num(b / 1e9, 1) + ' GB' : b >= 1e8 ? num(b / 1e9, 2) + ' GB' : Math.max(1, Math.round(b / 1e6)) + ' MB';
  const mb = b => b >= 995e6 ? num(b / 1e9, 2) + ' GB' : Math.round(b / 1e6) + ' MB';   // progress: a figure that moves
  const ITEMS = {
    map: { name: 'Карта на България', from: 'хранилището на Свещ (downloads.svesht.bg)', about: it => 'Пътища, селища, болници, аптеки и чешми, без интернет.' + (it.installed_size && !it.installed ? ` На диска заема ${gb(it.installed_size)}.` : '') },
    wikipedia: { name: 'Уикипедия на български', from: 'Kiwix (mirror.download.kiwix.org)',
      about: it => 'Всички статии, без снимки.' + (it.date && MONTHS[+it.date.slice(5) - 1] ? ` Копие от ${MONTHS[+it.date.slice(5) - 1]} ${it.date.slice(0, 4)} г.` : '') },
    videos: { name: 'Видеоклипове', from: 'хранилището на Свещ (downloads.svesht.bg)',
      about: () => 'Кратки филми на български за първа помощ. Под всеки са посочени авторът и лицензът.' },
    voice: { name: 'Въпроси на глас', from: 'Hugging Face (huggingface.co)',
      about: () => 'Казвате въпроса си на глас в Чата и в търсенето. Речта се разпознава на този компютър.' },
  };
  const ERRORS = {
    network: e => e.intercepted ? 'Мрежата, в която сте, се намесва в защитената връзка, затова Свещ спря изтеглянето. Това се случва в някои офиси, училища и хотели. Опитайте от друга мрежа, например през телефона си.'
      : 'Връзката прекъсна. Проверете интернета и опитайте отново. Изтегленото дотук е запазено.',
    unreachable: e => `Свещ не успя да се свърже с ${esc(e.host || 'сървъра')}. Проверете интернета. Възможно е и мрежата, в която сте, да спира този адрес.`,
    server: () => 'Сървърът е зает. Опитайте отново по-късно. Изтегленото дотук е запазено.',
    no_space: e => 'Няма достатъчно място на диска.' + (e.need && e.free != null ? ` Нужни са ${gb(e.need)}, а свободни са ${gb(e.free)}.` : '') + ' Освободете място или изберете по-малко.',
    checksum: () => 'Изтегленият файл не съвпада с очаквания и беше изтрит. Нищо не е променено. Опитайте отново.',
    bad_file: () => 'Изтегленият файл не е това, което трябва да бъде, и беше изтрит. Нищо не е променено. Опитайте отново.',
    disk: () => 'Файлът не можа да бъде записан на диска. Проверете диска и опитайте отново.',
  };
  const get = () => fetch('/api/svesht/extras', { cache: 'no-store' }).then(r => r.ok ? r.json() : null).catch(() => null);
  const post = body => fetch('/api/svesht/extras', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(r => r.ok ? r.json() : null).catch(() => null);
  const home = () => { location.hash = '#/guides'; location.reload() };   // a fresh start of the page: the sidebar and search learn what has arrived

  let picked = null;   // ids ticked on this visit; null until the list is first drawn
  let speed = null;    // { at, done, rate } for the time left

  function left(job) {
    const now = Date.now();
    if (!speed || job.done < speed.done) speed = { at: now, done: job.done, rate: 0 };
    else if (now - speed.at >= 3000) {
      const r = (job.done - speed.done) / ((now - speed.at) / 1000);
      speed = { at: now, done: job.done, rate: speed.rate ? speed.rate * 0.6 + r * 0.4 : r };
    }
    if (!speed.rate || speed.rate < 1000) return '';
    const s = (job.total - job.done) / speed.rate;
    return s < 90 ? ' · остава около минута' : s < 5400 ? ` · остават около ${Math.round(s / 60)} минути` : ` · остават около ${num(s / 3600, 1)} часа`;
  }

  function rows(st, locked) {
    const row = it => {
      const t = ITEMS[it.id];
      if (!t) return '';
      const can = !it.soon && !it.installed && !locked;
      const on = it.installed || (!it.soon && picked.has(it.id));
      const note = it.installed ? 'Вече е на този компютър' : it.soon ? 'Скоро' : gb(it.size);
      return `<label class="sv-ex-row${can ? '' : ' off'}"><input type="checkbox" data-id="${esc(it.id)}"${on ? ' checked' : ''}${can ? '' : ' disabled'}>
        <span class="sv-ex-t"><b>${esc(t.name)}</b><small>${esc(t.about(it))}</small></span><span class="sv-ex-s">${esc(note)}</span></label>`;
    };
    return `<label class="sv-ex-row off"><input type="checkbox" checked disabled><span class="sv-ex-t"><b>Наръчници</b><small>Практическите наръчници на Свещ, с търсене и чат.</small></span><span class="sv-ex-s">Вече са на този компютър</span></label>`
      + st.items.map(row).join('');
  }

  function body(st, first) {
    const job = st.job, state = job.state;
    const open = st.items.filter(it => !it.soon && !it.installed);
    if (picked === null) picked = new Set(state === 'idle' || state === 'done' ? [] : (job.ids || []));
    const chosen = open.filter(it => picked.has(it.id)), size = chosen.reduce((a, it) => a + it.size, 0);
    const tight = st.free != null && chosen.length && size + st.spare > st.free;
    let panel;
    if (state === 'running') {
      const pct = job.total ? Math.min(100, job.done / job.total * 100) : 0, name = ITEMS[job.item] ? ITEMS[job.item].name : '';
      const line = job.waiting ? `Сървърът е зает. Нов опит след ${job.waiting} секунди.`
        : job.phase === 'verifying' ? 'Проверка на изтегленото дотук…'
        : job.phase === 'installing' ? 'Инсталиране…'
        : job.total ? `${mb(job.done)} от ${mb(job.total)}${left(job)}` : 'Свързване…';
      panel = `<div class="sv-ex-job" role="status"><b>Изтегляне${name ? ': ' + esc(name) : ''}</b>
        <div class="sv-ex-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(pct)}"><i style="width:${pct.toFixed(1)}%"></i></div>
        <p>${line}</p><p class="small muted">Можете да четете наръчниците, докато тече изтеглянето. Не затваряйте Свещ.</p>
        <div class="sv-ex-acts"><button type="button" class="btn plain" data-act="stop">Пауза</button></div></div>`;
    } else if (state === 'done') {
      panel = `<div class="sv-ex-job" role="status"><b>Готово</b><p>Изтегленото вече е на този компютър и работи без интернет.</p>
        <div class="sv-ex-acts"><button type="button" class="btn" data-act="home">Към наръчниците</button></div></div>`;
    } else {
      const msg = state === 'stopped' ? '<p class="sv-ex-msg">Изтеглянето е на пауза. Изтегленото дотук е запазено.</p>'
        : state === 'failed' ? `<p class="sv-ex-msg warn" role="alert">${(ERRORS[job.error && job.error.code] || ERRORS.network)(job.error || {})}</p>` : '';
      const go = state === 'stopped' ? 'Продължаване' : state === 'failed' ? 'Опитайте отново' : 'Изтегляне';
      panel = !open.length ? '<p class="sv-ex-msg">Всичко налично вече е на този компютър.</p>'
        : `${msg}<p class="sv-ex-sum">${chosen.length ? `Избрано: ${gb(size)}.` : 'Отметнете какво искате да изтеглите.'}${st.free != null ? ` Свободно място на диска: ${gb(st.free)}.` : ''}${
          tight ? ' <b>Мястото няма да стигне.</b>' : ''}</p>
        <div class="sv-ex-acts"><button type="button" class="btn" data-act="start"${chosen.length && !tight ? '' : ' disabled'}>${go}</button>${
          first ? '<button type="button" class="btn plain" data-act="skip">Не сега</button>' : ''}</div>`;
    }
    const sources = open.filter(it => ITEMS[it.id] && ITEMS[it.id].from).map(it => `${ITEMS[it.id].name}: от ${ITEMS[it.id].from}`).join('; ');
    return `<h1>${first ? 'Какво да изтегля?' : 'Добавки'}</h1>
  <p class="lead">Наръчниците вече са на този компютър и работят без интернет. Докато имате интернет, можете да добавите още. След изтеглянето всичко работи офлайн.</p>
  <div class="sv-ex-list">${rows(st, state === 'running')}</div>
  ${panel}
  <p class="small muted sv-ex-fine">Свещ се свързва с интернет само когато натиснете „Изтегляне“, и то само за отметнатите файлове${sources ? ' (' + esc(sources) + ')' : ''}. Преди това проверява на svesht.bg дали списъкът с файлове е обновен. Тези сървъри виждат вашия IP адрес, както при всяко изтегляне. Свещ не изпраща нищо друго за вас или за компютъра.${
    first ? ' По-късно ще намерите тази страница в менюто, под „Добавки“.' : ''}</p>`;
  }

  async function page(ctx) {
    const first = ctx.q.has('first');
    ctx.setTitle(first ? '' : 'Добавки');
    picked = null; speed = null;
    const root = document.createElement('section');
    root.className = 'sv-extras';
    ctx.main.replaceChildren(root);
    document.querySelectorAll('.side-nav [data-nav="extras"]').forEach(a => a.setAttribute('aria-current', 'page'));
    let st = await get(), timer = null, sig = '';
    if (ctx.stale()) return;
    const alive = () => root.isConnected && location.hash.startsWith('#/extras');
    const draw = () => {
      if (!st) { root.innerHTML = '<h1>Добавки</h1><p>Свещ не успя да провери какво е налично. Затворете я и я отворете отново.</p>'; return }
      const html = body(st, first);
      if (html === sig) return;                      // nothing changed: the focus and the ticks stay where they are
      const act = document.activeElement && root.contains(document.activeElement) ? document.activeElement.dataset.act || document.activeElement.dataset.id : null;
      sig = html; root.innerHTML = html;
      const again = act && root.querySelector(`[data-act="${act}"], [data-id="${act}"]`);
      if (again && !again.disabled) again.focus();
    };
    const poll = async () => {
      timer = null;
      if (!alive()) return;
      const next = await get();
      if (!alive()) return;
      if (next) st = next;
      draw();
      if (st && st.job.state === 'running') timer = setTimeout(poll, 1000);
    };
    root.addEventListener('change', e => {
      const id = e.target && e.target.dataset && e.target.dataset.id;
      if (!id) return;
      if (e.target.checked) picked.add(id); else picked.delete(id);
      draw();
    });
    root.addEventListener('click', async e => {
      const b = e.target.closest && e.target.closest('[data-act]');
      if (!b || b.disabled) return;
      const act = b.dataset.act;
      if (act === 'home') return home();
      if (act === 'skip') { await post({ seen: true }); location.hash = '#/guides'; return }
      b.disabled = true;
      const next = await post(act === 'stop' ? { stop: true } : { start: [...picked] });
      if (next) st = next;
      speed = null;
      draw();
      if (!timer) timer = setTimeout(poll, act === 'stop' ? 300 : 1000);
    });
    draw();
    if (st && st.job.state === 'running') timer = setTimeout(poll, 1000);
  }

  // The sidebar row, and the first start: once, when this library is Свещ's and something can still be added.
  function nav() {
    const about = document.querySelector('.side-nav [data-nav="about"]');
    if (!about || document.querySelector('.side-nav [data-nav="extras"]')) return;
    const a = document.createElement('a');
    a.className = about.className; a.href = '#/extras'; a.dataset.nav = 'extras'; a.tabIndex = -1; a.setAttribute('aria-label', 'Добавки');
    a.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11M7.5 11 12 15.5 16.5 11M5 19.5h14"/></svg><span>Добавки</span>';
    about.before(a);
  }
  async function begin() {
    if (!window.Svesht) return;
    await Svesht.ready;
    if (!document.documentElement.classList.contains('svesht')) return;   // another library: upstream's interface as it is
    nav();
    if (!/^#?\/?(guides)?$/.test(location.hash.replace(/^#\//, ''))) return;   // the person opened a page by its address: leave them there
    const st = await get();
    if (st && st.first && /^(#\/?(guides)?)?$/.test(location.hash)) location.replace('#/extras?first');
  }
  if (document.body) begin(); else document.addEventListener('DOMContentLoaded', begin);
  return { page };
})();
