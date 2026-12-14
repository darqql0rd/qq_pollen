/* QQ Pollen, Website: zeichnet alles aus window.QQ_DATEN (../ui/daten.js, geschrieben von ui/daten_exportieren.py).
   Dieselben Daten, Farben und Saetze wie die App (../ui/index.html). Klassisches Skript, laeuft auch per Doppelklick. */
(function () {
  'use strict';
  var D = window.QQ_DATEN;
  if (!D) return;

  var LV = ['var(--l0)', 'var(--l1)', 'var(--l2)', 'var(--l3)', 'var(--l4)'];
  var SY = ['var(--s0)', 'var(--s1)', 'var(--s2)', 'var(--s3)'];
  var SY_LBL = ['Keine', 'Leicht', 'Deutlich', 'Stark'];
  var MONATE = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'];
  var MON = ['Jan.', 'Feb.', 'März', 'Apr.', 'Mai', 'Juni', 'Juli', 'Aug.', 'Sept.', 'Okt.', 'Nov.', 'Dez.'];
  var WT = ['So.', 'Mo.', 'Di.', 'Mi.', 'Do.', 'Fr.', 'Sa.'];
  var ART = {}; D.arten.forEach(function (a) { ART[a.id] = a; });
  var BY_ID = {}; D.stationen.forEach(function (s) { BY_ID[s.id] = s; });

  function dt(iso) { var p = String(iso).slice(0, 10).split('-'); return new Date(+p[0], +p[1] - 1, +p[2], 12); }
  function iso(d) { return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
  function addDays(d, n) { var x = new Date(d); x.setDate(x.getDate() + n); return x; }
  function tagKurz(d) { return d.getDate() + '. ' + MON[d.getMonth()]; }
  function tagLang(d) { return WT[d.getDay()] + ', ' + d.getDate() + '. ' + MONATE[d.getMonth()]; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function joinDe(l) { return l.length < 2 ? l.join('') : l.slice(0, -1).join(', ') + ' und ' + l[l.length - 1]; }
  function $(sel) { return document.querySelector('[data-pq="' + sel + '"]'); }
  function set(sel, text) { var el = $(sel); if (el) el.textContent = text; }
  // gleicher Speicher wie die App (Schluessel "qq.*"): Station, meine Pollen und Tagebuch gelten in beiden
  var store = {
    get: function (k, f) { try { var v = JSON.parse(localStorage.getItem('qq.' + k)); return v == null ? f : v; } catch (e) { return f; } },
    set: function (k, v) { try { localStorage.setItem('qq.' + k, JSON.stringify(v)); } catch (e) { /* ohne Speicher */ } }
  };

  var TODAY = dt(D.datum);
  var B = D.beispiel;
  var erkannt = B.ergebnis.filter(function (r) { return r.erkannt; }).map(function (r) { return r.art; });
  var diaryOwn = store.get('diary', {});
  var state = {
    station: store.get('station', B.station),
    mine: store.get('mine', erkannt),
    diary: Object.assign({}, B.tagebuch, diaryOwn),
    art: null,
    selDay: D.datum,
    chartArt: null
  };
  if (!BY_ID[state.station]) state.station = B.station;

  function station() { return BY_ID[state.station]; }
  function isMine(a) { return state.mine.indexOf(a) >= 0; }
  function inSeason(a) { return ART[a.art].saison.indexOf(TODAY.getMonth() + 1) >= 0 || (a.klasse || 0) >= 2; }
  function aktive(st) {
    return st.arten.filter(inSeason).sort(function (a, b) {
      return (isMine(b.art) - isMine(a.art)) || ((b.klasse == null ? -1 : b.klasse) - (a.klasse == null ? -1 : a.klasse));
    });
  }
  function satz(st) {
    var akt = aktive(st);
    var stark = akt.filter(function (a) { return a.klasse >= 3; }).map(function (a) { return ART[a.art].name; });
    var mid = akt.filter(function (a) { return a.klasse === 2; }).map(function (a) { return ART[a.art].name; });
    if (stark.length) return 'Heute viel ' + joinDe(stark) + ' in der Luft.';
    if (mid.length) return 'Heute mässig ' + joinDe(mid) + '.';
    return 'Heute kaum Pollen in der Luft.';
  }
  function lead(st) {
    var hoch = aktive(st).filter(function (a) { return isMine(a.art) && a.klasse >= 2; }).map(function (a) { return ART[a.art].name; });
    if (hoch.length) return 'Das betrifft dich: ' + joinDe(hoch) + (hoch.length > 1 ? ' gehören' : ' gehört') + ' zu deinen Pollen.';
    if (state.mine.length) return 'Deine Pollen (' + joinDe(state.mine.map(function (a) { return ART[a].name; })) + ') sind heute schwach oder gar nicht unterwegs.';
    return 'Markiere die Pollen, auf die du reagierst, dann stehen sie oben.';
  }
  function meter(k) {
    return [1, 2, 3, 4].map(function (i) { return '<i' + (k != null && k >= i ? ' style="background:' + LV[k] + '"' : '') + '></i>'; }).join('');
  }
  function strip(a) {
    return a.klassen.map(function (c, i) {
      var t = tagKurz(addDays(TODAY, i - 13)) + ': ' + (c == null ? 'keine Messung' : D.labels[c]);
      return c == null ? '<i class="na" title="' + t + '"></i>' : '<i style="background:' + LV[c] + '" title="' + t + '"></i>';
    }).join('');
  }

  // ------------------------------------------------------------------ Heute (das App-Fenster)
  function renderListe() {
    var el = $('app-list'); if (!el) return;
    el.innerHTML = D.stationen.map(function (s) {
      var top = s.arten.slice().sort(function (a, b) { return (b.klasse || 0) - (a.klasse || 0); })[0];
      var k = top ? top.klasse : null;
      return '<li><button type="button" data-st="' + s.id + '" aria-pressed="' + (s.id === state.station) + '">' +
        '<span class="nm">' + esc(s.name) + '</span>' +
        '<span class="top">' + (top && k ? ART[top.art].name + ' ' + D.labels[k] : 'kaum Pollen') + '</span>' +
        '<span class="meter" aria-hidden="true">' + meter(k) + '</span></button></li>';
    }).join('');
    var sel = $('app-select');
    if (sel) sel.innerHTML = D.stationen.map(function (s) { return '<option value="' + s.id + '"' + (s.id === state.station ? ' selected' : '') + '>' + esc(s.name) + '</option>'; }).join('');
  }

  function renderHeute() {
    var st = station();
    set('app-station', st.name);
    set('app-ort', st.kanton + ', ' + st.hoehe + ' m');
    set('app-datum', (D.quelle === 'messung' ? 'Messwerte vom ' : 'Vorhersage für ') + tagLang(TODAY));
    set('app-satz', satz(st));
    set('app-lead', lead(st));
    var akt = aktive(st);
    if (!state.art || !akt.some(function (a) { return a.art === state.art; })) state.art = akt[0] ? akt[0].art : st.arten[0].art;
    var rows = $('app-rows');
    if (rows) rows.innerHTML = akt.map(function (a) {
      var k = a.klasse, lbl = k == null ? 'keine Daten' : D.labels[k];
      return '<li><button type="button" class="arow" data-art="' + a.art + '" aria-pressed="' + (a.art === state.art) + '">' +
        '<span class="arow__name">' + ART[a.art].name + (isMine(a.art) ? '<span class="mine">deine</span>' : '') + '</span>' +
        '<span class="arow__lvl' + (k >= 3 ? ' hi' : '') + '"><span class="meter" aria-hidden="true">' + meter(k) + '</span><span class="lbl">' + lbl + '</span></span>' +
        '<span class="strip" aria-hidden="true">' + strip(a) + '</span></button></li>';
    }).join('');
    var rest = st.arten.filter(function (a) { return !inSeason(a); });
    set('app-off', rest.length ? 'Ausser Saison: ' + rest.map(function (a) { return ART[a.art].name; }).join(', ') + '.' : '');
    renderArt();
    renderHero();
  }

  function balken(a, art, W, H) {
    var max = Math.max(art.grenzen[3] * 1.1, Math.max.apply(null, a.werte.filter(function (v) { return v != null; }).concat([1])));
    var bw = W / 14;
    function y(v) { return H - (Math.log(1 + v) / Math.log(1 + max)) * H; }
    var s = '';
    art.grenzen.slice(1).forEach(function (g, i) {
      s += '<line x1="0" x2="' + W + '" y1="' + y(g).toFixed(1) + '" y2="' + y(g).toFixed(1) + '" class="ch-th"/>' +
        '<text class="ch-ax" x="' + (W + 6) + '" y="' + (y(g) + 4).toFixed(1) + '">' + D.labels[i + 2] + '</text>';
    });
    a.werte.forEach(function (v, i) {
      if (v == null) return;
      s += '<rect x="' + (i * bw + 2).toFixed(1) + '" y="' + y(v).toFixed(1) + '" width="' + (bw - 4).toFixed(1) + '" height="' + Math.max(H - y(v), 1).toFixed(1) +
        '" rx="2" fill="' + LV[a.klassen[i]] + '"><title>' + tagKurz(addDays(TODAY, i - 13)) + ': ' + v + ' Pollen/m³</title></rect>';
    });
    s += '<text class="ch-ax" x="0" y="' + (H + 16) + '">' + tagKurz(addDays(TODAY, -13)) + '</text><text class="ch-ax" x="' + W + '" y="' + (H + 16) + '" text-anchor="end">heute</text>';
    return s;
  }

  function renderArt() {
    var el = $('app-art'); if (!el) return;
    var st = station(), a = st.arten.filter(function (x) { return x.art === state.art; })[0];
    var art = ART[state.art], k = a.klasse, heute = a.werte[a.werte.length - 1];
    var W = 300, H = 110;
    var saison = art.saison.map(function (m) { return MON[m - 1]; });
    el.innerHTML =
      '<div class="art__name">' + art.name + '</div>' +
      '<div class="art__heute">Heute <b>' + (k == null ? 'keine Daten' : D.labels[k]) + '</b>' + (heute != null ? ', ' + heute + ' Pollen pro m³ Luft' : '') + '.</div>' +
      '<div class="scale" aria-hidden="true">' + LV.map(function (c) { return '<i style="background:' + c + '"></i>'; }).join('') + '</div>' +
      '<div class="scale-lbl">' + D.labels.map(function (l, i) { return '<span' + (i === k ? ' class="cur"' : '') + '>' + l + '</span>'; }).join('') + '</div>' +
      '<div class="art__cap">Letzte 14 Tage, Pollen pro m³ (log. Skala)</div>' +
      '<svg viewBox="0 0 ' + (W + 62) + ' ' + (H + 22) + '" role="img" aria-label="' + art.name + ' in ' + esc(st.name) + ', letzte 14 Tage">' + balken(a, art, W, H) + '</svg>' +
      '<div class="art__note">Saison meist ' + saison[0] + ' bis ' + saison[saison.length - 1] + '. Ab ' + art.grenzen[2] + ' Pollen/m³ stark.</div>' +
      '<button type="button" class="art__toggle' + (isMine(state.art) ? ' on' : '') + '" data-mine="' + state.art + '">' + (isMine(state.art) ? 'Aus meinen Pollen entfernen' : 'Zu meinen Pollen hinzufügen') + '</button>';
  }

  // ------------------------------------------------------------------ Hero: die App im Telefon
  function renderHero() {
    var ph = $('hero-phone');
    if (ph) ph.setAttribute('aria-label', 'Die App QQ Pollen für ' + station().name + ': ' + satz(station()));
  }
  var frame = document.querySelector('.qq-phone iframe');
  function fitPhone() {
    var scr = document.querySelector('.qq-phone__screen'); if (!scr || !frame) return;
    var s = scr.clientWidth / 390;
    frame.style.transform = 'scale(' + s + ')';
    frame.style.height = (scr.clientHeight / s) + 'px';
  }
  if (frame) {
    if (window.ResizeObserver) new ResizeObserver(fitPhone).observe(document.querySelector('.qq-phone__screen'));
    fitPhone();
    // die App bringt ihre eigene Hummel mit; im Telefon waere sie halb abgeschnitten, also fliegt hier nur die draussen
    var hide = function () {
      try {
        var d = frame.contentDocument; if (!d || !d.head || d.getElementById('qq-site')) return;
        var st = d.createElement('style'); st.id = 'qq-site';
        st.textContent = '.bee{display:none!important}';
        d.head.appendChild(st);
      } catch (e) { /* file:// erlaubt keinen Zugriff, dann bleibt sie drin */ }
    };
    frame.addEventListener('load', hide); hide();
  }

  // ------------------------------------------------------------------ Tagebuch
  function renderTagebuch() {
    var el = $('tb-choices'); if (!el) return;
    var sel = dt(state.selDay), isToday = state.selDay === D.datum, cur = state.diary[state.selDay];
    set('tb-ask', isToday ? 'Wie stark sind deine Beschwerden heute?' : 'Wie stark waren deine Beschwerden am ' + tagLang(sel) + '?');
    el.innerHTML = SY_LBL.map(function (l, i) {
      return '<button type="button" class="choice" data-sy="' + i + '" aria-pressed="' + (cur === i) + '"><span class="dots" aria-hidden="true">' +
        [1, 2, 3].map(function (j) { return '<i' + (i >= j ? ' class="on"' : '') + '></i>'; }).join('') + '</span><b>' + l + '</b></button>';
    }).join('');
    var start = addDays(TODAY, -((TODAY.getDay() + 6) % 7) - 63);
    var html = ['Mo', '', 'Mi', '', 'Fr', '', 'So'].map(function (w) { return '<span class="wd">' + w + '</span>'; }).join('');
    var months = [];
    for (var w = 0; w < 10; w++) for (var d = 0; d < 7; d++) {
      var day = addDays(start, w * 7 + d), key = iso(day);
      if (day.getDate() === 1 || (w === 0 && d === 0)) months.push([w, MON[day.getMonth()]]);
      if (day > TODAY) { html += '<span class="future"></span>'; continue; }
      var v = state.diary[key], lbl = tagLang(day) + ': ' + (v == null ? 'nichts eingetragen' : SY_LBL[v]);
      html += '<button type="button" data-day="' + key + '" class="' + (v == null ? 'empty' : '') + (key === state.selDay ? ' sel' : '') + '"' +
        (v == null ? '' : ' style="background:' + SY[v] + '"') + ' title="' + lbl + '" aria-label="' + lbl + '"></button>';
    }
    $('tb-cal').innerHTML = html;
    $('tb-months').innerHTML = months.map(function (m) { return '<span style="left:' + (m[0] * 30) + 'px">' + m[1] + '</span>'; }).join('');
    var vals = Object.keys(state.diary).filter(function (k) { return k <= D.datum; }).map(function (k) { return state.diary[k]; });
    var last7 = []; for (var i = 0; i < 7; i++) { var x = state.diary[iso(addDays(TODAY, -i))]; if (x != null) last7.push(x); }
    var avg = last7.length ? last7.reduce(function (a, b) { return a + b; }, 0) / last7.length : null;
    $('tb-stats').innerHTML = '<div><b>' + vals.length + '</b>Tage eingetragen</div><div><b>' + vals.filter(function (v) { return v >= 2; }).length +
      '</b>Tage mit deutlichen Beschwerden</div><div><b>' + (avg == null ? '–' : SY_LBL[Math.round(avg)]) + '</b>im Schnitt diese Woche</div>';
  }
  function saveSymptom(v) {
    state.diary[state.selDay] = v;
    diaryOwn[state.selDay] = v; store.set('diary', diaryOwn);
    set('tb-hint', 'Gespeichert für ' + tagLang(dt(state.selDay)) + ': ' + SY_LBL[v] + '.');
    renderTagebuch(); renderChart();
  }

  // ------------------------------------------------------------------ Einschaetzung (wie in der App)
  var items = [];
  function auswerten() {
    var days = Object.keys(B.tagebuch), monate = days.map(function (d) { return +d.slice(5, 7); });
    function nSaison(a) { return monate.filter(function (m) { return ART[a].saison.indexOf(m) >= 0; }).length; }
    var seen = {}; items = [];
    B.ergebnis.forEach(function (r) {
      if (seen[r.art]) return;
      var mem = r.gruppe ? B.ergebnis.filter(function (x) { return x.gruppe === r.gruppe; }) : [r];
      mem.forEach(function (m) { seen[m.art] = 1; });
      var best = mem.reduce(function (a, b) { return (b.effekt || 0) > (a.effekt || 0) ? b : a; });
      var name = mem.map(function (m) { return ART[m.art].name; }).join(' oder ');
      var ns = Math.max.apply(null, mem.map(function (m) { return nSaison(m.art); }));
      var it = { arts: mem.map(function (m) { return m.art; }), name: name, eff: best.effekt || 0, yes: false, cls: '' };
      if (mem.some(function (m) { return m.erkannt; })) { it.verdict = 'passt deutlich'; it.cls = 'yes'; it.yes = true; it.why = 'An Tagen mit viel ' + name + '-Pollen ging es dir klar schlechter.'; }
      else if (ns < 20) { it.verdict = 'noch offen'; it.why = name + ' blüht vor allem ' + ART[mem[0].art].saison.map(function (m) { return MON[m - 1]; }).join(', ') + '. Dafür fehlen noch Tagebuchtage.'; }
      else if (it.eff > 0.05) { it.verdict = 'schwacher Hinweis'; it.why = 'Ein kleiner Zusammenhang, aber zu unsicher für eine Aussage.'; }
      else { it.verdict = 'passt nicht'; it.why = 'Deine Beschwerden hängen nicht mit dieser Pollenart zusammen.'; }
      items.push(it);
    });
    items.sort(function (a, b) { return (b.yes - a.yes) || (b.eff - a.eff); });
    var yes = items.filter(function (i) { return i.yes; }).map(function (i) { return i.name; });
    set('est-h', yes.length ? 'Deine Beschwerden passen zu ' + joinDe(yes) + '.' : 'Noch kein klares Muster in deinem Tagebuch.');
    set('est-tage', String(days.length));
    set('est-station', BY_ID[B.station].name);
    state.chartArt = items[0].arts[0];
  }
  function renderResult() {
    var el = $('est-result'); if (!el) return;
    el.innerHTML = items.map(function (i) {
      return '<li><button type="button" data-chart="' + i.arts[0] + '" aria-pressed="' + (i.arts.indexOf(state.chartArt) >= 0) + '">' +
        '<span class="nm">' + i.name + '</span><span class="verdict ' + i.cls + '">' + i.verdict + '</span><span class="why">' + i.why + '</span></button></li>';
    }).join('');
    renderChart();
  }
  function renderChart() {
    var el = $('est-chart'); if (!el) return;
    var art = state.chartArt, start = dt(B.pollen_start), vals = B.pollen[art], n = vals.length;
    var W = 340, H1 = 64, H2 = 40, gap = 30, bw = W / n, T = 18, top2 = H1 + gap;
    var max = Math.max(ART[art].grenzen[3], Math.max.apply(null, vals.filter(function (v) { return v != null; })));
    function y1(v) { return H1 - (Math.log(1 + v) / Math.log(1 + max)) * H1; }
    var pts = vals.map(function (v, i) { return ((i + 0.5) * bw).toFixed(1) + ',' + y1(v || 0).toFixed(1); });
    var s = '';
    for (var i = 0; i < n; i++) {
      var d = addDays(start, i);
      if (d.getDate() === 1) s += '<line x1="' + (i * bw).toFixed(1) + '" x2="' + (i * bw).toFixed(1) + '" y1="0" y2="' + (top2 + H2) + '" class="ch-grid"/><text class="ch-ax" x="' + (i * bw + 3).toFixed(1) + '" y="' + (top2 + H2 + 14) + '">' + MON[d.getMonth()] + '</text>';
    }
    s += '<text class="ch-cap" x="0" y="-6">' + ART[art].name + '-Pollen in ' + esc(BY_ID[B.station].name) + '</text>';
    s += '<path d="M0,' + H1 + ' L' + pts.join(' L') + ' L' + W + ',' + H1 + ' Z" fill="var(--l2)" opacity=".55"/>';
    s += '<polyline points="' + pts.join(' ') + '" fill="none" stroke="var(--l3)" stroke-width="1.2"/>';
    s += '<text class="ch-cap" x="0" y="' + (top2 - 6) + '">Deine Beschwerden</text><line x1="0" x2="' + W + '" y1="' + (top2 + H2) + '" y2="' + (top2 + H2) + '" class="ch-grid"/>';
    vals.forEach(function (_, i) {
      var v = state.diary[iso(addDays(start, i))]; if (v == null) return;
      s += '<rect x="' + (i * bw + 0.5).toFixed(1) + '" y="' + (top2 + H2 - (v / 3) * H2).toFixed(1) + '" width="' + Math.max(bw - 1, 1).toFixed(1) + '" height="' + Math.max((v / 3) * H2, 1.5).toFixed(1) + '" fill="' + (v ? SY[v] : 'var(--s1)') + '"/>';
    });
    el.innerHTML = '<svg viewBox="0 -' + T + ' ' + W + ' ' + (top2 + H2 + 18 + T) + '" role="img" aria-label="' + ART[art].name + '-Pollen und deine Beschwerden im Vergleich">' + s + '</svg>';
  }

  // ------------------------------------------------------------------ Grenzen "stark" je Art (bei den Fragen)
  function renderGrenzen() {
    var el = $('grenzen'); if (!el) return;
    el.innerHTML = D.arten.map(function (a) {
      return '<li><span class="rows__name">' + a.name + '</span><span class="rows__value">ab ' + a.grenzen[2] + ' Pollen/m³</span></li>';
    }).join('');
  }

  // die sieben Stufen von heute an der gewaehlten Station (dritter Schritt der Methode)
  function renderMethode() {
    var el = $('methode-stufen'); if (!el) return;
    var st = station();
    el.setAttribute('aria-label', 'Die Stufen der sieben Pollenarten heute an der Station ' + st.name);
    el.innerHTML = '<p class="qq-levels__h">' + esc(st.name) + ', ' + tagKurz(TODAY) + '</p><ul>' + st.arten.map(function (a) {
      var k = a.klasse;
      return '<li><span>' + ART[a.art].name + '</span><span class="meter">' + meter(k) + '</span><b>' + (k == null ? '–' : D.labels[k]) + '</b></li>';
    }).join('') + '</ul>';
  }

  // ------------------------------------------------------------------ Ereignisse
  function waehle(id) {
    if (!BY_ID[id]) return;
    state.station = id; store.set('station', id);
    renderListe(); renderHeute(); renderMethode();
  }
  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('button'); if (!t) return;
    if (t.hasAttribute('data-st')) waehle(t.getAttribute('data-st'));
    else if (t.hasAttribute('data-art')) { state.art = t.getAttribute('data-art'); renderHeute(); }
    else if (t.hasAttribute('data-mine')) {
      var a = t.getAttribute('data-mine'), i = state.mine.indexOf(a);
      if (i >= 0) state.mine.splice(i, 1); else state.mine.push(a);
      store.set('mine', state.mine); renderListe(); renderHeute();
    }
    else if (t.hasAttribute('data-sy')) saveSymptom(+t.getAttribute('data-sy'));
    else if (t.hasAttribute('data-day')) { state.selDay = t.getAttribute('data-day'); set('tb-hint', ''); renderTagebuch(); }
    else if (t.hasAttribute('data-chart')) { state.chartArt = t.getAttribute('data-chart'); renderResult(); }
  });
  document.addEventListener('change', function (e) {
    if (e.target && e.target.matches && e.target.matches('[data-pq="app-select"]')) waehle(e.target.value);
  });

  auswerten();
  renderListe(); renderHeute(); renderTagebuch(); renderResult(); renderGrenzen(); renderMethode();
  set('tb-hint', 'Nase, Augen und Atmung zusammen, so wie du dich insgesamt fühlst.');
})();

