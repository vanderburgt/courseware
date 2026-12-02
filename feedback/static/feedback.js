/* Feedback on the course pages (feedback/README.md).
   - a speech bubble by every chapter heading, and by a part heading whose sections have none
   - "Lukt niet?" by every step (.assign > div)
   - with a mouse: a "Feedback" button by selected text, which quotes it
   - a question at the end of the page: <section class="ch" data-feedback-end="Vraag?" [data-feedback-time]>
   Nothing opens by itself. Sends to /feedback/api/items (feedback/server.py).
   With ?docent in the address, the instructor sees the feedback on the page instead. */
(function () {
  'use strict';
  var API = '/feedback/api/items';
  var PAGE = decodeURIComponent(location.pathname).replace(/index\.html$/, '').toLowerCase();
  function meta(n) { var m = document.querySelector('meta[name="' + n + '"]'); return m ? m.content : ''; }
  var VERSION = meta('feedback-version');
  var LIVE = meta('feedback-kind') === 'live';
  var DOCENT = /[?&]docent(=|&|$)/.test(location.search);
  var FINE = window.matchMedia && matchMedia('(hover: hover) and (pointer: fine)').matches;
  var DEVICE = window.matchMedia && matchMedia('(pointer: coarse)').matches ? 'touch' : 'mouse';
  var HELP = LIVE ? 'Kom je niet verder? Steek je hand op.' : 'Kom je er niet uit? Mail me even.';

  /* -- browser storage: only conveniences, the page works without it -- */
  function load(k, d) { try { var v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
  function store(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private mode */ } }
  function uuid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    var b = crypto.getRandomValues(new Uint8Array(16)); b[6] = b[6] & 15 | 64; b[8] = b[8] & 63 | 128;
    var x = [].map.call(b, function (n) { return (n + 256).toString(16).slice(1); }).join('');
    return x.slice(0, 8) + '-' + x.slice(8, 12) + '-' + x.slice(12, 16) + '-' + x.slice(16, 20) + '-' + x.slice(20);
  }
  var BROWSER = load('courseware-feedback-browser', '');
  if (!/^[0-9a-f-]{36}$/.test(BROWSER)) { BROWSER = uuid(); store('courseware-feedback-browser', BROWSER); }
  var SENT = load('courseware-feedback-sent', {});
  var sentHere = SENT[PAGE] || {};

  /* -- icons: line icons in the page's colours -- */
  var ICONS = {
    bubble: '<path d="M5 5h14a1.5 1.5 0 0 1 1.5 1.5v8.5a1.5 1.5 0 0 1-1.5 1.5h-8.5L6 20v-3.5H5A1.5 1.5 0 0 1 3.5 15V6.5A1.5 1.5 0 0 1 5 5z"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    question: '<circle cx="12" cy="12" r="8.5"/><path d="M9.7 9.5a2.4 2.4 0 1 1 3.3 2.3c-.6.3-1 .8-1 1.4v.5"/><path d="M12 16.7v.1"/>',
    alert: '<path d="M12 4.5l8.5 15h-17z"/><path d="M12 10v4"/><path d="M12 16.8v.1"/>',
    stop: '<circle cx="12" cy="12" r="8.5"/><path d="M6 6l12 12"/>',
    thumb: '<path d="M7.5 11v8.5h-3V11z"/><path d="M7.5 11l3.6-6.5c1.3 0 2.2 1.2 1.9 2.5l-.6 2.8h5a1.8 1.8 0 0 1 1.8 2.1l-1.1 6a1.8 1.8 0 0 1-1.8 1.6H7.5"/>',
    sad: '<circle cx="12" cy="12" r="8.5"/><path d="M9 10v.1M15 10v.1"/><path d="M8.6 16.3c1.9-1.7 4.9-1.7 6.8 0"/>',
    meh: '<circle cx="12" cy="12" r="8.5"/><path d="M9 10v.1M15 10v.1"/><path d="M8.8 15.2h6.4"/>',
    happy: '<circle cx="12" cy="12" r="8.5"/><path d="M9 10v.1M15 10v.1"/><path d="M8.6 14.2c1.9 1.9 4.9 1.9 6.8 0"/>',
    x: '<path d="M7 7l10 10M17 7L7 17"/>'
  };
  function svg(name) { return '<svg class="fb-i" viewBox="0 0 24 24" aria-hidden="true">' + ICONS[name] + '</svg>'; }

  /* value, label, icon, colour */
  var CHOICES = {
    section: [['onduidelijk', 'Onduidelijk', 'question', 'blue'], ['klopt-niet', 'Klopt niet', 'alert', 'ochre'], ['goed', 'Goed zo', 'thumb', 'green']],
    step: [['lukt-niet', 'Lukt niet', 'stop', 'ochre'], ['onduidelijk', 'Onduidelijk', 'question', 'blue'], ['goed', 'Goed zo', 'thumb', 'green']],
    end: [['moeilijk', 'Moeilijk', 'sad', 'ochre'], ['ging-wel', 'Ging wel', 'meh', 'blue'], ['goed', 'Goed', 'happy', 'green']]
  };
  var DURATIONS = [['lt45', 'Korter dan 45 minuten'], ['45-60', '45 tot 60 minuten'], ['60-90', '1 tot 1,5 uur'], ['gt90', 'Langer dan 1,5 uur']];
  /* Answers from before December 2026, when the page was estimated at two hours or more: still shown, no longer offered. */
  var OLD_DURATIONS = [['lt1.5', 'Korter dan 1,5 uur'], ['1.5-2.5', '1,5 tot 2,5 uur'], ['2.5-3.5', '2,5 tot 3,5 uur'], ['gt3.5', 'Langer dan 3,5 uur']];
  function choice(kind, v) { return CHOICES[kind].filter(function (c) { return c[0] === v; })[0]; }

  function h(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function clean(s) { return (s || '').replace(/\s+/g, ' ').trim(); }
  function slug(s) {
    return clean(s).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
      .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60) || 'deel';
  }

  /* -- the places on the page that take feedback -- */
  var targets = [], byEl = new Map(), used = {};
  function key(el, title) {
    var k = (el.id && /^[A-Za-z0-9_-]{1,80}$/.test(el.id)) ? el.id : slug(title), base = k, i = 2;
    while (used[k]) k = base + '-' + i++;
    used[k] = 1;
    return k;
  }
  function headless(el) {
    return el && el.matches('section.ch') && !el.querySelector(':scope > .chhead') && !el.hasAttribute('data-feedback-end');
  }
  [].forEach.call(document.querySelectorAll('section.ch, .part, .assign > div'), function (el) {
    var t;
    if (el.matches('section.ch')) {
      var head = el.querySelector(':scope > .chhead'), h3 = head && head.querySelector('h3');
      if (!h3 || el.hasAttribute('data-feedback-end')) return;
      t = { kind: 'section', title: clean(h3.textContent), el: el, scope: [el] };
      t.btn = bubble(t);
      wrapHeading(h3, t.btn);
      t.after = t.btn.parentNode;
    } else if (el.matches('.part')) {
      var h2 = el.querySelector('h2');
      if (!h2 || !headless(el.nextElementSibling)) return;
      t = { kind: 'section', title: clean(h2.textContent), el: el, scope: [el] };
      for (var s = el.nextElementSibling; headless(s); s = s.nextElementSibling) t.scope.push(s);
      t.btn = bubble(t);
      wrapHeading(h2, t.btn);
      t.after = t.btn.parentNode;
    } else {
      var h4 = el.querySelector('h4'), body = el.querySelector('.body') || el;
      if (!h4) return;
      t = { kind: 'step', title: clean(h4.textContent), el: el, scope: [el] };
      t.btn = h('button', 'fb-link');
      t.btn.type = 'button';
      t.btn.innerHTML = svg('bubble') + '<span>Lukt niet?</span>';
      var done = body.querySelector(':scope > .done-when');
      if (done) { done.classList.add('fb-has'); done.appendChild(t.btn); t.after = done; }
      else { t.after = h('div', 'fb-steprow'); t.after.appendChild(t.btn); body.appendChild(t.after); }
    }
    t.key = key(el, t.title);
    if (!el.id && !document.getElementById(t.key)) el.id = t.key;   // so the instructor's list can link here
    t.pos = targets.length;
    t.btn.setAttribute('aria-expanded', 'false');
    t.btn.setAttribute('aria-label', (t.kind === 'step' ? 'Lukt niet? Feedback over: ' : 'Feedback over: ') + t.title);
    if (sentHere[t.key] && !DOCENT) t.btn.classList.add('fb-sent');
    t.scope.forEach(function (s) { if (!byEl.has(s)) byEl.set(s, t); });
    byEl.set(el, t);
    targets.push(t);
    t.btn.addEventListener('pointerdown', function () { t.pendingQuote = selectionIn(t); });
    t.btn.addEventListener('click', function () {
      var q = t.pendingQuote || selectionIn(t);
      t.pendingQuote = null;
      if (open && open.t === t && !q) closePanel(true); else openPanel(t, q);
    });
  });

  function bubble() {
    var b = h('button', 'fb-btn');
    b.type = 'button';
    b.innerHTML = svg('bubble') + '<span class="fb-tick">' + svg('check') + '</span>';
    return b;
  }
  function wrapHeading(heading, btn) {
    var row = h('div', 'fb-head');
    heading.parentNode.insertBefore(row, heading);
    row.appendChild(heading);
    row.appendChild(btn);
  }
  function targetFor(node) {
    for (var e = node && (node.nodeType === 1 ? node : node.parentElement); e; e = e.parentElement) {
      if (byEl.has(e)) return byEl.get(e);
    }
    return null;
  }

  /* -- quoting selected text: the text, plus a little before and after to find it again.
     Text in the diagrams counts too: the SVG labels and the step list beside them. -- */
  var NOQUOTE = 'pre, code, kbd, .code, .prompt, button:not(.steps button), input, textarea, select, .ctrl, .fb-panel, .fb-end, .fb-steprow, .fb-head';
  // The text of a range as you read it. Range.toString() glues separate SVG labels together
  // ("foto", "tekst" -> "fototekst") and includes diagram parts that are hidden at this step (.off).
  function textOf(r) {
    var root = r.commonAncestorContainer;
    if (root.nodeType !== 1) root = root.parentNode;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), out = '', last = null, n;
    while ((n = w.nextNode())) {
      if (!r.intersectsNode(n)) continue;
      var el = n.parentElement;
      if (el && el.closest('.off')) continue;
      var v = n.nodeValue;
      if (n === r.endContainer) v = v.slice(0, r.endOffset);
      if (n === r.startContainer) v = v.slice(r.startOffset);
      var label = el && el.closest('text');
      if (label !== last && out && !/\s$/.test(out)) out += ' ';
      last = label;
      out += v;
    }
    return out;
  }
  function selectionIn(t) {
    var s = window.getSelection && getSelection();
    if (!s || s.isCollapsed || !s.rangeCount) return null;
    var r = s.getRangeAt(0);
    if (clean(textOf(r)).length < 3) return null;
    if (targetFor(r.startContainer) !== t || targetFor(r.endContainer) !== t) return null;
    var common = r.commonAncestorContainer.nodeType === 1 ? r.commonAncestorContainer : r.commonAncestorContainer.parentElement;
    if (common && common.closest(NOQUOTE)) return null;
    return quoteOf(r, t);
  }
  function quoteOf(r, t) {
    var root = t.scope.filter(function (s) { return s.contains(r.startContainer); })[0] || t.el;
    var before = document.createRange(), after = document.createRange();
    before.selectNodeContents(root); before.setEnd(r.startContainer, r.startOffset);
    after.selectNodeContents(root); after.setStart(r.endContainer, r.endOffset);
    var q = clean(textOf(r));
    if (q.length > 600) q = q.slice(0, 599) + '…';
    return {
      quote: q,
      prefix: textOf(before).replace(/\s+/g, ' ').slice(-40).replace(/^\s+/, ''),
      suffix: textOf(after).replace(/\s+/g, ' ').slice(0, 40).replace(/\s+$/, '')
    };
  }

  /* -- sending -- */
  function post(data, again) {
    return fetch(API, {
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(Object.assign({
        browser: BROWSER, page: PAGE, page_title: document.title.slice(0, 200), version: VERSION, device: DEVICE
      }, data))
    }).then(function (r) {
      if (!r.ok) throw new Error(String(r.status));
      return r.json();
    }).catch(function (e) {
      // No connection, or the server briefly away (a redeploy, a restart): once more after a moment.
      if (again || !(e.name === 'TypeError' || /^50[234]$/.test(e.message))) throw e;
      return new Promise(function (ok) { setTimeout(ok, 1500); }).then(function () { return post(data, true); });
    });
  }
  /* What went wrong, with the server's status code so a participant can pass it on. */
  function failText(e) {
    if (e.message === '401') return 'Je toegang is verlopen. Herlaad de pagina en probeer het opnieuw.';
    var why = /^\d+$/.test(e.message) ? 'fout ' + e.message : e.name === 'TypeError' ? 'geen verbinding' : 'onverwacht antwoord';
    return 'Versturen lukte niet (' + why + '). Probeer het zo nog eens.';
  }
  function nameField() {
    var i = h('input', 'fb-name');
    i.type = 'text'; i.maxLength = 80; i.autocomplete = 'name';
    i.placeholder = 'Je naam (mag leeg)'; i.setAttribute('aria-label', 'Je naam, mag leeg');
    i.value = load('courseware-feedback-name', '');
    return i;
  }
  function chips(kind, cls) {
    var row = h('div', cls || 'fb-chips');
    CHOICES[kind].forEach(function (c) {
      var b = h('button', 'fb-chip fb-' + c[3]);
      b.type = 'button'; b.setAttribute('data-v', c[0]); b.setAttribute('aria-pressed', 'false');
      b.innerHTML = svg(c[2]) + '<span></span>';
      b.lastChild.textContent = c[1];
      row.appendChild(b);
    });
    return row;
  }
  function press(row, v) {
    [].forEach.call(row.children, function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-v') === v)); });
  }

  /* -- the panel under a heading or a step -- */
  var open = null;
  function openPanel(t, quote) {
    if (DOCENT) { openDocent(t); return; }
    if (open && open.t === t) { if (quote) setQuote(quote); open.first().focus(); return; }
    closePanel(false);
    var p = h('div', 'fb-panel');
    p.id = 'fb-' + t.key;
    p.setAttribute('role', 'group');
    p.setAttribute('aria-label', 'Feedback over: ' + t.title);
    var qbox = h('blockquote', 'fb-q');
    qbox.hidden = true;
    var row = chips(t.kind);
    var text = h('textarea');
    text.rows = 2; text.maxLength = 2000;
    text.placeholder = t.kind === 'step' ? 'Wat ging er mis? Een foutmelding mag je plakken.' : 'Toelichting (mag leeg)';
    text.setAttribute('aria-label', 'Toelichting');
    var actions = h('div', 'fb-actions'), name = nameField(), send = h('button', 'fb-send', 'Verstuur');
    send.type = 'button'; send.disabled = true;
    actions.appendChild(name); actions.appendChild(send);
    var msg = h('p', 'fb-msg'); msg.setAttribute('role', 'status');
    var close = h('button', 'fb-iconbtn fb-close');
    close.type = 'button'; close.innerHTML = svg('x'); close.setAttribute('aria-label', 'Sluiten');
    [close, qbox, row, text, actions, msg].forEach(function (e) { p.appendChild(e); });
    t.after.parentNode.insertBefore(p, t.after.nextSibling);

    var state = { t: t, p: p, choice: '', quote: null, first: function () { return row.firstChild; } };
    open = state;
    function update() { send.disabled = !(state.choice || clean(text.value)); }
    function setQuoteLocal(q) { state.quote = q; qbox.hidden = !q; qbox.textContent = q ? '“' + q.quote + '”' : ''; }
    state.setQuote = setQuoteLocal;
    setQuoteLocal(quote);
    row.addEventListener('click', function (e) {
      var b = e.target.closest('.fb-chip');
      if (!b) return;
      state.choice = state.choice === b.getAttribute('data-v') ? '' : b.getAttribute('data-v');
      press(row, state.choice);
      update();
    });
    text.addEventListener('input', update);
    close.addEventListener('click', function () { closePanel(true); });
    p.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); closePanel(true); } });
    send.addEventListener('click', function () {
      send.disabled = true; msg.textContent = 'Versturen…'; msg.className = 'fb-msg';
      var q = state.quote || {};
      post({
        id: uuid(), kind: t.kind, anchor: t.key, anchor_title: t.title.slice(0, 200), pos: t.pos,
        choice: state.choice, text: text.value.slice(0, 2000), name: clean(name.value).slice(0, 80),
        quote: q.quote || '', prefix: q.prefix || '', suffix: q.suffix || ''
      }).then(function () {
        store('courseware-feedback-name', clean(name.value));
        sentHere[t.key] = 1; SENT[PAGE] = sentHere; store('courseware-feedback-sent', SENT);
        t.btn.classList.add('fb-sent');
        p.classList.add('fb-done');
        msg.className = 'fb-msg fb-ok';
        msg.innerHTML = svg('check') + '<span></span>';
        msg.lastChild.textContent = 'Bedankt!' + (state.choice === 'lukt-niet' ? ' ' + HELP : '');
        setTimeout(function () { if (open === state) closePanel(p.contains(document.activeElement)); }, state.choice === 'lukt-niet' ? 5000 : 1800);
      }, function (err) {
        msg.className = 'fb-msg fb-err';
        msg.textContent = failText(err);
        update();
      });
    });
    t.btn.setAttribute('aria-expanded', 'true');
    t.btn.setAttribute('aria-controls', p.id);
    requestAnimationFrame(function () { p.classList.add('fb-in'); });
    row.firstChild.focus({ preventScroll: true });
    p.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }
  function setQuote(q) { if (open && open.setQuote) open.setQuote(q); }
  function closePanel(refocus) {
    if (!open) return;
    var o = open;
    open = null;
    o.p.remove();
    o.t.btn.setAttribute('aria-expanded', 'false');
    o.t.btn.removeAttribute('aria-controls');
    if (refocus) o.t.btn.focus({ preventScroll: true });
  }

  /* -- with a mouse: a small button by selected text -- */
  if (FINE && !DOCENT && targets.length) {
    var selBtn = h('button', 'fb-sel'), pending = null;
    selBtn.type = 'button';
    selBtn.innerHTML = svg('bubble') + '<span>Feedback</span>';
    selBtn.hidden = true;
    document.body.appendChild(selBtn);
    var hideSel = function () { selBtn.hidden = true; pending = null; };
    var checkSel = function () {
      var s = getSelection();
      if (!s || s.isCollapsed || !s.rangeCount) return hideSel();
      var r = s.getRangeAt(0), t = targetFor(r.startContainer), q = t && selectionIn(t);
      if (!q) return hideSel();
      pending = { t: t, q: q };
      // Above the selection, centred on it, so it covers no text you are reading; below when there is no room.
      var rects = r.getClientRects(), all = r.getBoundingClientRect();
      var first = rects[0] || all, last = rects[rects.length - 1] || all;
      selBtn.hidden = false;
      var w = selBtn.offsetWidth, ht = selBtn.offsetHeight, vw = document.documentElement.clientWidth;
      var x = Math.min(Math.max(8, all.left + all.width / 2 - w / 2), vw - w - 8);
      var y = first.top - ht - 8 >= 8 ? first.top - ht - 8 : last.bottom + 8;
      selBtn.style.left = (x + window.scrollX) + 'px';
      selBtn.style.top = (y + window.scrollY) + 'px';
    };
    selBtn.addEventListener('mousedown', function (e) { e.preventDefault(); });
    selBtn.addEventListener('click', function () {
      var p = pending;
      hideSel();
      if (!p) return;
      getSelection().removeAllRanges();
      openPanel(p.t, p.q);
    });
    document.addEventListener('mouseup', function (e) {
      if (e.target.closest && e.target.closest('.fb-sel')) return;
      setTimeout(checkSel, 0);
    });
    document.addEventListener('keyup', function (e) { if (e.shiftKey) checkSel(); });
    document.addEventListener('selectionchange', function () {
      var s = getSelection();
      if (!s || s.isCollapsed) hideSel();
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') hideSel(); });
    window.addEventListener('resize', hideSel);
  }

  /* -- the question at the end of the page -- */
  var endEl = document.querySelector('[data-feedback-end]'), endT = null;
  if (endEl) {
    endT = { kind: 'end', key: 'einde', title: endEl.getAttribute('data-feedback-end') || 'Hoe ging het?', el: endEl, pos: 9999 };
    used.einde = 1;
    var END = load('courseware-feedback-end', {}), mine = END[PAGE] || {};
    var box = h('div', 'fb-end');
    box.appendChild(h('h4', null, endT.title));
    var faces = chips('end', 'fb-faces');
    box.appendChild(faces);
    var more = h('div', 'fb-more');
    var durRow = null;
    if (endEl.hasAttribute('data-feedback-time')) {
      more.appendChild(h('span', 'fb-label', 'Hoeveel tijd kostte het?'));
      durRow = h('div', 'fb-chips fb-small');
      DURATIONS.forEach(function (d) {
        var b = h('button', 'fb-chip fb-blue', d[1]);
        b.type = 'button'; b.setAttribute('data-v', d[0]); b.setAttribute('aria-pressed', 'false');
        durRow.appendChild(b);
      });
      more.appendChild(durRow);
    }
    var etext = h('textarea');
    etext.rows = 2; etext.maxLength = 2000; etext.placeholder = 'Nog iets kwijt? (mag leeg)';
    etext.setAttribute('aria-label', 'Nog iets kwijt?');
    var eactions = h('div', 'fb-actions'), ename = nameField(), esend = h('button', 'fb-send', 'Verstuur');
    esend.type = 'button';
    eactions.appendChild(ename); eactions.appendChild(esend);
    more.appendChild(etext); more.appendChild(eactions);
    var emsg = h('p', 'fb-msg'); emsg.setAttribute('role', 'status');
    box.appendChild(more); box.appendChild(emsg);
    endEl.appendChild(box);

    var remember = function () { END[PAGE] = mine; store('courseware-feedback-end', END); };
    var thanks = function () {
      emsg.className = 'fb-msg fb-ok';
      emsg.innerHTML = svg('check') + '<span>Bedankt voor je reactie.</span>';
    };
    var queue = Promise.resolve();   // one save at a time: quick clicks on the faces update the same item
    var sendEnd = function (final) {
      mine.id = mine.id || uuid();
      emsg.className = 'fb-msg'; emsg.textContent = final ? 'Versturen…' : '';
      esend.disabled = true;
      var data = {
        id: mine.id, kind: 'end', anchor: 'einde', anchor_title: endT.title.slice(0, 200), pos: 9999,
        choice: mine.choice, duration: mine.duration || '', text: etext.value.slice(0, 2000),
        name: clean(ename.value).slice(0, 80)
      };
      var sent = queue.then(function () { return post(data); });
      queue = sent.catch(function () {});
      return sent.then(function () {
        mine.sent = final || mine.sent;
        remember();
        esend.disabled = false;
        if (final) { store('courseware-feedback-name', clean(ename.value)); box.classList.remove('fb-open'); thanks(); }
      }, function (err) {
        esend.disabled = false;
        emsg.className = 'fb-msg fb-err';
        emsg.textContent = failText(err);
      });
    };
    if (!DOCENT) {
      if (mine.choice) press(faces, mine.choice);
      if (durRow && mine.duration) press(durRow, mine.duration);
      if (mine.sent) thanks();
      faces.addEventListener('click', function (e) {
        var b = e.target.closest('.fb-chip');
        if (!b) return;
        mine.choice = b.getAttribute('data-v');
        press(faces, mine.choice);
        box.classList.add('fb-open');
        sendEnd(false);   // the face counts straight away; the rest is extra
      });
      if (durRow) durRow.addEventListener('click', function (e) {
        var b = e.target.closest('.fb-chip');
        if (!b) return;
        mine.duration = mine.duration === b.getAttribute('data-v') ? '' : b.getAttribute('data-v');
        press(durRow, mine.duration);
      });
      esend.addEventListener('click', function () { sendEnd(true); });
    }
  }

  /* -- instructor view: ?docent -- */
  var counts = {};
  if (DOCENT) {
    document.documentElement.classList.add('fb-docent');
    var bar = h('div', 'fb-bar');
    bar.setAttribute('role', 'status');
    document.body.appendChild(bar);
    fetch(API + '?page=' + encodeURIComponent(PAGE), { credentials: 'same-origin' }).then(function (r) {
      if (r.status === 401 || r.status === 503) {
        bar.appendChild(h('span', null, 'Docentweergave'));
        var a = h('a', null, r.status === 401 ? 'Log in' : 'DOCENT_KEY ontbreekt');
        a.href = '/feedback/?terug=' + encodeURIComponent(location.pathname + location.search);
        bar.appendChild(a);
        return null;
      }
      if (!r.ok) throw new Error(String(r.status));
      return r.json();
    }).then(function (d) { if (d) showDocent(d.items || []); }, function () {
      bar.textContent = 'Feedback ophalen lukte niet.';
    });
  }
  function when(iso) {
    try { return new Date(iso).toLocaleString('nl-NL', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }); }
    catch (e) { return iso; }
  }
  function itemEl(it) {
    var li = h('li', 'fb-item' + (it.done ? ' fb-isdone' : ''));
    var top = h('div', 'fb-itop');
    var c = it.choice && (choice(it.kind, it.choice));
    if (c) { var tag = h('span', 'fb-tag fb-' + c[3]); tag.innerHTML = svg(c[2]) + '<span></span>'; tag.lastChild.textContent = c[1]; top.appendChild(tag); }
    if (it.duration) top.appendChild(h('span', 'fb-tag', (DURATIONS.concat(OLD_DURATIONS).filter(function (d) { return d[0] === it.duration; })[0] || ['', it.duration])[1]));
    top.appendChild(h('span', 'fb-who', (it.name || 'anoniem') + ' · ' + when(it.created) + (it.done ? ' · afgehandeld' : '')));
    li.appendChild(top);
    if (it.quote) li.appendChild(h('blockquote', null, '“' + it.quote + '”'));
    if (it.text) li.appendChild(h('p', null, it.text));
    return li;
  }
  function showDocent(items) {
    var byKey = {}, open_ = 0;
    items.forEach(function (it) { (byKey[it.anchor] = byKey[it.anchor] || []).push(it); if (!it.done) open_++; });
    counts = byKey;
    targets.forEach(function (t) {
      var n = (byKey[t.key] || []).length;
      if (!n) return;
      var badge = h('span', 'fb-count', String(n));
      t.btn.appendChild(badge);
      t.btn.classList.add('fb-has-items');
      t.btn.setAttribute('aria-label', n + ' reacties over: ' + t.title);
    });
    var known = {};
    targets.forEach(function (t) { known[t.key] = 1; });
    known.einde = 1;
    var lost = items.filter(function (it) { return !known[it.anchor]; }).length;
    bar.appendChild(h('span', null, 'Docentweergave'));
    bar.appendChild(h('b', null, items.length + (items.length === 1 ? ' reactie' : ' reacties')));
    if (open_ !== items.length) bar.appendChild(h('span', null, open_ + ' open'));
    if (lost) bar.appendChild(h('span', null, lost + ' bij onderdelen die niet meer op de pagina staan'));
    var a = h('a', null, 'Alle feedback');
    a.href = '/feedback/';
    bar.appendChild(a);
    if (endT) showEndSummary(byKey.einde || []);
  }
  function openDocent(t) {
    if (open && open.t === t) { closePanel(true); return; }
    closePanel(false);
    var list = counts[t.key] || [];
    var p = h('div', 'fb-panel fb-in');
    p.id = 'fb-' + t.key;
    var close = h('button', 'fb-iconbtn fb-close');
    close.type = 'button'; close.innerHTML = svg('x'); close.setAttribute('aria-label', 'Sluiten');
    close.addEventListener('click', function () { closePanel(true); });
    p.appendChild(close);
    if (!list.length) p.appendChild(h('p', 'fb-msg', 'Nog geen reacties.'));
    var ul = h('ul', 'fb-items');
    list.forEach(function (it) { ul.appendChild(itemEl(it)); });
    p.appendChild(ul);
    t.after.parentNode.insertBefore(p, t.after.nextSibling);
    open = { t: t, p: p };
    t.btn.setAttribute('aria-expanded', 'true');
  }
  function showEndSummary(list) {
    var box = endT.el.querySelector('.fb-end');
    box.classList.add('fb-summary');
    var n = {};
    list.forEach(function (it) { n[it.choice] = (n[it.choice] || 0) + 1; if (it.duration) n[it.duration] = (n[it.duration] || 0) + 1; });
    [].forEach.call(box.querySelectorAll('.fb-chip'), function (b) {
      b.disabled = true;
      b.appendChild(h('span', 'fb-count', String(n[b.getAttribute('data-v')] || 0)));
    });
    var ul = h('ul', 'fb-items');
    list.filter(function (it) { return it.text; }).forEach(function (it) { ul.appendChild(itemEl(it)); });
    box.appendChild(ul);
    box.classList.add('fb-open');
    box.querySelector('textarea').hidden = true;
    box.querySelector('.fb-actions').hidden = true;
  }

  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && open) closePanel(true); });

  /* for the instructor's list page (feedback/docent.html) */
  window.CoursewareFeedback = { svg: svg, h: h, itemEl: itemEl, choices: CHOICES, durations: DURATIONS.concat(OLD_DURATIONS) };
})();
