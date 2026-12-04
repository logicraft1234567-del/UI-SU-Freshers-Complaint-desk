/* Executive dashboard behaviour. */
(function () {
  'use strict';
  var U = window.UD || {}, $ = function (s, r) { return (r || document).querySelector(s); }, $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* floating rail: opens when the cursor moves onto it, closes when it leaves or once you pick something.
     It reacts to real pointer movement (not to a page that merely loads under a resting cursor), so it never flickers open after a click.
     Keyboard users get the same opening through :focus-visible in the CSS. */
  var rail = $('.sidebar');
  if (rail && window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
    var openT = 0, closeT = 0, locked = false;
    var openRail = function () { clearTimeout(closeT); if (!rail.classList.contains('is-open') && !openT) openT = setTimeout(function () { openT = 0; rail.classList.add('is-open'); }, 90); };
    var closeRail = function (wait) { clearTimeout(openT); openT = 0; clearTimeout(closeT); closeT = setTimeout(function () { rail.classList.remove('is-open'); }, wait); };
    rail.addEventListener('pointermove', function (e) { if (!locked && (e.pointerType === 'mouse' || e.pointerType === 'pen')) openRail(); }, { passive: true });
    rail.addEventListener('pointerleave', function () { locked = false; closeRail(160); });
    rail.addEventListener('click', function (e) { if (e.target.closest('a, button')) { locked = true; closeRail(0); } });
  }

  /* password show/hide */
  $$('[data-pw-toggle]').forEach(function (b) { b.addEventListener('click', function () {
    var i = b.previousElementSibling, show = i.type === 'password'; i.type = show ? 'text' : 'password'; b.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
  }); });

  /* count-up numbers and bar fills (real values only; animation is on arrival) */
  $$('[data-count-up]').forEach(function (el) {
    var n = parseInt(el.dataset.countUp, 10) || 0; if (reduce || n < 2) return;
    var t0 = performance.now(), d = 700; el.textContent = '0';
    (function f(t) { var p = Math.min(1, (t - t0) / d); el.textContent = Math.round(n * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(f); })(t0);
  });
  requestAnimationFrame(function () { requestAnimationFrame(function () {
    $$('[data-w]').forEach(function (el) { el.style.setProperty('--s', (parseFloat(el.dataset.w) || 0) / 100); });
    $$('[data-h]').forEach(function (el) { el.style.setProperty('--s', (parseFloat(el.dataset.h) || 0) / 100); });
  }); });

  /* confirm dialog for risky actions */
  var dlg = $('#confirm-dialog');
  function confirmThen(title, text, cb) {
    if (!dlg || !dlg.showModal) { if (window.confirm(title)) cb(); return; }
    $('#cd-title').textContent = title; $('#cd-text').textContent = text || '';
    dlg.showModal();
    var yes = $('[data-confirm-yes]', dlg), no = $('[data-confirm-no]', dlg);
    function done(ok) { yes.onclick = no.onclick = null; dlg.onclose = null; dlg.close(); if (ok) cb(); }
    yes.onclick = function () { done(true); }; no.onclick = function () { done(false); }; dlg.onclose = function () { yes.onclick = no.onclick = null; };
  }
  document.addEventListener('submit', function (e) {
    var f = e.target; if (f.dataset.confirmed) return;
    var always = f.hasAttribute('data-confirm-always'), vals = f.dataset.confirmValues;
    var need = always || (vals && f.elements.status && vals.split(',').indexOf(f.elements.status.value) > -1);
    if (!need) return;
    e.preventDefault(); e.stopImmediatePropagation();
    var title = f.dataset.confirmTitle || 'Are you sure?', text = f.dataset.confirmText || '';
    if (vals && f.elements.status) title = 'Mark this case as ' + f.elements.status.options[f.elements.status.selectedIndex].text.toLowerCase() + '?';
    confirmThen(title, text, function () { f.dataset.confirmed = '1'; f.requestSubmit ? f.requestSubmit() : f.submit(); });
  }, true);

  /* case conversation: composer modes, autosize, scroll to latest */
  var cs = $('#case-scroll'); if (cs) { var end = $('#thread-end'); if (end) end.scrollIntoView({ block: 'end' }); document.body.classList.add('in-case'); }
  var comp = $('[data-desk-composer]');
  if (comp) {
    var kind = $('input[name="kind"]', comp), ta = $('textarea', comp), tabs = $$('.mode-tabs button', comp);
    function setMode(m) {
      kind.value = m; comp.classList.toggle('is-note', m === 'note');
      tabs.forEach(function (t) { t.setAttribute('aria-selected', t.dataset.mode === m ? 'true' : 'false'); });
      ta.placeholder = ta.dataset['ph' + (m === 'note' ? 'Note' : 'Exec')]; ta.focus({ preventScroll: true });
      var aw = $('[data-await]', comp); if (aw && m === 'note') aw.checked = false;
    }
    tabs.forEach(function (t) { t.addEventListener('click', function () { setMode(t.dataset.mode); }); });
    ta.addEventListener('input', function () { ta.style.height = 'auto'; ta.style.height = Math.min(ta.scrollHeight + 2, 160) + 'px'; });
    ta.addEventListener('keydown', function (e) { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); $('form', comp).requestSubmit(); } });
    $('form', comp).addEventListener('submit', function (e) {
      if (!ta.value.trim()) { e.preventDefault(); ta.focus(); U.toast && U.toast('Write a message first.', 'error'); return; }
      var b = $('.send', comp); b.classList.add('is-loading'); b.disabled = true; setTimeout(function () { b.disabled = false; }, 4000);
    });
  }

  /* case list: live search, chip filters, sheet filters, load more (partial HTML) */
  var rows = $('#rows');
  if (rows) {
    var base = rows.dataset.rowsUrl, keepUrl = rows.dataset.keepUrl === '1';
    var params = new URLSearchParams(keepUrl ? location.search : '');
    ['partial', 'page'].forEach(function (k) { params.delete(k); });
    var search = $('[data-search]'), timer = null, seq = 0;
    function skeleton() { var h = '<div class="skeleton">'; for (var i = 0; i < 5; i++) h += '<div class="row"><span class="avatar"></span><span><span class="sk" style="width:60%"></span><span class="sk" style="width:90%"></span><span class="sk" style="width:40%"></span></span></div>'; return h + '</div>'; }
    function load(append, page) {
      var my = ++seq, p = new URLSearchParams(params); p.set('partial', '1'); if (page) p.set('page', page);
      if (!append) rows.innerHTML = skeleton();
      return fetch(base + '?' + p.toString(), { headers: { 'X-Requested-With': 'fetch' }, credentials: 'same-origin' }).then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (html) {
        if (my !== seq) return;
        if (append) { var m = $('.more-row', rows); if (m) m.remove(); rows.insertAdjacentHTML('beforeend', html); } else rows.innerHTML = html;
        if (!append && keepUrl) { var q = params.toString(); history.replaceState(null, '', location.pathname + (q ? '?' + q : '')); }
        syncChips();
      }).catch(function () { rows.innerHTML = '<div class="rows-empty"><div class="empty"><h3>Couldn’t load cases</h3><p>Check your connection and try again.</p><button class="btn btn-ghost btn-sm" type="button" data-retry>Retry</button></div></div>'; });
    }
    function syncChips() {
      $$('.chips [data-set]').forEach(function (c) { var kv = c.dataset.set.split('='); var cur = params.get(kv[0]) || (kv[0] === 'status' ? 'open' : ''); c.setAttribute('aria-pressed', cur === kv[1] && !params.get('unread') ? 'true' : 'false'); });
      $$('.chips [data-toggle]').forEach(function (c) { var kv = c.dataset.toggle.split('='); c.setAttribute('aria-pressed', params.get(kv[0]) === kv[1] ? 'true' : 'false'); });
    }
    if (search) {
      var form = search.form; form.addEventListener('submit', function (e) { e.preventDefault(); params.set('q', search.value.trim()); if (!search.value.trim()) params.delete('q'); load(); });
      search.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(function () { var v = search.value.trim(); v ? params.set('q', v) : params.delete('q'); load(); }, 280); });
    }
    document.addEventListener('click', function (e) {
      var s = e.target.closest('[data-set]'), t = e.target.closest('[data-toggle]'), m = e.target.closest('[data-more]'), r = e.target.closest('[data-retry]');
      if (s) { var kv = s.dataset.set.split('='); params.set(kv[0], kv[1]); params.delete('unread'); load(); }
      else if (t) { var k = t.dataset.toggle.split('='); params.get(k[0]) === k[1] ? params.delete(k[0]) : params.set(k[0], k[1]); load(); }
      else if (m) { m.classList.add('is-loading'); load(true, m.dataset.more); }
      else if (r) load();
    });
    var ff = $('[data-filter-form]');
    if (ff) {
      ff.addEventListener('submit', function (e) { e.preventDefault(); ['status', 'urgency', 'category', 'who'].forEach(function (k) { var v = ff.elements[k].value; v ? params.set(k, v) : params.delete(k); }); if (U.setSheet) U.setSheet('filter-sheet', false); load(); });
      $('[data-filter-clear]', ff).addEventListener('click', function () { params = new URLSearchParams(); if (search) { search.value = ''; } ff.reset(); ['status', 'urgency', 'category', 'who'].forEach(function (k) { ff.elements[k].value = k === 'status' ? 'open' : ''; }); if (U.setSheet) U.setSheet('filter-sheet', false); load(); });
    }
  }

  /* notifications: refresh badges and announce new urgent/unread cases */
  var pulseUrl = document.body.dataset.pulse, lastUnread = parseInt(document.body.dataset.unread || '0', 10), lastUrgent = parseInt(document.body.dataset.urgent || '0', 10);
  var baseTitle = document.title;
  function setCount(sel, n) { $$(sel).forEach(function (el) { el.textContent = n > 99 ? '99+' : n; el.classList.toggle('is-zero', !n); }); }
  function applyTitle(n) { document.title = (n ? '(' + n + ') ' : '') + baseTitle.replace(/^\(\d+\)\s/, ''); }
  applyTitle(lastUnread);
  if (pulseUrl && !$('.login-page')) {
    setInterval(function () {
      if (document.hidden) return;
      fetch(pulseUrl, { credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } }).then(function (r) { return r.ok ? r.json() : null; }).then(function (c) {
        if (!c) return;
        setCount('[data-count-unread]', c.unread); setCount('[data-count-urgent]', c.urgent); setCount('[data-count-mine]', c.mine_unread); applyTitle(c.unread);
        var bell = $('[data-bell-dot]'); if (bell) bell.style.display = c.urgent ? '' : 'none';
        if (c.urgent > lastUrgent) U.toast && U.toast('A new emergency or urgent complaint has arrived.', 'error');
        else if (c.unread > lastUnread) U.toast && U.toast('You have new complaint activity.');
        lastUnread = c.unread; lastUrgent = c.urgent;
      }).catch(function () {});
    }, 40000);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) document.dispatchEvent(new Event('desk:refresh')); });
  }
})();
