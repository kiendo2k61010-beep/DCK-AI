/*
 * Embeddable chat widget (vanilla JS, no dependencies, ~6 KB).
 *
 * <script src="https://your-cdn.example.com/widget.js"
 *         data-endpoint="https://api.example.com/api/chat"
 *         data-title="AI assistant"
 *         data-greeting="Hi! Ask me about our services."
 *         data-accent="#ff8a3d" defer></script>
 *
 * Talks to the chat-backend template: POST {messages:[{role,content}]} -> text/event-stream.
 * All model output is inserted with textContent (never innerHTML) to avoid XSS.
 */
(function () {
  "use strict";
  if (window.__aiChatWidgetLoaded) return;
  window.__aiChatWidgetLoaded = true;

  var script = document.currentScript || {};
  var ds = script.dataset || {};
  var ENDPOINT = ds.endpoint || "/api/chat";
  var TITLE = ds.title || "AI assistant";
  var GREETING = ds.greeting || "Hi! How can I help you?";
  var ACCENT = ds.accent || "#ff8a3d";
  var STORE_KEY = "ai-chat-history:" + ENDPOINT;
  var MAX_LEN = 2000;

  var history = [];
  try { history = JSON.parse(sessionStorage.getItem(STORE_KEY) || "[]"); } catch (e) { history = []; }
  function save() { try { sessionStorage.setItem(STORE_KEY, JSON.stringify(history.slice(-30))); } catch (e) { /* private mode */ } }

  var css = "" +
    ".aicw{--aicw-accent:" + ACCENT + ";--aicw-bg:#fff;--aicw-fg:#1a1a1a;--aicw-muted:#6b6b6b;--aicw-bubble:#f1f1f1;--aicw-border:#e2e2e2;" +
    "position:fixed;right:16px;bottom:16px;z-index:2147483000;font:14px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}" +
    "@media (prefers-color-scheme:dark){.aicw{--aicw-bg:#16120d;--aicw-fg:#e8e3dc;--aicw-muted:#8c857b;--aicw-bubble:#221b14;--aicw-border:#2a241c}}" +
    ".aicw-launch{width:56px;height:56px;border-radius:50%;border:0;background:var(--aicw-accent);color:#111;font-size:24px;cursor:pointer;box-shadow:0 6px 24px rgba(0,0,0,.25)}" +
    ".aicw-panel{position:absolute;right:0;bottom:68px;width:min(380px,calc(100vw - 32px));height:min(560px,calc(100vh - 110px));display:none;flex-direction:column;" +
    "background:var(--aicw-bg);color:var(--aicw-fg);border:1px solid var(--aicw-border);border-radius:12px;overflow:hidden;box-shadow:0 12px 40px rgba(0,0,0,.3)}" +
    ".aicw.open .aicw-panel{display:flex}" +
    ".aicw-head{display:flex;align-items:center;justify-content:space-between;padding:10px 14px;border-bottom:1px solid var(--aicw-border);font-weight:600}" +
    ".aicw-x{background:none;border:0;color:var(--aicw-muted);font-size:20px;cursor:pointer}" +
    ".aicw-log{flex:1;overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:8px}" +
    ".aicw-msg{max-width:85%;padding:8px 11px;border-radius:10px;white-space:pre-wrap;word-wrap:break-word}" +
    ".aicw-user{align-self:flex-end;background:var(--aicw-accent);color:#111}" +
    ".aicw-bot{align-self:flex-start;background:var(--aicw-bubble)}" +
    ".aicw-err{align-self:flex-start;color:#c0392b;font-size:13px}" +
    ".aicw-src{font-size:12px;color:var(--aicw-muted);margin-top:4px}" +
    ".aicw-form{display:flex;gap:8px;padding:10px;border-top:1px solid var(--aicw-border)}" +
    ".aicw-in{flex:1;resize:none;border:1px solid var(--aicw-border);border-radius:8px;padding:8px;font:inherit;background:transparent;color:inherit;max-height:120px}" +
    ".aicw-send{border:0;border-radius:8px;padding:0 14px;background:var(--aicw-accent);color:#111;font-weight:600;cursor:pointer}" +
    ".aicw-send:disabled{opacity:.5;cursor:default}";

  var style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);

  var root = el("div", "aicw");
  var launch = el("button", "aicw-launch", "✉");
  launch.setAttribute("aria-label", "Open chat: " + TITLE);
  var panel = el("div", "aicw-panel");
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", TITLE);
  var head = el("div", "aicw-head", TITLE);
  var close = el("button", "aicw-x", "×");
  close.setAttribute("aria-label", "Close chat");
  head.appendChild(close);
  var log = el("div", "aicw-log");
  log.setAttribute("aria-live", "polite");
  var form = el("form", "aicw-form");
  var input = el("textarea", "aicw-in");
  input.rows = 1;
  input.maxLength = MAX_LEN;
  input.placeholder = "Type a message…";
  input.setAttribute("aria-label", "Message");
  var send = el("button", "aicw-send", "Send");
  send.type = "submit";
  form.appendChild(input);
  form.appendChild(send);
  panel.appendChild(head);
  panel.appendChild(log);
  panel.appendChild(form);
  root.appendChild(panel);
  root.appendChild(launch);
  document.body.appendChild(root);

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  }
  function bubble(cls, text) {
    var n = el("div", "aicw-msg " + cls, text || "");
    log.appendChild(n);
    log.scrollTop = log.scrollHeight;
    return n;
  }

  bubble("aicw-bot", GREETING);
  history.forEach(function (m) { bubble(m.role === "user" ? "aicw-user" : "aicw-bot", m.content); });

  function toggle(open) {
    root.classList.toggle("open", open);
    if (open) input.focus(); else launch.focus();
  }
  launch.addEventListener("click", function () { toggle(!root.classList.contains("open")); });
  close.addEventListener("click", function () { toggle(false); });
  root.addEventListener("keydown", function (e) { if (e.key === "Escape") toggle(false); });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit ? form.requestSubmit() : submit(e); }
  });
  form.addEventListener("submit", submit);

  var busy = false;
  function submit(e) {
    e.preventDefault();
    var text = input.value.trim();
    if (!text || busy) return;
    input.value = "";
    history.push({ role: "user", content: text });
    bubble("aicw-user", text);
    ask();
  }

  function ask() {
    busy = true;
    send.disabled = true;
    var out = bubble("aicw-bot", "…");
    var answer = "";
    var failed = false;

    function fail(msg) {
      failed = true;
      out.remove();
      bubble("aicw-err", msg);
      history.pop(); // drop the unanswered user turn so the next request stays well-formed
    }
    function handle(ev) {
      if (ev.type === "text") { answer += ev.text; out.textContent = answer; log.scrollTop = log.scrollHeight; }
      else if (ev.type === "error") { fail(ev.message || "Something went wrong."); }
      else if (ev.type === "done" && ev.sources && ev.sources.length) {
        var titles = ev.sources.map(function (s) { return s.title; })
          .filter(function (t, i, a) { return a.indexOf(t) === i; });
        out.appendChild(el("div", "aicw-src", "Sources: " + titles.join(", ")));
      }
    }

    fetch(ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history })
    }).then(function (res) {
      if (!res.ok) {
        return res.json().catch(function () { return {}; }).then(function (b) {
          fail(typeof b.detail === "string" ? b.detail : "Request failed (" + res.status + ").");
        });
      }
      var reader = res.body.getReader();
      var decoder = new TextDecoder();
      var buf = "";
      function pump() {
        return reader.read().then(function (r) {
          if (r.done) return;
          buf += decoder.decode(r.value, { stream: true });
          var parts = buf.split("\n\n");
          buf = parts.pop();
          parts.forEach(function (p) {
            p.split("\n").forEach(function (line) {
              if (line.indexOf("data: ") === 0) {
                try { handle(JSON.parse(line.slice(6))); } catch (err) { /* ignore malformed line */ }
              }
            });
          });
          return failed ? reader.cancel() : pump();
        });
      }
      return pump();
    }).catch(function () {
      if (!failed) fail("Network error, please try again.");
    }).then(function () {
      if (!failed) {
        if (answer) history.push({ role: "assistant", content: answer });
        else fail("No answer received, please try again.");
      }
      save();
      busy = false;
      send.disabled = false;
      input.focus();
    });
  }
})();
