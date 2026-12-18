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

  function ends(w, s) { return w.length >= s.length && w.slice(-s.length) === s; }
  function stem(word) {   // as quote.py stem(): one ending off, an adjective's fleeting "е", then one derived ending
    var w = word.toLowerCase(), cut = false, i, s;
    for (i = 0; i < D.endings.length; i++) {
      s = D.endings[i];
      if (ends(w, s) && w.length - s.length >= 3) { w = w.slice(0, -s.length); cut = true; break; }
    }
    if (ends(w, 'ен') && w.length >= 5) w = w.slice(0, -2);
    else if (cut && w.length >= 4 && w.slice(-1) === 'н' && D.vowels.indexOf(w.charAt(w.length - 2)) < 0) w = w.slice(0, -1);
    else {
      for (i = 0; i < D.derived.length; i++) {
        s = D.derived[i];
        if (ends(w, s) && w.length - s.length >= 4) { w = w.slice(0, -s.length); break; }
      }
    }
    return w.slice(0, 6);
  }
  function words(text) {
    var seen = Object.create(null), list = [];
    (text.toLowerCase().match(/[a-zа-яѝё]{3,}/g) || []).forEach(function (w) {
      if (STOP[w]) return;
      var st = stem(w), key = D.exact[w] || D.groups[st] || st;   // a listed form as written, then its stem
      if (!seen[key]) { seen[key] = 1; list.push(key); }
    });
    return list;
  }
  function startsWord(q, t) {   // a trigger starts a word
    for (var at = q.indexOf(t); at > 0; at = q.indexOf(t, at + 1)) {
      if (!/[a-zа-яѝё]/.test(q.charAt(at - 1))) return true;
    }
    return false;
  }
  function emergency(question) {
    // "a+b" needs both parts, in any order; the longest trigger that matches is the most exact, as in quote.py
    var q = ' ' + question.toLowerCase(), best = null, len = 0;
    D.emergencies.forEach(function (e) {
      e.triggers.forEach(function (t) {
        if (t.length > len && t.split('+').every(function (part) { return startsWord(q, part); })) { best = e; len = t.length; }
      });
    });
    return best;
  }
  function plain(question) {   // everyday phrases read as the guides' words for them: "няма ток" -> "спиране на тока"
    var q = ' ' + question.toLowerCase().replace(/\s+/g, ' ') + ' ';
    D.phrases.forEach(function (p) {
      var at = q.indexOf(p[0]);
      if (at > 0 && !/[a-zа-яѝё]/.test(q.charAt(at - 1)) && !/[a-zа-яѝё]/.test(q.charAt(at + p[0].length))) {
        q = q.slice(0, at) + p[1] + q.slice(at + p[0].length);
      }
    });
    return q;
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
  // a word no guide has ("дядо", "навън" in a spoken question) counts half, as quote.py UNKNOWN
  function rarity(w) { return Math.log(1 + passages.length / (1 + (seenIn[w] || 0))) * (seenIn[w] ? 1 : 0.5); }

  function search(question) {
    var q = words(plain(question));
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
      // The section the emergency names goes first (fire at home, not fire in the forest), then those whose own heading
      // has more of its words („Удар в главата“ before „Топлинен удар“), in the guides' order.
      var topics = urgent.topics, found = hits;
      var rank = function (sec) {
        var head = words(sec.h || ''), named = urgent.section && (sec.h || '').toLowerCase().indexOf(urgent.section) === 0;
        return (named ? 100 : 0) + topics.filter(function (w) { return head.indexOf(w) >= 0; }).length;
      };
      hits = D.sections.filter(function (sec) {
        return sec.about.some(function (w) { return topics.indexOf(w) >= 0; });
      }).map(function (sec, i) { return { sec: sec, rank: rank(sec), i: i }; }).sort(function (a, b) {
        return b.rank - a.rank || a.i - b.i;
      }).slice(0, 3).map(function (r) {
        var sec = r.sec;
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
