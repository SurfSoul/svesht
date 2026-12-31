'use strict';
/* Свещ's own layer over the Lastbook interface, kept in one file so upstream's files change by a line each and merges stay cheap:
   - Home, Chat's first screen and About for a library that holds Свещ's guides (app.js and chat.js ask for them through window.Svesht);
   - sidebar rows for sections this library has nothing in (videos, a map of Bulgaria) stay hidden;
   - the Bulgarian Wikipedia, when its file is in the library: a sidebar row, its own page with the licence, a line in About;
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
  <p class="sv-112"><b>112</b><span>При спешен случай се обадете на 112. Свещ не е медицинска организация. Наръчниците не са проверени от специалист и не са медицински съвет: винаги търсете лекар. Те не заместват помощта на обучен човек.</span></p>
  <div class="needs sv-guides">${list.map(g => `<a class="need" href="#/read/${esc(g.id)}"><span class="ico">${STAR}</span><b>${esc(g.title)}</b><small>${g.sections.slice(0, 4).map(s => esc(s.title)).join(' · ')}${g.sections.length > 4 ? ' …' : ''}</small></a>`).join('')}</div>
  <div class="banners"><a class="banner chatb" href="#/ask"><span class="ico">${STAR}</span><span><b>Попитайте библиотеката</b><small>Отговор с дословни цитати от наръчниците и връзка към страницата</small></span></a>${
    wikis.length ? `<a class="banner" href="#/encyclopedias"><span class="ico">${STAR}</span><span><b>Уикипедия на български</b><small>Цялата енциклопедия на този компютър, без интернет</small></span></a>` : ''}</div>`;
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
  <p>Наръчниците са собствен текст на Свещ, с лиценз Creative Commons Attribution 4.0 International (CC BY 4.0): можете да ги копирате и променяте, ако посочите „Свещ, svesht.bg“ и лиценза. Всяко число и всяка мярка за безопасност са сверени с източник, посочен в края на страницата. Първо търсим български институции.</p>
  ${wikis.length ? `<h2>Уикипедия</h2>
  <p>В библиотеката има и <a href="#/encyclopedias">Уикипедия на български</a>${wikiDate(wikis[0]) ? ` (копие от ${wikiDate(wikis[0])})` : ''}. ${WIKI_LICENCE}</p>` : ''}
  <h2>Какво не е Свещ</h2>
  <p>Свещ не е медицинска организация. Съдържанието не е проверено от медицински специалисти и не е медицински съвет. При здравословен проблем винаги търсете лекар. При спешен случай се обадете на 112.</p>
  <p>Чатът отговаря с дословни цитати от наръчниците${wikis.length ? ', а не от Уикипедия' : ''}. Когато в библиотеката няма отговор, той го казва.</p>
  <h2>Поверителност</h2>
  <p>Без реклами, без акаунти, без събиране на данни. Всичко остава на този компютър.</p>
  <h2>Отворен код</h2>
  <p>Свещ е с отворен код и е изграден върху Lastbook. И двете са с лиценз MIT.</p>
  <h2>Връзка</h2>
  <p>Ако видите грешка или искате да помогнете, пишете ни на info@svesht.bg.</p>`;
    return true;
  }

  // ---- Уикипедия: an encyclopedia file (ZIM) put into the library's collections/ folder by svesht/pipeline/add_wikipedia.py.
  // The page says what it is, who wrote it and under which licence; Chat does not answer from it (assistant.py).
  let wikis = [];   // the encyclopedia files this library holds, the Bulgarian Wikipedia first
  const WIKI_BG = /^wikipedia_bg_/;
  const WIKI_MONTHS = ['януари', 'февруари', 'март', 'април', 'май', 'юни', 'юли', 'август', 'септември', 'октомври', 'ноември', 'декември'];
  const WIKI_LICENCE = 'Текстът на Уикипедия е на нейните автори, доброволци, и е с лиценз Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0): можете да го копирате и променяте, ако посочите Уикипедия и запазите същия лиценз. Историята и авторите на всяка статия са на bg.wikipedia.org. Изображенията са със собствени лицензи. Офлайн копието е направено от Kiwix и Свещ не го е променяла.';
  const wikiDate = name => { const m = /_(20\d\d)-(\d\d)\.zim$/.exec(name); return m && WIKI_MONTHS[+m[2] - 1] ? `${WIKI_MONTHS[+m[2] - 1]} ${m[1]} г.` : '' };
  const wikiKind = name => /_maxi_/.test(name) ? 'със снимки' : /_nopic_/.test(name) ? 'без снимки' : /_mini_/.test(name) ? 'само началото на всяка статия' : '';
  function zimLabel(name) {
    if (!hasGuides || !bulgarian()) return null;
    return WIKI_BG.test(name) ? 'Уикипедия на български' : null;
  }
  // False: upstream's page shows (another library, or another interface language).
  async function encyclopedias(ctx) {
    await ready;
    if (!hasGuides || !wikis.length || ctx.stale()) return hasGuides && !!wikis.length;
    ctx.setTitle('Уикипедия');
    const from = encodeURIComponent('#/encyclopedias');
    const card = name => {
      const bgw = WIKI_BG.test(name), about = [bgw && /_top_/.test(name) ? 'подборка от статии' : '', wikiKind(name), wikiDate(name) && 'копие от ' + wikiDate(name)].filter(Boolean).join(', ');
      return `<a class="card" href="#/wiki/${encodeURIComponent(name)}/?from=${from}"><span class="ico">${ctx.ico('wiki')}</span><b>${esc(bgw ? 'Уикипедия на български' : name.replace(/\.zim$/, ''))}</b><small>${esc(bgw ? 'Начална страница' + (about ? ' · ' + about : '') : about)}</small></a>`;
    };
    ctx.main.innerHTML = `<h1>Уикипедия</h1>
  <p class="lead">Уикипедия на български, запазена на този компютър. Работи без интернет.</p>
  <p class="sv-112"><b>112</b><span>Уикипедия е писана от доброволци и не е проверена от Свещ. Статиите ѝ не са медицински съвет. За здраве и безопасност четете първо <a href="#/guides">наръчниците</a>, а при спешен случай се обадете на 112.</span></p>
  <div style="margin:16px 0">${ctx.searchBox('zq', ctx.q, 'Например: Рила, Васил Левски, фотосинтеза')}</div><div id="zres"></div>
  <div class="cards2">${wikis.map(card).join('')}</div>
  <h2>Лиценз и автори</h2>
  <p>${WIKI_LICENCE}</p>`;
    const form = ctx.main.querySelector('#zqF'), box = ctx.main.querySelector('#zq');
    if (form && box) form.addEventListener('submit', e => { e.preventDefault(); location.hash = '#/encyclopedias?q=' + encodeURIComponent(box.value.trim()) });
    if (ctx.q) ctx.results(ctx.q, ctx.main.querySelector('#zres'), 40);
    return true;
  }
  // The sidebar and the bottom bar get their row here, so upstream's index.html stays as it is.
  function wikiNav() {
    const icon = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>';
    document.querySelectorAll('.side-nav [data-nav="guides"], .tabbar [data-nav="guides"]').forEach(g => {
      if (g.parentElement.querySelector('[data-nav="encyclopedias"]')) return;
      const a = document.createElement('a');
      a.className = g.className; a.href = '#/encyclopedias'; a.dataset.nav = 'encyclopedias'; a.setAttribute('aria-label', 'Уикипедия');
      a.innerHTML = icon + '<span>Уикипедия</span>';
      g.after(a);
    });
  }

  // ---- sections with nothing in them stay out of the sidebar
  async function trimNav() {
    const get = u => fetch(u, { cache: 'no-store' }).then(r => r.ok ? r.json() : null).catch(() => null);
    const hide = name => { hiddenNav.add(name); document.querySelectorAll(`[data-nav="${name}"]`).forEach(a => { a.hidden = true }) };
    const [videos, map, own, lib] = await Promise.all([get('/api/videos'), get('/api/map/info'),
      get('/api/collection?name=' + encodeURIComponent(OWN) + '&offset=0'), get('/api/library')]);
    hasGuides = !!(own && own.items && own.items.length);
    if (!hasGuides) return;                                      // another library: upstream's interface as it is
    document.documentElement.classList.add('svesht');
    if (Array.isArray(videos) && !videos.some(r => r.count)) hide('videos');
    if (map && !(map.meta && Object.keys(map.meta).length)) hide('map');   // no map set installed: upstream would draw its US base map
    const zims = lib && Array.isArray(lib.zims) ? lib.zims : [];
    wikis = [...zims.filter(n => WIKI_BG.test(n)).sort().reverse(), ...zims.filter(n => !WIKI_BG.test(n))];   // the newest Bulgarian copy first
    if (wikis.length) { if (document.body) wikiNav(); else document.addEventListener('DOMContentLoaded', wikiNav) }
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
    'Read aloud': 'Четене на глас', 'Stop reading': 'Спиране на четенето', 'This page could not be read aloud. Try again.': 'Страницата не може да бъде прочетена на глас. Опитайте отново.',
    'This page has no text that can be read aloud.': 'На тази страница няма текст за четене на глас.',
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
  Object.assign(TEXT, {   // the encyclopedia reader and its search (app.js wiki(), zimResults(), search())
    'Community-written; check safety-critical steps against a manual': 'Писана от доброволци, с лиценз CC BY-SA 4.0. Свещ не я е проверявала: за здраве и безопасност четете наръчниците.',
    'Community-written; check safety-critical steps against a manual ·': 'Писана от доброволци, с лиценз CC BY-SA 4.0. Свещ не я е проверявала: за здраве и безопасност четете наръчниците. ·',
    'open on its own': 'отваряне отделно', 'Searching the encyclopedias…': 'Търсене в Уикипедия…', 'No articles found': 'Няма намерени статии',
    'Try another word for the same thing.': 'Опитайте с друга дума за същото.', 'In the encyclopedias': 'В Уикипедия', 'Encyclopedia': 'Енциклопедия',
    'Encyclopedia article · community-written': 'Статия от Уикипедия · писана от доброволци', 'Wikipedia (text only)': 'Уикипедия',
  });
  const MONTHS = { Jan: 'яну', Feb: 'фев', Mar: 'мар', Apr: 'апр', May: 'май', Jun: 'юни', Jul: 'юли', Aug: 'авг', Sep: 'сеп', Oct: 'окт', Nov: 'ное', Dec: 'дек' };
  // The map (web/map.js). Layer names first: they also appear inside longer lines, which the patterns below take apart.
  const MAP_LAYERS = {
    'Hospitals': ['Болници', 'Болница без име'], 'Clinics & doctors': ['Поликлиники и лекари', 'Лекар без име'], 'Dentists': ['Зъболекари', 'Зъболекар без име'],
    'Pharmacies': ['Аптеки', 'Аптека без име'], 'Fire stations': ['Пожарни', 'Пожарна без име'], 'Police': ['Полиция', 'Полиция без име'],
    'Shelters (structures)': ['Заслони', 'Заслон без име'], 'Community centers, town halls & libraries': ['Читалища, кметства и библиотеки', 'Без име'],
    'Drinking-water taps': ['Чешми с питейна вода', 'Чешма без име'], 'Reservoirs & named lakes': ['Язовири и езера', 'Язовир без име'],
    'Springs (untested water)': ['Извори (непроверена вода)', 'Извор без име'], 'Supermarkets & food shops': ['Супермаркети и хранителни магазини', 'Магазин без име'],
    'Hardware stores': ['Железарии и строителни магазини', 'Магазин без име'], 'Fuel stations': ['Бензиностанции', 'Бензиностанция без име'], 'Campsites': ['Къмпинги', 'Къмпинг без име'],
  };
  const UNNAMED = {}, plain = t => t.replace(/ \(.*\)/, '').toLowerCase().replace(/-/g, ' ').replace(/s$/, '');   // the server says „drinking water tap“, the page „drinking-water taps“
  for (const [en, [bgName, none]] of Object.entries(MAP_LAYERS)) { TEXT[en] = bgName; UNNAMED[plain(en)] = none }
  Object.assign(UNNAMED, { doctor: 'Лекар без име', clinic: 'Поликлиника без име' });
  const COMPASS = { north: 'на север', south: 'на юг', east: 'на изток', west: 'на запад', 'north-east': 'на североизток', 'north-west': 'на северозапад', 'south-east': 'на югоизток', 'south-west': 'на югозапад' };
  Object.assign(TEXT, {
    'Map & nearby help': 'Карта и помощ наблизо', 'Layers': 'Слоеве', 'All': 'Всичко', 'None': 'Нищо', '· none': '· няма', 'Nearest to the map center': 'Най-близо до центъра на картата',
    'Offline: works with no internet. Shows what was mapped by 25 Oct 2026 — not damage, closures or hazards.': 'Работи без интернет. Показва каквото е нанесено на картата към датата на данните, а не щети, затворени пътища или опасности.',
    'For the layers you have on. Straight-line distance, not by road.': 'За включените слоеве. Разстоянието е по права линия, не по път.',
    'Find an address, town, ZIP code or place': 'Намерете град, село или място', 'Find an address, town or ZIP': 'Намерете град, село или място',
    '© OpenStreetMap contributors · Microsoft buildings · USGS · USDA · NOAA · USACE · CDFW · CalGEM · Natural Earth': '© OpenStreetMap и сътрудници (ODbL) · Natural Earth',
    'Your area': 'Вашият район', 'The home button returns here. Saved on this device only.': 'Бутонът с къщичка връща тук. Пази се само на това устройство.',
    'Make the map center my area': 'Центърът на картата да е моят район', 'Use my location': 'Използване на моето местоположение', 'What this map covers': 'Какво има на тази карта',
    'Resource layers are records — fish, wells, mines and crops show where they were recorded or mapped, not proof of what is there now.': 'Картата показва каквото е било нанесено. Това не доказва, че мястото работи или че водата е годна за пиене сега.',
    'Map. Arrow keys move, plus and minus zoom, Escape closes details. The list beside the map gives the same places as text.': 'Карта. Стрелките местят, плюс и минус приближават и отдалечават, Escape затваря подробностите. Списъкът до картата дава същите места като текст.',
    'Zoom': 'Мащаб', 'Zoom in': 'Приближаване', 'Zoom out': 'Отдалечаване', 'Go to my area': 'Към моя район', 'My area': 'Моят район', 'Whole map': 'Цялата карта', 'Full screen': 'Цял екран',
    '3D terrain view': 'Триизмерен изглед на терена', '3D view': 'Триизмерен изглед', 'Zoom here': 'Приближаване тук', 'Copy coordinates': 'Копиране на координатите', 'Close details': 'Затваряне на подробностите',
    'Mapped tap; may be off in an emergency.': 'Чешма, нанесена на картата. При бедствие може да не работи.', 'Mapped spring — treat the water before drinking.': 'Извор, нанесен на картата. Пречистете водата, преди да пиете.',
    'Surface water: filter, then boil or disinfect before drinking. Skip water with green scum or discolouration (toxic algae; boiling won’t remove it).': 'Повърхностна вода: прецедете я, после я преварете или дезинфекцирайте, преди да пиете. Не взимайте вода със зелен налеп или променен цвят (отровни водорасли; преваряването не помага).',
    'Show on map': 'Показване на картата', 'Close layers': 'Затваряне на слоевете', 'Map style': 'Вид на картата', 'Shaded relief (hills & valleys)': 'Релеф (хълмове и долини)', 'Contour lines (from zoom 11)': 'Хоризонтали (при приближаване)',
    'Emergency help': 'Спешна помощ', 'Water': 'Вода', 'Supplies & camping': 'Запаси и къмпинг', 'Emergency': 'Спешни', 'Food trees': 'Овошки', 'Resources': 'Ресурси', 'Update available': 'Има обновление', 'Supplies': 'Запаси', 'Numbers are places in the current view.': 'Числата са местата в текущия изглед.',
    'Outside the area this map covers: only coastlines and borders here, no roads, towns or help points.': 'Извън района на тази карта: тук има само брегове и граници, без пътища, селища и места за помощ.',
    'Outside the area this map details, only main roads, towns and water show.': 'Извън района на тази карта се виждат само главни пътища, градове и вода.',
    'This download has the base map only: main roads, towns and water.': 'Тук има само основната карта: главни пътища, градове и вода.', 'Map downloads': 'Изтегляне на карти',
    'Searching…': 'Търсене…', 'Place finder unavailable.': 'Търсенето на място не работи.', 'Nearby search is unavailable.': 'Търсенето наблизо не работи.', 'Map details unavailable.': 'Няма данни за картата.',
    'No place by that name in the saved gazetteers. Try a town, county or 5-digit ZIP.': 'Няма място с това име в картата. Опитайте с име на град или село.',
    'Address not found in your offline data. Check the house number and street.': 'Адресите не се търсят в тази карта. Опитайте с име на град или село.',
    'Nothing from your layers within about 100 miles of the map center.': 'Няма нищо от включените слоеве на около 160 км от центъра на картата.',
    'Nothing from your layers in this view — zoom out or turn on more layers.': 'Няма нищо от включените слоеве в този изглед. Отдалечете картата или включете още слоеве.',
    'Couldn’t load places for this view — move the map to retry.': 'Местата за този изглед не се заредиха. Преместете картата, за да опитате отново.',
    'Couldn’t load the list. Zoom in to see individual places.': 'Списъкът не се зареди. Приближете, за да видите отделните места.',
  });
  Object.assign(TEXT, {   // the Videos page and a video's own page (app.js videosHome(), videoRow(), watch()); shown once a video pack is here
    'Watch it done — practical how-tos first, then channels and courses.': 'Кратки филми, които показват как се прави. Под всеки са посочени авторът и лицензът.',
    'Search video titles': 'Търсене в заглавията', 'Search these videos': 'Търсене в тези видеоклипове', 'Loading videos…': 'Зареждане…',
    'Under 10 min': 'До 10 мин', '10–30 min': '10–30 мин', 'Over 30 min': 'Над 30 мин', 'Any length': 'Всякаква дължина',
    'Picked for the guides': 'Избрани към наръчниците', 'Chosen to go with the survival guides': 'Подбрани към наръчниците на Свещ', 'Continue watching': 'Продължете гледането',
    'Disasters & accidents': 'Бедствия и аварии', 'First aid & health': 'Първа помощ и здраве', 'Water & sanitation': 'Вода и хигиена', 'Growing & preserving food': 'Храна', 'Power, generators & solar': 'Ток и генератори',
    'Shelter, fire & outdoor skills': 'Подслон, огън и умения на открито', 'Tools, engines & repair': 'Инструменти и ремонт', 'Courses, lectures & more': 'Лекции и други', 'All videos': 'Всички видеоклипове',
    'Only videos already downloaded are shown. Many have no captions, so the transcript search and the assistant can’t see what’s said in them.': 'Показани са само изтеглените видеоклипове. Търсенето и Чатът не търсят в тях; текстът на всеки филм е на неговата страница.',
    'Sort': 'Подреждане', 'Most useful first': 'Най-полезните първо', 'Shortest first': 'Най-кратките първо', 'Newest first': 'Най-новите първо', 'A to Z': 'По азбучен ред',
    'No videos match. Try another word or length.': 'Няма такива видеоклипове. Опитайте с друга дума или дължина.', 'Show more videos': 'Още видеоклипове',
    'Playback speed': 'Скорост', 'Normal': 'Нормална', 'Resume': 'Продължаване', 'Start over': 'От началото', 'Watched': 'Гледано', 'Has a transcript': 'Има записан текст',
    'Ask about this video': 'Питайте за това видео', 'Saved moments': 'Запазени моменти', 'Save this moment': 'Запазване на този момент',
    'Keep the parts you want to return to. Kept on this device.': 'Запазете частите, към които искате да се върнете. Пазят се само на това устройство.',
    'Pause at a useful part, then choose Save this moment.': 'Спрете на полезно място и изберете „Запазване на този момент“.',
    'A video shows how one person did something. Watching isn’t practice, and it may not match current safety guidance — check a manual for anything risky.':
      'Видеото показва как един човек е направил нещо. Гледането не замества упражнението, а показаното може да не отговаря на днешните препоръки. Свещ не е медицинска организация: при спешен случай се обадете на 112.',
    'Transcript': 'Текст на видеото', 'Find in transcript': 'Търсене в текста', 'Find words in the transcript': 'Търсене в текста', 'Loading transcript…': 'Зареждане…',
    'No transcript was saved for this video, so search and the assistant can’t see what’s said in it.': 'За това видео няма записан текст, затова търсенето и Чатът не знаят какво се казва в него.',
    'More like this': 'Още такива', 'About this video': 'За това видео', 'Channel': 'Автор', 'Length': 'Дължина', 'unknown': 'неизвестна',
    'Online original': 'Оригинал в интернет', '(online; not needed here)': '(в интернет; тук не е нужен)',
  });
  const PATTERNS = [
    [/^(.+) · ([\d,]+ (?:м|км)) ([a-z-]+)$/, (all, l, d, c) => TEXT[l] && COMPASS[c] ? `${TEXT[l]} · ${d} ${COMPASS[c]}` : all],
    [/^Unnamed (.+)$/, (all, l) => UNNAMED[plain(l)] || 'Без име'], [/^([\d,.\s]+) places? in view( \(busiest shown — zoom in for all\))?$/, (_, n, more) => `Места в изгледа: ${n}${more ? ' (показани са най-натоварените; приближете за всички)' : ''}`],
    [/^(\d+) match(es)?$/, 'Намерени: $1'],
    [/^([A-Z][a-z]{2}) (\d+) · (\d+) questions?$/, (_, m, d, n) => `${d} ${MONTHS[m] || m} · ${n} ${n === '1' ? 'въпрос' : 'въпроса'}`],
    [/^Sources \((\d+)\)$/, 'Източници ($1)'], [/^Also looked at \((\d+), not used\)$/, 'Прегледани още ($1, неизползвани)'], [/^Source (S\d+)$/, 'Източник $1'],
    [/^How it searched \((\d+) steps?, ([\d.]+)s\)$/, (_, n, t) => `Как търси (${n} ${n === '1' ? 'стъпка' : 'стъпки'}, ${t} сек.)`], [/^Matched (\d+) passages? for your question$/, 'Намерени откъси за въпроса: $1'],
    [/^(.*) · Lastbook$/, (_, t) => `${TEXT[t] || t} · Свещ`], [/^Lastbook$/, 'Свещ'],
    [/^Encyclopedia search isn’t available right now \((.*)\)\.$/, 'Търсенето в Уикипедия не работи в момента ($1).'],
    [/^See all (\d+)$/, 'Всички ($1)'], [/^(\d+) videos?$/, 'Видеоклипове: $1'], [/^(\d+) min$/, '$1 мин'], [/^(\d+) s$/, '$1 сек'], [/^(\d+) h (\d+) min$/, '$1 ч $2 мин'],
    [/^Videos: “(.*)”$/, 'Видеоклипове: „$1“'], [/^You stopped at ([\d:]+)\.$/, 'Спряхте на $1.'], [/^Resume at ([\d:]+)$/, 'Продължаване от $1'],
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
  // An answer made only of quotes from the library has no words of a model in it: its legend does not speak of them, and
  // its own fixed lines (the 112 line, „Прочетете цялата страница…“) are not marked as a model's unsourced wording.
  function quotesOnly(root) {
    if (!root || root.nodeType !== 1) return;
    for (const legend of [...(root.matches('.legend') ? [root] : []), ...root.querySelectorAll('.legend')]) {
      const answer = legend.parentElement && legend.parentElement.querySelector('.answer');
      if (!answer || !answer.textContent.includes('дословни цитати') || answer.textContent.includes('ИИ модела')) continue;
      const own = legend.querySelector('.lg-u');
      if (own && own.parentElement !== legend) own.parentElement.hidden = true;
      answer.querySelectorAll('.uncited').forEach(el => el.classList.remove('uncited'));
    }
  }
  function watch() {
    translate(document.body);
    quotesOnly(document.body);
    ready.then(() => answerSpeech(document.body));
    new MutationObserver(list => {
      for (const m of list) {
        if (m.type === 'characterData') translate(m.target);
        else if (m.type === 'attributes') { const el = m.target, v = el.getAttribute(m.attributeName), t = v && !el.closest(SKIP) && bulgarian() && bg(v); if (t) el.setAttribute(m.attributeName, t) }   // a translated value matches nothing in the dictionary, so this cannot loop
        else m.addedNodes.forEach(n => { translate(n); quotesOnly(n.nodeType === 1 && n.closest('.msg, .bubble, body') || n); answerSpeech(n) });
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
  const US_PAGES = ['library', 't', 'prepare', 'learn', 'browse', 'shelf', 'shelves', 'contribute'];
  const WIKI_PAGES = ['encyclopedias', 'wiki'];   // open only when the library holds an encyclopedia file
  const hiddenNav = new Set();
  async function closed(view) {
    await ready;
    return hasGuides && (US_PAGES.includes(view) || hiddenNav.has(view) || (view === 'watch' && hiddenNav.has('videos')) || (WIKI_PAGES.includes(view) && !wikis.length));
  }

  // ---- Read aloud (web/speak.js) reads with the computer's own Bulgarian voice: „Daria“ on a Mac, „Ivan“ on Windows, which
  // Windows does not install by itself. With no such voice upstream shows no button at all; here a button of the same look
  // opens the steps for adding one. The download is the system's own, made by the person in its settings: this app fetches nothing.
  const voiceLang = () => hasGuides ? 'bg' : null;
  function noVoice(btn) {
    if (!hasGuides || !btn || !btn.isConnected || btn.parentElement.querySelector('.sv-novoice')) return;
    const ua = navigator.userAgent || '', mac = /Mac/.test(ua), win = /Windows/.test(ua);
    const MAC = '<li><b>Mac:</b> System Settings → Accessibility → Read &amp; Speak (в по-стари версии: Spoken Content) → бутонът ⓘ до System voice → Bulgarian → изтеглете гласа „Daria“.</li>';
    const WIN = '<li><b>Windows:</b> Настройки → Час и език → Говор → „Добавяне на гласове“ → Български (Settings → Time &amp; language → Speech → Add voices → Bulgarian). Гласът се казва „Ivan“.</li>';
    const ask = document.createElement('button');
    ask.type = 'button'; ask.className = 'btn plain sv-novoice'; ask.setAttribute('aria-expanded', 'false');
    ask.innerHTML = btn.innerHTML; ask.querySelector('span').textContent = 'Четене на глас'; ask.querySelectorAll('.i-stop').forEach(i => i.remove());
    ask.title = 'Четене на глас: на този компютър няма български глас';
    const note = document.createElement('div');
    note.className = 'notice sv-novoice-note'; note.hidden = true; note.setAttribute('role', 'status');
    note.innerHTML = `<p><b>На този компютър няма български глас.</b> Свещ чете на глас с гласа на самия компютър и използва само гласове, които работят без интернет. Добавете българския глас веднъж:</p>
      <ul>${mac ? MAC : win ? WIN : MAC + WIN}</ul>
      <p>Изтеглянето на гласа иска интернет само този един път. После затворете Свещ и я отворете отново.</p>`;
    ask.addEventListener('click', () => { note.hidden = !note.hidden; ask.setAttribute('aria-expanded', String(!note.hidden)) });
    btn.after(ask);
    const body = document.getElementById('docbody');
    if (body) body.before(note); else ask.closest('.rmodes, div').after(note);
  }

  // A guide is a first page and one page per section, and each carries the same notice, title, licence and sources. Reading
  // goes on from one to the next by itself, as upstream does from page to page of a PDF, so the whole guide can be heard with
  // busy hands. The page the person starts on is read in full, notice first; a page reached by reading on leaves out the block
  // at its top and the block at its end that were already heard on the way (the notice; the licence and sources). Nothing
  // between them is left out, so a warning that two sections share („Обадете се на 112.“) is spoken in both, and no word of a
  // line is changed.
  let heard = null;   // { to: the page reading goes on to, lines: what was spoken so far in this run }
  const lineKey = l => l.trim().replace(/\s+/g, ' ');
  function readText(id, text) {
    const lines = String(text || '').split('\n'), on = heard && heard.to === id ? heard.lines : null;
    const was = l => !lineKey(l) || on.has(lineKey(l));
    let a = 1, z = lines.length;                       // line 0 is the page's own title: always spoken
    if (on) { while (a < z && was(lines[a])) a++; while (z > a && was(lines[z - 1])) z-- }
    const out = on ? [lines[0], ...lines.slice(a, z)] : lines;
    heard = { to: null, id, lines: new Set([...(on || []), ...lines.map(lineKey).filter(Boolean)]) };
    return out.join('\n');
  }
  async function readOn({ id, api, from }) {
    const list = await guides(api);
    let next = null;
    for (const g of list) { const ids = [g.id, ...g.sections.map(x => x.id)], at = ids.indexOf(id); if (at >= 0) { next = ids[at + 1] || null; break } }
    if (!next || !heard || heard.id !== id || !location.hash.startsWith('#/read/' + encodeURIComponent(id))) return;   // the last section, or the person has gone elsewhere
    heard.to = next;
    try { sessionStorage.setItem('sg.speakOn', next) } catch { }
    location.hash = '#/read/' + encodeURIComponent(next) + (from ? '?from=' + encodeURIComponent(from) : '');
  }

  // Chat's answers get the same button, beside Copy. What is spoken is the answer's own text, block by block, without the
  // source markers: a marker is a bare number („… 15 минути. 2“) and would be heard as part of the quantity before it.
  const SPEAK_ICONS = '<svg viewBox="0 0 24 24" aria-hidden="true" class="i-speak"><path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16 9a3 3 0 0 1 0 6M18.5 6.5a7 7 0 0 1 0 11"/></svg><svg viewBox="0 0 24 24" aria-hidden="true" class="i-stop"><rect x="6.5" y="6.5" width="11" height="11" rx="2"/></svg>';
  function answerText(answer) {
    const copy = answer.cloneNode(true);
    copy.querySelectorAll('a.cite, sup, script, style').forEach(n => n.remove());
    const blocks = [...copy.querySelectorAll('h1,h2,h3,h4,h5,h6,p,li,td,th,blockquote,pre')].filter(b => !b.querySelector('p,li,td,th'));
    // a heading or a list item with no mark at its end gets a full stop, so the voice pauses there and does not run it into the next line
    return (blocks.length ? blocks : [copy]).map(b => b.textContent.replace(/\s+/g, ' ').trim()).filter(Boolean).map(t => /[.!?:;…]["”“)]?$/.test(t) ? t : t + '.').join('\n\n');
  }
  const speaking = new Map();   // button -> the function that stops its reading; a redrawn answer leaves its old button behind
  function answerSpeech(root) {
    if (!hasGuides || typeof Speak === 'undefined' || !root || root.nodeType !== 1) return;
    for (const [btn, leave] of speaking) if (!btn.isConnected) { leave(); speaking.delete(btn) }
    for (const bar of [...(root.matches('.ans-actions') ? [root] : []), ...root.querySelectorAll('.ans-actions')]) {
      const answer = bar.parentElement && bar.parentElement.querySelector('.answer');
      if (!answer || bar.querySelector('[data-speak]')) continue;
      const btn = document.createElement('button');
      btn.type = 'button'; btn.className = 'btn plain'; btn.hidden = true; btn.setAttribute('data-speak', '');
      btn.innerHTML = SPEAK_ICONS + '<span>Read aloud</span>';
      bar.prepend(btn);
      speaking.set(btn, Speak.attach(btn, async () => answerText(answer)));
    }
  }

  const ready = trimNav();
  if (document.body) watch(); else document.addEventListener('DOMContentLoaded', watch);
  return { home, about, chatHome, closed, ready, encyclopedias, zimLabel, voiceLang, noVoice, readText, readOn };
})();