/* Hummel: das 8-Bit-Tier der App (gleiche Figur), fliegt im Hero neben dem Telefon und ruht ab und zu.
   Unter "reduzierte Bewegung" sitzt sie still; im Fuss laesst sie sich ausblenden (Speicher qq.bee, wie in der App). */
(function () {
  'use strict';
  var host = document.querySelector('[data-bee]');
  var btn = document.querySelector('[data-bee-toggle]');
  if (!host) return;
  var W = 28, H = 24, C = { k: '#231C12', y: '#F6C431', o: '#DD9A1F', w: '#FFFFFF', g: '#CDD6DA', p: '#F2A0A0' };
  function inE(x, y, cx, cy, rx, ry) { return Math.pow((x + 0.5 - cx) / rx, 2) + Math.pow((y + 0.5 - cy) / ry, 2) <= 1; }
  var cache = {};
  function sprite(flap, lx, ly) {
    var key = '' + flap + lx + ly; if (cache[key]) return cache[key];
    var col = [], id = [], x, y;
    for (y = 0; y < H; y++) { col.push(new Array(W).fill(null)); id.push(new Array(W).fill(0)); }
    function put(x, y, c, i) { if (x >= 0 && y >= 0 && x < W && y < H) { col[y][x] = c; id[y][x] = i; } }
    var bw = flap ? [10, 4.4, 4.2, 2.4] : [10, 6, 4.6, 3.2], fw = flap ? [11, 5.6, 4, 2.2] : [11, 7.6, 4.2, 3];
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) {
      if (inE(x, y, bw[0], bw[1], bw[2], bw[3])) put(x, y, C.g, 1);
      if (inE(x, y, 11, 14.5, 7, 5.3)) put(x, y, (x === 6 || x === 7 || x === 10 || x === 11) ? C.k : y >= 17 ? C.o : C.y, 2);
      if (inE(x, y, 19.5, 11.5, 5.8, 5.8)) put(x, y, y >= 15 ? C.o : C.y, 3);
      if (inE(x, y, fw[0], fw[1], fw[2], fw[3])) put(x, y, y + 0.5 >= fw[1] + fw[3] - 1.2 ? C.g : C.w, 4);
    }
    put(3, 15, C.k, 2); put(2, 15, C.k, 2);
    var ids = id.map(function (r) { return r.slice(); });
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) {
      var a = ids[y][x];
      [[1, 0], [-1, 0], [0, 1], [0, -1]].some(function (dd) {
        var b = (ids[y + dd[1]] || [])[x + dd[0]] || 0;
        if ((a === 0 && b > 0) || (a > 0 && b > a)) { col[y][x] = C.k; return true; }
        return false;
      });
    }
    [[18, 4], [17, 3], [17, 2], [16, 1], [17, 1], [22, 4], [23, 3], [23, 2], [23, 1], [24, 1]].forEach(function (p) { col[p[1]][p[0]] = C.k; });
    [18, 22].forEach(function (ex) { col[10 + ly][ex + lx] = C.k; col[11 + ly][ex + lx] = C.k; });
    [[16, 13], [17, 13], [23, 13], [24, 13]].forEach(function (p) { col[p[1]][p[0]] = C.p; });
    [[19, 13], [20, 14], [21, 13]].forEach(function (p) { col[p[1]][p[0]] = C.k; });
    var c = document.createElement('canvas'); c.width = W; c.height = H;
    var g = c.getContext('2d');
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) if (col[y][x]) { g.fillStyle = col[y][x]; g.fillRect(x, y, 1, 1); }
    return (cache[key] = c);
  }

  var cv = document.createElement('canvas');
  cv.className = 'qq-bee'; cv.setAttribute('aria-hidden', 'true');
  host.appendChild(cv);
  var ctx = cv.getContext('2d');
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  var on = true; try { if (JSON.parse(localStorage.getItem('qq.bee')) === false) on = false; } catch (e) { /* */ }
  var raf = 0, last = 0, seen = true, bw = 0, bh = 0, px = 3;
  var zi = 1, p = null, v = { x: 0, y: 0 }, goal = null, until = 0, rest = 0, face = -1;
  function rnd(a, b) { return a + Math.random() * (b - a); }
  // freie Flaechen: links und rechts vom Telefon im Bildfeld
  function zones() {
    var ph = host.querySelector('.qq-phone'), hr = host.getBoundingClientRect(), r = ph ? ph.getBoundingClientRect() : null;
    var half = W * px / 2, m = 14;
    var L = r ? [half + m, r.left - hr.left - half - m] : [half + m, bw - half - m];
    var R = r ? [r.right - hr.left + half + m, bw - half - m] : L;
    return [L, R].filter(function (z) { return z[1] - z[0] > 8; });
  }
  function pick(t) {
    var zs = zones(); if (!zs.length) { goal = { x: bw - 40, y: bh * 0.3 }; until = t + 4000; return; }
    if (Math.random() < 0.15) zi = 1 - zi;
    var z = zs[Math.min(zi, zs.length - 1)];
    goal = { x: rnd(z[0], z[1]), y: rnd(60, Math.max(80, bh - 60)) }; until = t + rnd(3000, 6000);
  }
  // die Leinwand ist nur so gross wie die Hummel und wird verschoben (transform), so zeigt sie immer die Figur
  function resize() {
    var dpr = window.devicePixelRatio || 1;
    bw = host.clientWidth; bh = host.clientHeight; px = 2;
    var w = W * px, h = H * px;
    cv.width = w * dpr; cv.height = h * dpr; cv.style.width = w + 'px'; cv.style.height = h + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.imageSmoothingEnabled = false;
    if (!p) { var zs = zones(), z = zs[zs.length - 1] || [bw - 60, bw - 40]; p = { x: (z[0] + z[1]) / 2, y: bh * 0.32 }; }
    last = -1;
  }
  function frame(t) {
    raf = requestAnimationFrame(frame);
    if (!seen) return;
    var f = last > 0 ? Math.min((t - last) / 16.7, 3) : 1; last = t;
    var still = reduce.matches;
    if (!still) {
      if (!goal || t > until) pick(t);
      var dx = goal.x - p.x, dy = goal.y - p.y, dist = Math.hypot(dx, dy);
      if (dist < 24 && !rest) rest = t + (Math.random() < 0.4 ? rnd(800, 2200) : 1);
      if (rest && t > rest) { rest = 0; pick(t); }
      if (!rest) { var a = 0.09 * f / Math.max(dist, 1); v.x += dx * a + Math.sin(t / 430) * 0.04 * f; v.y += dy * a + Math.cos(t / 370) * 0.05 * f; }
      var d = Math.pow(0.95, f); v.x *= d; v.y *= d; p.x += v.x * f; p.y += v.y * f;
    } else { v = { x: 0, y: 0 }; }
    if (Math.abs(v.x) > 0.3) face = Math.sign(v.x);
    var bob = still ? 0 : Math.sin(t / 360) * 3, w = W * px, h = H * px;
    var lx = Math.abs(v.x) > 0.6 ? 1 : 0, ly = Math.max(-1, Math.min(1, Math.round(v.y / 1.2)));
    var img = sprite(still ? 0 : Math.floor(t / 75) % 2, lx, ly);
    ctx.clearRect(0, 0, w, h);
    ctx.save();
    if (face < 0) { ctx.translate(w, 0); ctx.scale(-1, 1); }
    ctx.drawImage(img, 0, 0, w, h);
    ctx.restore();
    cv.style.transform = 'translate(' + Math.round(p.x - w / 2) + 'px,' + Math.round(p.y + bob - h / 2) + 'px)';
  }
  window.addEventListener('resize', resize);
  if (window.IntersectionObserver) new IntersectionObserver(function (es) { seen = es[0].isIntersecting; last = 0; }).observe(host);
  function apply() {
    cv.hidden = !on;
    if (btn) { btn.textContent = on ? 'Hummel ausblenden' : 'Hummel zeigen'; }
    cancelAnimationFrame(raf);
    if (on) { last = 0; raf = requestAnimationFrame(frame); }
  }
  if (btn) btn.addEventListener('click', function () { on = !on; try { localStorage.setItem('qq.bee', JSON.stringify(on)); } catch (e) { /* */ } apply(); });
  resize(); apply();
})();
