/* UI'SU Freshers Desk — shared behaviour (vanilla JS, no inline scripts). */
(function () {
  'use strict';
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  window.UD = { $: $, $$: $$, reduce: reduce };

  /* toasts */
  function dismissToast(t) { t.classList.add('is-leaving'); setTimeout(function () { t.remove(); }, 260); }
  window.UD.toast = function (text, kind) {
    var box = $('#toasts'); if (!box) return;
    var t = document.createElement('div'); t.className = 'toast ' + (kind ? 'is-' + kind : ''); t.setAttribute('data-toast', '');
    var s = document.createElement('span'); s.textContent = text; t.appendChild(s);
    var b = document.createElement('button'); b.type = 'button'; b.setAttribute('aria-label', 'Dismiss'); b.textContent = '×'; b.setAttribute('data-toast-close', ''); t.appendChild(b);
    box.appendChild(t); setTimeout(function () { dismissToast(t); }, 5200);
  };
  $$('[data-toast]').forEach(function (t) { setTimeout(function () { if (t.isConnected) dismissToast(t); }, 5600); });
  document.addEventListener('click', function (e) {
    var c = e.target.closest('[data-toast-close]'); if (c) dismissToast(c.closest('.toast'));
  });

  /* bottom sheets */
  var openSheet = null, lastFocus = null;
  function setSheet(id, open) {
    var s = document.getElementById(id); if (!s) return;
    var bd = $('.sheet-backdrop[data-for="' + id + '"]') || $('.sheet-backdrop');
    s.classList.toggle('is-open', open); if (bd) bd.classList.toggle('is-open', open);
    document.body.style.overflow = open ? 'hidden' : '';
    if (open) { lastFocus = document.activeElement; openSheet = s; var f = $('a,button,input,select,textarea', s); if (f) setTimeout(function () { f.focus({ preventScroll: true }); }, 60); }
    else { openSheet = null; if (lastFocus) lastFocus.focus({ preventScroll: true }); }
  }
  window.UD.setSheet = setSheet;
  document.addEventListener('click', function (e) {
    var o = e.target.closest('[data-sheet-open]'); if (o) { e.preventDefault(); setSheet(o.getAttribute('data-sheet-open'), true); return; }
    if (e.target.closest('[data-sheet-close]')) { var s = $('.sheet.is-open'); if (s) setSheet(s.id, false); }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && openSheet) setSheet(openSheet.id, false); });

  /* hero: spotlight + crest tilt */
  var hero = $('[data-hero]');
  if (hero && !reduce) {
    var crest = $('[data-crest] .crest', hero), stage = $('[data-crest]', hero);
    hero.addEventListener('pointermove', function (e) {
      var r = hero.getBoundingClientRect();
      hero.style.setProperty('--mx', (e.clientX - r.left) + 'px'); hero.style.setProperty('--my', (e.clientY - r.top) + 'px');
      if (crest && stage) {
        var s = stage.getBoundingClientRect(), dx = (e.clientX - (s.left + s.width / 2)) / s.width, dy = (e.clientY - (s.top + s.height / 2)) / s.height;
        crest.style.setProperty('--ry', (dx * 14).toFixed(2) + 'deg'); crest.style.setProperty('--rx', (-dy * 14).toFixed(2) + 'deg');
        crest.style.setProperty('--tx', (dx * 8).toFixed(1) + 'px'); crest.style.setProperty('--ty', (dy * 8).toFixed(1) + 'px');
      }
    });
    hero.addEventListener('pointerleave', function () { if (crest) ['--rx', '--ry', '--tx', '--ty'].forEach(function (p) { crest.style.removeProperty(p); }); });
  }

  /* "what happens next" line fills as it scrolls into view */
  var steps = $('[data-steps]');
  if (steps) {
    var items = $$('.step', steps);
    if (reduce || !('IntersectionObserver' in window)) items.forEach(function (s) { s.style.setProperty('--fill', '100%'); });
    else {
      var io = new IntersectionObserver(function (en) {
        en.forEach(function (x) { if (x.isIntersecting) { var i = items.indexOf(x.target); setTimeout(function () { x.target.style.transition = ''; animateFill(x.target); }, i * 450); io.unobserve(x.target); } });
      }, { threshold: .6 });
      items.forEach(function (s) { io.observe(s); });
    }
  }
  function animateFill(el) { var t0 = performance.now(); (function f(t) { var p = Math.min(1, (t - t0) / 700); el.style.setProperty('--fill', (p * 100) + '%'); if (p < 1) requestAnimationFrame(f); })(t0); }

  /* reference-code inputs: UD-XXXX-XXXX-XXXX as you type */
  $$('[data-code-form] input[name="reference"]').forEach(function (inp) {
    inp.addEventListener('input', function () {
      var raw = inp.value.toUpperCase().replace(/[^A-Z0-9]/g, '');
      if (raw.indexOf('UD') === 0) raw = raw.slice(2);
      raw = raw.slice(0, 12);
      var out = raw.match(/.{1,4}/g) || [];
      inp.value = raw ? 'UD-' + out.join('-') : '';
    });
    inp.addEventListener('keydown', function (e) { if (e.key === 'Backspace' && /^UD-?$/.test(inp.value)) inp.value = ''; });
  });

  /* copy buttons */
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-copy]'); if (!b) return;
    var src = $(b.getAttribute('data-copy')); if (!src) return;
    var text = src.textContent.trim();
    var done = function () { b.classList.add('is-done'); var l = $('span', b); if (l) l.textContent = 'Copied'; setTimeout(function () { b.classList.remove('is-done'); if (l) l.textContent = 'Copy'; }, 2000); };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done, function () { fallback(); });
    else fallback();
    function fallback() { var r = document.createRange(); r.selectNodeContents(src); var s = getSelection(); s.removeAllRanges(); s.addRange(r); try { document.execCommand('copy'); done(); } catch (x) { window.UD.toast('Select the code and copy it manually.', 'error'); } }
  });

  /* auto-growing textareas */
  function grow(t) { t.style.height = 'auto'; t.style.height = Math.min(t.scrollHeight + 2, parseInt(getComputedStyle(t).maxHeight) || 200) + 'px'; }
  $$('[data-composer] textarea, #chat-q').forEach(function (t) { t.addEventListener('input', function () { grow(t); }); });

  /* submit buttons: show what the site is doing (spinner + label), block double sends, fly the paper plane */
  var LABELS = { 'Send complaint': 'Sending your complaint…', 'Track complaint': 'Looking it up…', 'Sign in': 'Signing in…', 'Create account': 'Creating your account…', 'Send feedback': 'Sending…', 'Update password': 'Saving…' };
  document.addEventListener('submit', function (e) {
    var f = e.target; if (!f.matches('form')) return;
    var btn = e.submitter && e.submitter.matches('button') ? e.submitter : $('button[type="submit"]', f);
    if (!btn || btn.hasAttribute('data-no-load')) return;
    setTimeout(function () {
      if (e.defaultPrevented || btn.classList.contains('is-loading')) return;
      btn.classList.add('is-loading'); btn.setAttribute('aria-busy', 'true');
      if (btn.classList.contains('send')) btn.classList.add('is-sending');
      var txt = btn.dataset.loadingText || LABELS[btn.textContent.trim()];
      if (txt && !btn.classList.contains('send')) { btn.dataset.orig = btn.innerHTML; var s = document.createElement('span'); s.textContent = txt; btn.innerHTML = ''; btn.appendChild(s); }
      showProgress();
    }, 0);
  });
  function resetButtons() { $$('.is-loading').forEach(function (b) { b.classList.remove('is-loading', 'is-sending'); b.removeAttribute('aria-busy'); if (b.dataset.orig) { b.innerHTML = b.dataset.orig; delete b.dataset.orig; } }); hideProgress(); }
  window.addEventListener('pageshow', function (e) { if (e.persisted) resetButtons(); });

  /* slim progress bar: the site always shows when it's working */
  var bar = document.createElement('div'); bar.className = 'nav-progress'; bar.setAttribute('aria-hidden', 'true'); document.body.appendChild(bar);
  function showProgress() { bar.classList.remove('is-done'); bar.classList.add('is-on'); }
  function hideProgress() { bar.classList.remove('is-on'); }
  document.addEventListener('click', function (e) {
    var a = e.target.closest('a[href]'); if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
    var h = a.getAttribute('href'); if (!h || h.charAt(0) === '#' || a.target === '_blank' || a.hasAttribute('download') || /^(mailto|tel):/.test(h) || (a.origin && a.origin !== location.origin)) return;
    showProgress();
  });
  window.UD.showProgress = showProgress; window.UD.hideProgress = hideProgress;

  /* press ripple on buttons and chips */
  document.addEventListener('pointerdown', function (e) {
    var t = e.target.closest('.btn, .chip, .send, .gate-opt, .tile .face, .tour-card'); if (!t || reduce) return;
    var r = t.getBoundingClientRect(), d = Math.max(r.width, r.height) * 1.6, s = document.createElement('span');
    s.className = 'ripple'; s.style.width = s.style.height = d + 'px'; s.style.left = (e.clientX - r.left - d / 2) + 'px'; s.style.top = (e.clientY - r.top - d / 2) + 'px';
    t.appendChild(s); setTimeout(function () { s.remove(); }, 650);
  }, { passive: true });

  /* gentle staggered reveal as things scroll into view (content is visible if JS or the observer is unavailable) */
  if (!reduce && 'IntersectionObserver' in window) {
    var targets = $$('.path-tile, .explore a, .news-item, .step, .safety, .tour-grid > *, .dir-card, details.acc, .panel, .stat, .d-panel, .item-card, .gate-opt');
    var seen = new IntersectionObserver(function (en) {
      en.forEach(function (x) { if (x.isIntersecting) { x.target.classList.add('rv-in'); seen.unobserve(x.target); } });
    }, { threshold: .12, rootMargin: '0px 0px -6% 0px' });
    targets.forEach(function (el, i) {
      var r = el.getBoundingClientRect();
      if (r.top < innerHeight * .92) return;           // already on screen: don't animate
      el.classList.add('rv'); el.style.setProperty('--rv-d', ((i % 4) * 60) + 'ms'); seen.observe(el);
    });
  }

  /* header "More" menu */
  $$('[data-menu]').forEach(function (m) {
    var btn = $('[data-menu-btn]', m);
    function set(o) { m.classList.toggle('is-open', o); btn.setAttribute('aria-expanded', o ? 'true' : 'false'); }
    btn.addEventListener('click', function (e) { e.stopPropagation(); set(!m.classList.contains('is-open')); });
    document.addEventListener('click', function (e) { if (!m.contains(e.target)) set(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { set(false); } });
  });

  /* thread: start at the newest message */
  var th = $('[data-thread]'); if (th && location.hash === '#thread') th.lastElementChild && th.lastElementChild.scrollIntoView({ block: 'end' });

  /* client-side filters (guide, directory) */
  $$('[data-filter]').forEach(function (inp) {
    var list = $(inp.getAttribute('data-filter')), sel = inp.getAttribute('data-filter-item'), empty = $('[data-filter-empty]');
    var group = '';
    function run() {
      var q = inp.value.trim().toLowerCase(), shown = 0;
      $$(sel, list).forEach(function (el) {
        var ok = (!q || el.textContent.toLowerCase().indexOf(q) > -1) && (!group || el.getAttribute('data-group') === group);
        el.hidden = !ok; if (ok) shown++;
        if (q && ok && el.tagName === 'DETAILS') el.open = true;
      });
      if (empty) empty.hidden = shown > 0;
    }
    inp.addEventListener('input', run);
    var chips = $('[data-group-chips]');
    if (chips) chips.addEventListener('click', function (e) {
      var c = e.target.closest('.chip'); if (!c) return;
      $$('.chip', chips).forEach(function (x) { x.setAttribute('aria-pressed', x === c ? 'true' : 'false'); });
      group = c.getAttribute('data-group'); run();
    });
  });
  if (location.hash && /^#g\d+$/.test(location.hash)) { var d = $(location.hash); if (d && d.tagName === 'DETAILS') d.open = true; }

  /* campus map: OpenStreetMap embed for the selected place */
  var map = $('[data-map]');
  if (map) {
    var frame = $('[data-frame]', map), link = $('[data-open-link]', map), places = $$('.place', map);
    function show(p) {
      places.forEach(function (x) { x.classList.toggle('is-on', x === p); });
      var lat = parseFloat(p.dataset.lat), lon = parseFloat(p.dataset.lon);
      if (!frame || isNaN(lat) || isNaN(lon)) { if (frame) frame.removeAttribute('src'); if (link) link.hidden = true; if (!p.dataset.lat) window.UD.toast('No map pin has been added for this place yet.'); return; }
      var d = 0.004;
      frame.src = 'https://www.openstreetmap.org/export/embed.html?bbox=' + [lon - d, lat - d, lon + d, lat + d].join('%2C') + '&layer=mapnik&marker=' + lat + '%2C' + lon;
      if (link) { link.hidden = false; link.href = 'https://www.openstreetmap.org/?mlat=' + lat + '&mlon=' + lon + '#map=18/' + lat + '/' + lon; }
    }
    places.forEach(function (p) { p.addEventListener('click', function () { show(p); }); });
    var first = places.filter(function (p) { return p.dataset.lat; })[0]; if (first) show(first);
  }
})();

/* intro video: loads only when someone presses play (saves students' mobile data) */
(function () {
  var dlg = document.getElementById('tour-dialog'); if (!dlg || !dlg.showModal) return;
  var v = document.getElementById('tour-video');
  document.addEventListener('click', function (e) {
    if (e.target.closest('[data-tour-open]')) {
      if (!v.getAttribute('src')) v.setAttribute('src', v.dataset.src);
      dlg.showModal();
      var p = v.play(); if (p && p.catch) p.catch(function () {});  // if autoplay is blocked the controls remain
    } else if (e.target.closest('[data-tour-close]') || e.target === dlg) { dlg.close(); }
  });
  dlg.addEventListener('close', function () { v.pause(); });
})();
