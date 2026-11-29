/* Streaming chat with the Groq-backed assistant. */
(function () {
  'use strict';
  var root = document.querySelector('[data-assistant]'); if (!root) return;
  var log = document.getElementById('chat-log'), form = document.getElementById('chat-form'), q = document.getElementById('chat-q'),
      send = document.getElementById('chat-send'), sug = document.getElementById('suggest'), url = root.dataset.url;
  if (!form) return;
  var history = [], busy = false, ctrl = null;
  var csrf = document.body.dataset.csrf;

  function esc(s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  // tiny safe markdown: bold, same-site links, bullets, paragraphs
  function md(t) {
    var h = esc(t);
    h = h.replace(/\[([^\]]+)\]\((\/[^)\s]*)\)/g, '<a href="$2">$1</a>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    var out = [], list = false;
    h.split('\n').forEach(function (line) {
      var m = line.match(/^\s*[-*•]\s+(.*)/) || line.match(/^\s*\d+[.)]\s+(.*)/);
      if (m) { if (!list) { out.push('<ul>'); list = true; } out.push('<li>' + m[1] + '</li>'); }
      else { if (list) { out.push('</ul>'); list = false; } if (line.trim()) out.push('<p>' + line + '</p>'); }
    });
    if (list) out.push('</ul>');
    return out.join('');
  }
  function add(role, html) { var d = document.createElement('div'); d.className = 'msg ' + role; d.innerHTML = html; log.appendChild(d); log.scrollTop = log.scrollHeight; return d; }
  function setBusy(b) { busy = b; send.disabled = false; send.setAttribute('aria-label', b ? 'Stop' : 'Send question'); send.innerHTML = '<svg class="i" aria-hidden="true"><use href="#i-' + (b ? 'stop' : 'send') + '"/></svg>'; }

  async function ask(text) {
    if (busy || !text.trim()) return;
    if (sug) sug.remove(), sug = null;
    add('user', '<p>' + esc(text) + '</p>'); history.push({ role: 'user', content: text });
    var bot = add('bot', '<span class="typing" aria-label="Assistant is typing"><i></i><i></i><i></i></span>');
    setBusy(true); ctrl = new AbortController(); var acc = '';
    try {
      var r = await fetch(url, { method: 'POST', signal: ctrl.signal, headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf }, body: JSON.stringify({ messages: history }) });
      if (!r.ok) { var j = {}; try { j = await r.json(); } catch (e) {} throw new Error(j.error || 'Something went wrong. Please try again.'); }
      var reader = r.body.getReader(), dec = new TextDecoder();
      for (;;) { var s = await reader.read(); if (s.done) break; acc += dec.decode(s.value, { stream: true }); bot.innerHTML = md(acc); log.scrollTop = log.scrollHeight; }
      if (!acc.trim()) bot.innerHTML = '<p>I didn’t get an answer back. Please try again.</p>'; else history.push({ role: 'assistant', content: acc });
    } catch (err) {
      if (err.name === 'AbortError') { if (acc) { history.push({ role: 'assistant', content: acc }); } else bot.innerHTML = '<p class="muted">Stopped.</p>'; }
      else bot.innerHTML = '<p>' + esc(err.message) + '</p>';
    } finally { setBusy(false); ctrl = null; q.focus({ preventScroll: true }); }
  }
  form.addEventListener('submit', function (e) { e.preventDefault(); if (busy) { ctrl && ctrl.abort(); return; } var t = q.value; q.value = ''; q.style.height = 'auto'; ask(t); });
  q.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });
  if (sug) sug.addEventListener('click', function (e) { var b = e.target.closest('button'); if (b) ask(b.textContent); });
})();
