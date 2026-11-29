/* Multi-step complaint form. Works as one long form if JS is off; server validates everything again. */
(function () {
  'use strict';
  var form = document.querySelector('[data-flow]'); if (!form) return;
  var $ = function (s, r) { return (r || form).querySelector(s); }, $$ = function (s, r) { return Array.prototype.slice.call((r || form).querySelectorAll(s)); };
  var panes = $$('[data-pane]'), segs = $$('.progress .seg'), cur = 0;

  function fieldOf(el) { return el.closest('.field'); }
  function setError(el, msg) {
    var f = fieldOf(el); if (!f) return;
    clearError(el); f.classList.add('has-error');
    var p = document.createElement('p'); p.className = 'error'; p.setAttribute('role', 'alert'); p.setAttribute('data-js-error', '');
    p.innerHTML = '<svg class="i i-sm" aria-hidden="true"><use href="#i-alert"/></svg>'; var s = document.createElement('span'); s.textContent = msg; p.appendChild(s);
    f.appendChild(p);
  }
  function clearError(el) { var f = fieldOf(el); if (!f) return; f.classList.remove('has-error'); $$('[data-js-error], .error', f).forEach(function (e) { e.remove(); }); }

  function validate(i) {
    var ok = true, first = null, pane = panes[i];
    if (i === 0) {
      if (!$('input[name="category"]:checked')) { var g = $('.tile-grid', pane); setError(g, 'Choose the category that fits best.'); ok = false; first = g; }
    }
    if (i === 1) {
      $$('[data-min]', pane).forEach(function (el) {
        var min = parseInt(el.dataset.min, 10);
        if (el.value.trim().length < min) { setError(el, el.dataset.msg); ok = false; first = first || el; }
      });
    }
    if (i === 2) {
      if ($('input[name="identity"]:checked').value === 'identified') {
        var n = $('#id_contact_name'), e = $('#id_contact_email'), p = $('#id_contact_phone');
        if (!n.value.trim()) { setError(n, 'Enter your name, or switch to anonymous.'); ok = false; first = first || n; }
        if (!e.value.trim() && !p.value.trim()) { setError(e, 'Give an email or phone number so an executive can reach you.'); ok = false; first = first || e; }
        else if (e.value && !/^\S+@\S+\.\S+$/.test(e.value)) { setError(e, 'Enter a valid email address.'); ok = false; first = first || e; }
      }
    }
    if (first) { first.scrollIntoView({ block: 'center', behavior: 'smooth' }); if (first.focus && first.tagName !== 'DIV') first.focus({ preventScroll: true }); }
    return ok;
  }

  function go(i, dir) {
    cur = i;
    panes.forEach(function (p, idx) { p.hidden = idx !== i; if (idx === i) { p.style.setProperty('--dir', (dir || 1) * 24 + 'px'); p.style.animation = 'none'; void p.offsetWidth; p.style.animation = ''; } });
    segs.forEach(function (s, idx) { s.classList.toggle('is-done', idx < i); s.classList.toggle('is-current', idx === i); });
    var top = form.getBoundingClientRect().top + window.scrollY - 90; window.scrollTo({ top: Math.max(0, top), behavior: window.UD && window.UD.reduce ? 'auto' : 'smooth' });
    var h = $('h2', panes[i]); if (h) { h.setAttribute('tabindex', '-1'); h.focus({ preventScroll: true }); }
  }

  form.addEventListener('click', function (e) {
    if (e.target.closest('[data-next]')) { if (validate(cur)) go(cur + 1, 1); }
    else if (e.target.closest('[data-prev]')) go(cur - 1, -1);
  });
  // choosing a topic moves on by itself
  $$('input[name="category"]').forEach(function (r) { r.addEventListener('change', function () { clearError(r); setTimeout(function () { if (cur === 0) go(1, 1); }, 380); }); });
  $$('input, textarea', form).forEach(function (el) { el.addEventListener('input', function () { if (fieldOf(el) && fieldOf(el).classList.contains('has-error') && el.value.trim()) clearError(el); }); });

  // Enter inside a text input advances instead of submitting early
  form.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && e.target.tagName === 'INPUT' && e.target.type !== 'submit' && cur < panes.length - 1) { e.preventDefault(); if (validate(cur)) go(cur + 1, 1); }
  });

  // character counter
  var ta = $('[data-count]'); if (ta) { var out = document.getElementById(ta.dataset.count); var upd = function () { out.textContent = ta.value.length + ' / ' + ta.maxLength; }; ta.addEventListener('input', upd); upd(); }

  // reveal blocks driven by radios
  function syncReveals() {
    $$('[data-reveal]').forEach(function (r) {
      var kv = r.dataset.reveal.split('='), c = $('input[name="' + kv[0] + '"]:checked');
      r.classList.toggle('is-open', !!c && c.value === kv[1]);
    });
  }
  $$('input[type="radio"]').forEach(function (r) { r.addEventListener('change', syncReveals); });
  syncReveals();

  // evidence picker with previews; keeps input.files in sync via DataTransfer
  var input = $('#evidence'), list = $('#file-list'), drop = $('[data-drop]');
  if (input && window.DataTransfer) {
    var max = parseInt(input.dataset.max, 10), maxBytes = parseInt(input.dataset.maxBytes, 10), files = [];
    var okType = /\.(jpe?g|png|webp|pdf)$/i;
    function size(n) { return n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB'; }
    function sync() { var dt = new DataTransfer(); files.forEach(function (f) { dt.items.add(f); }); input.files = dt.files; }
    function render() {
      list.innerHTML = '';
      files.forEach(function (f, i) {
        var li = document.createElement('li'), thumb;
        if (f.type.indexOf('image/') === 0) { thumb = document.createElement('img'); thumb.alt = ''; thumb.src = URL.createObjectURL(f); thumb.onload = function () { URL.revokeObjectURL(thumb.src); }; }
        else { thumb = document.createElement('span'); thumb.className = 'fi'; thumb.innerHTML = '<svg class="i" aria-hidden="true"><use href="#i-file"/></svg>'; }
        var nm = document.createElement('span'); nm.className = 'nm'; nm.textContent = f.name; var sm = document.createElement('small'); sm.textContent = size(f.size); nm.appendChild(sm);
        var b = document.createElement('button'); b.type = 'button'; b.setAttribute('aria-label', 'Remove ' + f.name); b.innerHTML = '<svg class="i" aria-hidden="true"><use href="#i-x"/></svg>';
        b.addEventListener('click', function () { files.splice(i, 1); sync(); render(); });
        li.appendChild(thumb); li.appendChild(nm); li.appendChild(b); list.appendChild(li);
      });
    }
    function add(fl) {
      Array.prototype.forEach.call(fl, function (f) {
        if (files.length >= max) { window.UD.toast('You can attach up to ' + max + ' files.', 'error'); return; }
        if (!okType.test(f.name)) { window.UD.toast('“' + f.name + '” isn’t supported. Use JPG, PNG, WebP or PDF.', 'error'); return; }
        if (f.size > maxBytes) { window.UD.toast('“' + f.name + '” is over 5 MB.', 'error'); return; }
        if (files.some(function (x) { return x.name === f.name && x.size === f.size; })) return;
        files.push(f);
      });
      sync(); render();
    }
    input.addEventListener('change', function () { add(input.files); });
    ['dragenter', 'dragover'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add('is-over'); }); });
    ['dragleave', 'drop'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove('is-over'); }); });
    drop.addEventListener('drop', function (e) { if (e.dataTransfer && e.dataTransfer.files) add(e.dataTransfer.files); });
  }

  // jump to the first step that has a server-side error
  var bad = form.querySelector('.has-error'); if (bad) { var pi = panes.indexOf(bad.closest('[data-pane]')); go(Math.max(0, pi), 1); } else go(0, 1);
  window.scrollTo(0, window.scrollY > 200 && bad ? window.scrollY : 0);

  form.addEventListener('submit', function (e) {
    for (var i = 0; i < panes.length - 1; i++) { if (!validate(i)) { e.preventDefault(); go(i, -1); validate(i); return; } }
    if (!validate(panes.length - 1)) { e.preventDefault(); }
  });
})();
