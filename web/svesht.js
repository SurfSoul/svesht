'use strict';
/* Свещ's own layer over the Lastbook interface, kept in one file so upstream's files change by a line each and merges stay cheap:
   - Home, Chat's first screen and About for a library that holds Свещ's guides (app.js and chat.js ask for them through window.Svesht);
   - sidebar rows for sections this library has nothing in (videos, a map of Bulgaria) stay hidden;
   - Bulgarian for the interface text upstream has not yet moved into its catalogue (translations/desktop/bg.json): whole strings
     only, never the library's own pages or the answers in Chat. When upstream gives a string a catalogue key, delete it here.
   Nothing here reaches the network: every request is to this app's own engine. */
window.Svesht = (() => {
  const OWN = 'Свещ: собствени наръчници';   // make_library.py's OWN_COLLECTION
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const bulgarian = () => { const n = document.querySelector('[data-i18n="nav.guides"]'); return !n || /[а-я]/i.test(n.textContent) };
  const STAR = '<svg viewBox="0 0 15 15" aria-hidden="true" class="sv-star"><path d="M7 0h1v1H7zM6 1h1v1H6zM8 1h1v1H8zM5 2h1v1H5zM9 2h1v1H9zM4 3h1v1H4zM10 3h1v1h-1zM3 4h1v1H3zM11 4h1v1h-1zM2 5h1v1H2zM12 5h1v1h-1zM1 6h1v1H1zM13 6h1v1h-1zM0 7h1v1H0zM14 7h1v1h-1zM1 8h1v1H1zM13 8h1v1h-1zM2 9h1v1H2zM12 9h1v1h-1zM3 10h1v1H3zM11 10h1v1h-1zM4 11h1v1H4zM10 11h1v1h-1zM5 12h1v1H5zM9 12h1v1H9zM6 13h1v1H6zM8 13h1v1H8zM7 14h1v1H7zM7 4h1v1H7zM6 5h1v1H6zM8 5h1v1H8zM5 6h1v1H5zM9 6h1v1H9zM4 7h1v1H4zM10 7h1v1h-1zM5 8h1v1H5zM9 8h1v1H9zM6 9h1v1H6zM8 9h1v1H8zM7 10h1v1H7zM7 7h1v1H7z" fill="currentColor" stroke="none"/></svg>';

  // ---- the guides of this library: one entry per guide, its sections in order
  let guidesOnce = null;
  function guides(api) {
    return guidesOnce = guidesOnce || (async () => {
      const rows = [];
      for (let off = 0; off < 3000; off += 60) {
        const d = await api('/api/collection?name=' + encodeURIComponent(OWN) + '&offset=' + off);
        rows.push(...d.items);
        if (!d.more) break;
      }
      const by = new Map();
      for (const r of rows) {
        const m = /^documents\/svesht\/([a-z0-9-]+)\/(\d+)\.html$/.exec(r.path || '');
        if (!m) continue;
        if (!by.has(m[1])) by.set(m[1], []);
        by.get(m[1]).push({ n: +m[2], id: r.id, title: r.title });
      }
      const list = [...by.values()].map(parts => {
        parts.sort((a, b) => a.n - b.n);
        return { title: parts[0].title, id: parts[0].id, sections: parts.slice(1).map(p => ({ id: p.id, title: p.title.replace(parts[0].title + ': ', '') })) };
      });
      return list.sort((a, b) => a.title.localeCompare(b.title, 'bg'));
    })().catch(() => { guidesOnce = null; return [] });
  }

  // ---- Home: the guides, search and 112. False when this library has none of Свещ's guides: upstream's home shows instead.
  async function home(ctx) {
    const list = await guides(ctx.api);
    if (!list.length || ctx.stale()) return !!list.length;
    ctx.setTitle('');
    ctx.main.innerHTML = `
  <section class="hero">
    <h1>Наръчници</h1>
    <p class="lead">Практически наръчници на български за дните без ток, вода или интернет. Търсете с ваши думи или изберете наръчник.</p>
    <form class="bigsearch" id="svQF" role="search"><label class="sr" for="svQ">Търсене в библиотеката</label>
      <input id="svQ" type="search" autocomplete="off" placeholder="Например: как да пречистя вода" enterkeyhint="search"><button class="btn">Търсене</button></form>
  </section>
  <p class="sv-112"><b>112</b><span>При спешен случай се обадете на 112. Наръчниците не са проверени от специалист и не заместват помощта на обучен човек.</span></p>
  <div class="needs sv-guides">${list.map(g => `<a class="need" href="#/read/${esc(g.id)}"><span class="ico">${STAR}</span><b>${esc(g.title)}</b><small>${g.sections.slice(0, 4).map(s => esc(s.title)).join(' · ')}${g.sections.length > 4 ? ' …' : ''}</small></a>`).join('')}</div>
  <div class="banners"><a class="banner chatb" href="#/ask"><span class="ico">${STAR}</span><span><b>Попитайте библиотеката</b><small>Отговор с дословни цитати от наръчниците и връзка към страницата</small></span></a></div>`;
    ctx.main.querySelector('#svQF').addEventListener('submit', e => {
      e.preventDefault();
      location.hash = '#/search?q=' + encodeURIComponent(ctx.main.querySelector('#svQ').value.trim());
    });
    return true;
  }

  // ---- Chat's first screen: questions the guides answer, asked in Bulgarian. Null: upstream's cards show.
  const QUESTIONS = [
    ['Питейна вода', 'Как да пречистя вода за пиене?'],
    ['Спиране на тока', 'Колко време издържа храната в хладилника без ток?'],
    ['Първа помощ', 'Какво да направя при изгаряне?'],
    ['Студ', 'Как да се стопля, когато няма отопление?'],
    ['Земетресение', 'Какво да правя по време на земетресение?'],
    ['Наводнение', 'Какво да правя при наводнение?'],
  ];
  let hasGuides = false;
  function chatHome() {
    if (!hasGuides) return null;
    return `<p class="ask-safe">Работи на този компютър. Въпросите ви не излизат от него.</p>
      <h2 class="ask-h">Започнете оттук</h2>
      <div class="ask-cards">${QUESTIONS.map(([t, q]) => `<button class="ask-card" data-start="${esc(q)}"><span class="ink-tile sv-tile">${STAR}</span><span class="ac-t"><b>${esc(t)}</b><span>${esc(q)}</span></span></button>`).join('')}</div>
      <p class="small muted">При спешен случай се обадете на 112.</p>`;
  }

  // ---- About: what this library is. False: upstream's page shows.
  async function about(ctx) {
    const list = await guides(ctx.api);
    if (!list.length || ctx.stale()) return !!list.length;
    ctx.setTitle('За приложението');
    ctx.main.innerHTML = `<h1>За Свещ</h1>
  <p class="lead">Свещ е безплатна офлайн библиотека на български за дните без ток, вода или интернет. Работи без интернет, без акаунт и без пари.</p>
  <h2>Какво има вътре</h2>
  <p>${list.length} ${list.length === 1 ? 'наръчник' : 'наръчника'}, написани от Свещ: ${list.map(g => `<a href="#/read/${esc(g.id)}">${esc(g.title)}</a>`).join(', ')}.</p>
  <h2>Откъде са текстовете</h2>
  <p>Наръчниците са собствен текст на Свещ. Всяко число и всяка мярка за безопасност са сверени с източник, посочен в края на страницата. Първо търсим български институции.</p>
  <h2>Какво не е Свещ</h2>
  <p>Съдържанието не е проверено от медицински специалисти и не замества помощта на обучен човек. При спешен случай се обадете на 112.</p>
  <p>Чатът отговаря с дословни цитати от наръчниците. Когато в библиотеката няма отговор, той го казва.</p>
  <h2>Поверителност</h2>
  <p>Без реклами, без акаунти, без събиране на данни. Всичко остава на този компютър.</p>
  <h2>Отворен код</h2>
  <p>Свещ е с отворен код и е изграден върху Lastbook. И двете са с лиценз MIT.</p>`;
    return true;
  }

  // ---- sections with nothing in them stay out of the sidebar
  async function trimNav() {
    const get = u => fetch(u, { cache: 'no-store' }).then(r => r.ok ? r.json() : null).catch(() => null);
    const hide = name => { hiddenNav.add(name); document.querySelectorAll(`[data-nav="${name}"]`).forEach(a => { a.hidden = true }) };
    const [videos, map, own] = await Promise.all([get('/api/videos'), get('/api/map/info'),
      get('/api/collection?name=' + encodeURIComponent(OWN) + '&offset=0')]);
    hasGuides = !!(own && own.items && own.items.length);
    if (!hasGuides) return;                                      // another library: upstream's interface as it is
    document.documentElement.classList.add('svesht');
    if (Array.isArray(videos) && !videos.some(r => r.count)) hide('videos');
    if (map && !(map.meta && Object.keys(map.meta).length)) hide('map');   // no map set installed: upstream would draw its US base map
  }

  // ---- Bulgarian for interface text outside the catalogue. Exact strings; patterns for the few with a name or a count inside.
  const TEXT = {
    'Chat': 'Чат', 'Chats': 'Чатове', 'New chat': 'Нов чат', 'New': 'Нов', 'No chats yet.': 'Още няма чатове.',
    'Keep chat history on this device': 'Пазене на чатовете на това устройство',
    'Chats stay on this device. Nothing is sent anywhere except this computer’s own assistant.': 'Чатовете остават на това устройство. Нищо не се изпраща никъде.',
    'What do you need to know?': 'Какво искате да знаете?',
    'Answers from the guides, manuals and videos on this computer, with the page or video moment for each point.': 'Отговори от наръчниците на този компютър, с връзка към страницата за всяко твърдение.',
    'Answers are built only from the manuals, guides and video transcripts on this computer — with the exact page or video moment for each point.': 'Отговорите са само от наръчниците на този компютър, с връзка към точната страница.',
    'It reads text only: it can’t see inside videos without captions, scanned pages without text, or raw map files. It tells you when the library has nothing on a question.': 'Чете само текст. Когато в библиотеката няма отговор, го казва.',
    'Your question': 'Вашият въпрос', 'Ask a question…': 'Задайте въпрос…', 'Ask a question...': 'Задайте въпрос…', 'Send': 'Изпращане', 'Stop': 'Спиране',
    'Conversations': 'Разговори', 'Conversation': 'Разговор',
    'The assistant is offline; you will get matching pages instead': 'Без ИИ модел: ще получите цитати от наръчниците',
    'Explain this page in simple words': 'Обяснете тази страница с прости думи', 'What are the warnings on this page?': 'Какви са предупрежденията на тази страница?',
    'What should I do first?': 'Какво да направя първо?', 'What are the most important warnings?': 'Кои са най-важните предупреждения?',
    'Results': 'Резултати', 'Everything': 'Всичко', 'Manuals & pages': 'Наръчници и страници', 'Videos': 'Видеоклипове', 'Encyclopedias': 'Енциклопедии',
    'Most relevant pages': 'Най-подходящи страници', 'Matched by your words': 'Намерени по вашите думи', 'In the manuals and saved pages': 'В наръчниците',
    'Reference': 'Справка', '· Reference': '· Справка', 'Saved web page': 'Страница', 'Describe it in everyday words': 'Опишете го с обикновени думи', 'Show': 'Показване',
    'Show more': 'Още', 'Try fewer words, or another word for the same thing.': 'Опитайте с по-малко думи или с друга дума за същото.',
    'Keep a note of this': 'Запазване на бележка', 'Things I couldn’t find': 'Неща, които не намерих', '. Nothing is sent anywhere.': '. Нищо не се изпраща никъде.',
    'Saved': 'Запазени', 'Kept on this device only.': 'Пазят се само на това устройство.', 'Nothing saved yet': 'Още няма нищо запазено',
    'Choose Save on any page, video, article or answer to keep it here.': 'Изберете „Запазване“ на страница или отговор, за да ги намерите тук.',
    'Recently opened': 'Наскоро отворени', 'Pages you open will appear here.': 'Страниците, които отваряте, ще се появят тук.',
    'Save': 'Запазване', 'Print': 'Печат', 'Back': 'Назад', 'Library': 'Библиотека', 'Search': 'Търсене', 'Search results': 'Резултати от търсенето',
    'Ask about this page': 'Попитайте за тази страница', 'Ask about this': 'Попитайте за това', 'Page': 'Страница', 'Source': 'Източник', 'Open': 'Отваряне',
    'This page could not be opened': 'Страницата не може да бъде отворена', 'This item is not in the library catalog.': 'Това го няма в каталога на библиотеката.',
    'Copy': 'Копиране', 'Copied': 'Копирано', 'Listen': 'Слушане', 'Delete': 'Изтриване', 'Cancel': 'Отказ', 'Close': 'Затваряне', 'Sources': 'Източници',
    'Text only': 'Само текст', 'About this source': 'За този източник', 'Publisher': 'Издател', 'Kind': 'Вид', 'Note': 'Бележка', 'Details': 'Подробности',
    'Reference · Saved web page': 'Справка · страница', 'Open the original file': 'Отваряне на оригиналния файл', 'How to show it': 'Как да се показва',
    'Ask': 'Попитайте', 'Show or hide the source details': 'Показване или скриване на подробностите за източника',
    'A reference copy, not advice checked for your situation. Check the date; older material can conflict with current guidance.': 'Справочен текст, а не съвет, проверен за вашия случай. При спешен случай се обадете на 112.',
    'Pages consulted': 'Прегледани страници', 'Lastbook needs JavaScript.': 'Свещ има нужда от JavaScript.',
  };
  Object.assign(TEXT, {   // Chat's list, legend and answer tools; the Saved and not-found pages
    'Delete all chats': 'Изтриване на всички разговори', 'Delete this chat': 'Изтриване на разговора', 'Send': 'Изпращане', 'Saved': 'Запазени',
    'linked to a page or video': 'свързано със страница от библиотеката', 'dotted': 'с точки', 'the model’s own wording, not linked to a source': 'собствени думи на модела, без източник',
    'Save answer': 'Запазване на отговора', 'Export chat': 'Изнасяне на разговора', 'Ask again': 'Питайте отново', 'Not linked to a source': 'Без връзка към източник',
    'Not found in the library': 'Няма го в библиотеката', 'Sources disagree': 'Източниците си противоречат', 'This answer has no linked sources. Treat it as unverified.': 'Този отговор няма свързани източници. Приемете го като непроверен.',
    'Answers come from the library on this computer and can be wrong. Check the linked pages; get trained help for anything serious.': 'Отговорите идват от библиотеката на този компютър и може да са грешни. Проверявайте свързаните страници. При сериозен случай потърсете обучен човек, а при спешен се обадете на 112.',
    'The assistant is offline; you will get matching pages instead': 'Без ИИ: ще получите дословни цитати от библиотеката', 'Clear recent list': 'Изчистване на списъка',
    'Not found': 'Няма такава страница', 'That page isn’t here': 'Тази страница я няма', 'The link may be from an older version of the guide.': 'Връзката може да е от по-стара версия.',
    'Delete all chats on this device?': 'Да се изтрият ли всички разговори на това устройство?',
  });
  const MONTHS = { Jan: 'яну', Feb: 'фев', Mar: 'мар', Apr: 'апр', May: 'май', Jun: 'юни', Jul: 'юли', Aug: 'авг', Sep: 'сеп', Oct: 'окт', Nov: 'ное', Dec: 'дек' };
  const PATTERNS = [
    [/^([A-Z][a-z]{2}) (\d+) · (\d+) questions?$/, (_, m, d, n) => `${d} ${MONTHS[m] || m} · ${n} ${n === '1' ? 'въпрос' : 'въпроса'}`],
    [/^Sources \((\d+)\)$/, 'Източници ($1)'], [/^Also looked at \((\d+), not used\)$/, 'Прегледани още ($1, неизползвани)'], [/^Source (S\d+)$/, 'Източник $1'],
    [/^How it searched \((\d+) steps?, ([\d.]+)s\)$/, 'Как търси ($1 стъпки, $2 сек.)'], [/^Matched (\d+) passages? for your question$/, 'Намерени откъси за въпроса: $1'],
    [/^(.*) · Lastbook$/, (_, t) => `${TEXT[t] || t} · Свещ`], [/^Lastbook$/, 'Свещ'],
    [/^Search: (.*)$/, 'Търсене: $1'], [/^Results for “(.*)”$/, 'Резултати за „$1“'], [/^No results for “(.*)”$/, 'Няма резултати за „$1“'],
    [/^From “(.*)” ·$/, 'От „$1“ ·'], [/^(.*) · Reference$/, '$1 · Справка'], [/^Saves “(.*)” on this computer only, under Library →$/, 'Запазва „$1“ само на този компютър, в „Библиотека“ →'],
  ];
  function bg(s) {
    const t = s.trim();
    if (!t || !/[A-Za-z]{2}/.test(t)) return null;
    let out = TEXT[t];
    if (out === undefined) for (const [re, to] of PATTERNS) if (re.test(t)) { out = t.replace(re, to); break }
    return out === undefined ? null : s.replace(t, out);
  }
  const SKIP = '#docbody,.bubble,.frame,script,style,[contenteditable]';   // the library's pages and what people or Chat wrote
  function translate(root) {
    if (!bulgarian() || !root) return;
    if (root.nodeType === 3) { const el = root.parentElement; if (el && !el.closest(SKIP)) { const t = bg(root.nodeValue); if (t !== null) root.nodeValue = t } return }
    if (root.nodeType !== 1 || root.closest(SKIP)) return;
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n; (n = walk.nextNode());) { if (n.parentElement.closest(SKIP)) continue; const t = bg(n.nodeValue); if (t !== null) n.nodeValue = t }
    for (const el of [root, ...root.querySelectorAll('[placeholder],[aria-label],[title]')]) {
      if (el.closest(SKIP)) continue;
      for (const a of ['placeholder', 'aria-label', 'title']) { const v = el.getAttribute && el.getAttribute(a); const t = v && bg(v); if (t) el.setAttribute(a, t) }
    }
  }
  function watch() {
    translate(document.body);
    new MutationObserver(list => {
      for (const m of list) {
        if (m.type === 'characterData') translate(m.target);
        else if (m.type === 'attributes') { const el = m.target, v = el.getAttribute(m.attributeName), t = v && !el.closest(SKIP) && bulgarian() && bg(v); if (t) el.setAttribute(m.attributeName, t) }   // a translated value matches nothing in the dictionary, so this cannot loop
        else m.addedNodes.forEach(translate);
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['title', 'placeholder', 'aria-label'] });
    document.addEventListener('lastbook:languagechange', () => translate(document.body));
    // the window's title and the browser's own yes/no question are outside the page's body
    const title = document.querySelector('title'), fix = () => { const t = bulgarian() && bg(document.title); if (t) document.title = t };
    if (title) { fix(); new MutationObserver(fix).observe(title, { childList: true, characterData: true, subtree: true }) }
    const ask = window.confirm; window.confirm = q => ask.call(window, (bulgarian() && bg(String(q))) || q);
  }

  // Upstream pages that would show US material (its base map, its topic routes and their sources) or nothing at all.
  // A page opens again by itself once the library has something for it: videos, a map set.
  const US_PAGES = ['library', 't', 'prepare', 'learn', 'browse', 'shelf', 'shelves', 'encyclopedias', 'contribute'];
  const hiddenNav = new Set();
  async function closed(view) {
    await ready;
    return hasGuides && (US_PAGES.includes(view) || hiddenNav.has(view) || (view === 'watch' && hiddenNav.has('videos')));
  }

  const ready = trimNav();
  if (document.body) watch(); else document.addEventListener('DOMContentLoaded', watch);
  return { home, about, chatHome, closed, ready };
})();
