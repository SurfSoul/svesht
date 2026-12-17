'use strict';
/* Search for the browser edition: no server, no network. The guides' passages come from search-index.js (written by
   build_site.py), and results are the guides' own words, quoted whole. The word handling mirrors svesht/pipeline/quote.py:
   the same stop words, endings, word groups and life-threatening emergencies, all passed in through the index. */
(function () {
  var D = window.SVESHT_INDEX;
  var form = document.getElementById('search');
  var input = document.getElementById('q');
  var out = document.getElementById('results');
  if (!D || !form || !input || !out) return;
  var STOP = Object.create(null);
  D.stop.forEach(function (w) { STOP[w] = 1; });
  var MIN_COVER = 0.65;   // as quote.py: a passage must carry this share of what the question is about

  function stem(word) {
    var w = word.toLowerCase();
    for (var i = 0; i < D.suffixes.length; i++) {
      var s = D.suffixes[i];
      if (w.length - s.length >= 3 && w.slice(-s.length) === s) { w = w.slice(0, -s.length); break; }
    }
    return w.slice(0, 6);
  }
  function words(text) {
    var seen = Object.create(null), list = [];
    (text.toLowerCase().match(/[a-zа-яѝё]{3,}/g) || []).forEach(function (w) {
      if (STOP[w]) return;
      var st = stem(w), key = D.groups[st] || st;
      if (!seen[key]) { seen[key] = 1; list.push(key); }
    });
    return list;
  }
  function emergency(question) {
    var q = ' ' + question.toLowerCase();
    for (var i = 0; i < D.emergencies.length; i++) {
      var e = D.emergencies[i];
      for (var j = 0; j < e.triggers.length; j++) {
        for (var at = q.indexOf(e.triggers[j]); at > 0; at = q.indexOf(e.triggers[j], at + 1)) {
          if (!/[a-zа-яѝё]/.test(q.charAt(at - 1))) return e;   // a trigger starts a word
        }
      }
    }
    return null;
  }

  // every passage once: its words, and those of its heading and guide, which say what it is about
  var passages = [], seenIn = Object.create(null);
  D.sections.forEach(function (sec, n) {
    var about = words(sec.g + ' ' + sec.h);
    sec.about = about;
    sec.x.forEach(function (line) {
      var own = words(line), has = Object.create(null);
      own.concat(about).forEach(function (w) { has[w] = 1; });
      Object.keys(has).forEach(function (w) { seenIn[w] = (seenIn[w] || 0) + 1; });
      passages.push({ sec: n, line: line, own: own, has: has });
    });
  });
  function rarity(w) { return Math.log(1 + passages.length / (1 + (seenIn[w] || 0))); }

  function search(question) {
    var q = words(question);
    if (!q.length) return [];
    var total = 0;
    q.forEach(function (w) { total += rarity(w); });
    var best = Object.create(null);
    passages.forEach(function (p) {
      var got = 0, inLine = 0;
      q.forEach(function (w) {
        // the word itself counts whole; a word its group may also be answered by (purify: boil) counts half
        var also = D.also[w] || [];
        var other = function (has) { return function (x) { return q.indexOf(x) < 0 && has(x); }; };   // not a word already counted for itself
        var near = function (has) { return has(w) ? 1 : also.some(other(has)) ? 0.5 : 0; };
        got += near(function (x) { return p.has[x]; }) * rarity(w);
        inLine += near(function (x) { return p.own.indexOf(x) >= 0; }) * rarity(w);
      });
      if (!inLine || got / total < MIN_COVER) return;
      var about = D.sections[p.sec].about, titled = 0;   // a section whose heading names the subject goes first
      q.forEach(function (w) { if (about.indexOf(w) >= 0) titled += rarity(w); });
      (best[p.sec] = best[p.sec] || []).push({ score: got + inLine + titled / 2, line: p.line });
    });
    return Object.keys(best).map(function (n) {
      var lines = best[n].sort(function (a, b) { return b.score - a.score; });
      return { sec: D.sections[n], score: lines[0].score, lines: lines.slice(0, 3) };
    }).sort(function (a, b) { return b.score - a.score; }).filter(function (h, i, all) {
      return h.score >= 0.6 * all[0].score;   // far weaker than the best match: noise, not an answer
    }).slice(0, 6);
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }
  function show(question) {
    out.textContent = '';
    if (!question.trim()) return;
    var urgent = emergency(question), hits = search(question);
    if (urgent) {
      // 112 first. Under it, only sections about that emergency, whatever other words the question has: their best
      // lines when the question matched some, otherwise how the section starts.
      out.appendChild(el('p', 'call', D.text.call));
      var topics = urgent.topics, found = hits;
      hits = D.sections.filter(function (sec) {
        return sec.about.some(function (w) { return topics.indexOf(w) >= 0; });
      }).slice(0, 3).map(function (sec) {
        var hit = found.filter(function (h) { return h.sec === sec; })[0];
        return hit || { sec: sec, lines: sec.x.slice(0, 3).map(function (line) { return { line: line }; }) };
      });
    }
    if (!hits.length) {
      out.appendChild(el('p', 'none', urgent ? D.text.urgentNone : D.text.none));
      return;
    }
    hits.forEach(function (h) {
      var box = el('div', 'hit'), head = el('h3'), link = el('a', '', h.sec.g + (h.sec.h ? ': ' + h.sec.h : ''));
      link.href = h.sec.u;
      head.appendChild(link);
      box.appendChild(head);
      h.lines.forEach(function (l) { box.appendChild(el('blockquote', '', l.line)); });
      out.appendChild(box);
    });
  }
  form.addEventListener('submit', function (ev) { ev.preventDefault(); show(input.value); });
  input.addEventListener('input', function () { if (!input.value.trim()) out.textContent = ''; });
})();
