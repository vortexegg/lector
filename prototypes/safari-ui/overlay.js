// PROTOTYPE — injected into the front Safari tab by proto.py via AppleScript `do JavaScript`.
// Finds the article text in the live DOM, splits it into sentences, and renders
// switchable control/highlight variants. proto.py polls __listen.tick(state) to
// push playback state in and drain UI commands out.
(() => {
  if (window.__listen) window.__listen.destroy();

  const PREF_KEY = "__listen_proto_prefs";
  const DEFAULT_PREFS = {
    controls: "popover",    // bar | pill | popover
    highlight: "both",      // both | sentence | word | none
    follow: true,           // auto-scroll to keep the spoken sentence visible
    jump: "alt-click",      // alt-click | click | off — click a sentence to read from there
    panelOpen: true,        // prototype panel (variant switcher + event log)
  };
  let prefs = { ...DEFAULT_PREFS };
  try { Object.assign(prefs, JSON.parse(localStorage.getItem(PREF_KEY) || "{}")); } catch (_) {}
  const savePrefs = () => { try { localStorage.setItem(PREF_KEY, JSON.stringify(prefs)); } catch (_) {} };

  const cmds = [];
  const logLines = [];
  let voices = [];
  let state = null;

  // ---------- article extraction (live DOM) ----------
  const BLOCK_SEL = "h1,h2,h3,h4,h5,h6,p,li,blockquote,dd";
  const SKIP_ANCESTOR = "nav,aside,footer,form,button,figure,script,style,noscript,[aria-hidden=true],[hidden]";
  const SKIP_CLASS = /(comment|related|share|social|newsletter|promo|subscribe|cookie|consent|banner|advert|sidebar|byline-share|paywall)/i;

  const pText = (el) => [...el.querySelectorAll("p")].reduce((n, p) => n + (p.textContent || "").trim().length, 0);

  function findRoot() {
    let best = null, bestScore = 0;
    for (const c of document.querySelectorAll("article, [role=main], main")) {
      const s = pText(c);
      if (s > bestScore) { best = c; bestScore = s; }
    }
    // Also consider the element that directly parents the most paragraph text.
    const byParent = new Map();
    for (const p of document.querySelectorAll("p")) {
      const par = p.parentElement;
      if (par) byParent.set(par, (byParent.get(par) || 0) + (p.textContent || "").trim().length);
    }
    let dense = null, denseScore = 0;
    for (const [el, s] of byParent) if (s > denseScore) { dense = el; denseScore = s; }
    if (!best || bestScore < 500) return dense || document.body;
    return best;
  }

  function visible(el) {
    if (!el.getClientRects().length) return false;
    const cs = getComputedStyle(el);
    return cs.visibility !== "hidden" && cs.display !== "none";
  }

  function skipped(el, root) {
    for (let a = el; a && a !== root.parentElement; a = a.parentElement) {
      if (a.matches && a.matches(SKIP_ANCESTOR)) return true;
      const cls = (a.className && typeof a.className === "string" ? a.className : "") + " " + (a.id || "");
      if (a !== root && SKIP_CLASS.test(cls)) return true;
    }
    return false;
  }

  function textOf(el) {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, {
      acceptNode(n) {
        const p = n.parentElement;
        if (!p || p.closest("script,style,noscript,sup,button")) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    const nodes = [];
    let text = "", n;
    while ((n = walker.nextNode())) { nodes.push({ node: n, start: text.length }); text += n.data; }
    return { text, nodes };
  }

  function extract() {
    const root = findRoot();
    let blocks = [...root.querySelectorAll(BLOCK_SEL)].filter(
      (el) => !el.querySelector(BLOCK_SEL) && visible(el) && !skipped(el, root) && (el.textContent || "").trim().length > 1
    );
    if (!blocks.some((b) => b.tagName === "H1")) {
      const h1 = [...document.querySelectorAll("h1")].find(visible);
      if (h1 && !root.contains(h1)) blocks.unshift(h1);
    }
    const seg = new Intl.Segmenter("en", { granularity: "sentence" });
    const sentences = [];
    const blockData = blocks.map((el) => ({ el, ...textOf(el) }));
    blockData.forEach((b, bi) => {
      for (const { segment, index } of seg.segment(b.text)) {
        const lead = segment.length - segment.trimStart().length;
        const t = segment.trim();
        if (!/[\p{L}\p{N}]/u.test(t)) continue;
        sentences.push({ b: bi, s: index + lead, e: index + lead + t.length, t });
      }
    });
    const desc = root.tagName.toLowerCase() + (root.id ? "#" + root.id : "") +
      (typeof root.className === "string" && root.className ? "." + root.className.trim().split(/\s+/)[0] : "");
    return { root, rootDesc: desc, blocks: blockData, sentences };
  }

  function rangeFor(b, s, e) {
    const locate = (off, isEnd) => {
      for (let i = b.nodes.length - 1; i >= 0; i--) {
        const nd = b.nodes[i];
        if (isEnd ? nd.start < off : nd.start <= off) return [nd.node, Math.min(off - nd.start, nd.node.data.length)];
      }
      return [b.nodes[0].node, 0];
    };
    const r = document.createRange();
    const [sn, so] = locate(s, false);
    const [en, eo] = locate(e, true);
    r.setStart(sn, so);
    r.setEnd(en, eo);
    return r;
  }

  const doc = extract();

  // ---------- highlight ----------
  const styleEl = document.createElement("style");
  styleEl.id = "__listen-style";
  styleEl.textContent = `
    ::highlight(listen-sent) { background-color: rgba(255, 214, 10, 0.30); }
    ::highlight(listen-word) { background-color: rgba(255, 159, 10, 0.75); }
  `;
  document.head.appendChild(styleEl);

  let curSent = -1, words = [], wordIdx = -1;
  let posBase = 0, tBase = performance.now(), paused = false;
  let lastUserScroll = -Infinity;
  const onUserScroll = () => { lastUserScroll = performance.now(); };
  window.addEventListener("wheel", onUserScroll, { passive: true });
  window.addEventListener("touchmove", onUserScroll, { passive: true });

  function setSentence(i) {
    curSent = i;
    wordIdx = -1;
    CSS.highlights.delete("listen-word");
    const s = doc.sentences[i];
    if (!s) { CSS.highlights.delete("listen-sent"); return; }
    const r = rangeFor(doc.blocks[s.b], s.s, s.e);
    if (prefs.highlight === "both" || prefs.highlight === "sentence") CSS.highlights.set("listen-sent", new Highlight(r));
    else CSS.highlights.delete("listen-sent");
    if (prefs.follow && performance.now() - lastUserScroll > 4000) {
      const rect = r.getBoundingClientRect();
      if (rect.top < innerHeight * 0.15 || rect.bottom > innerHeight * 0.7) {
        window.scrollBy({ top: rect.top - innerHeight * 0.3, behavior: "smooth" });
      }
    }
  }

  function frame() {
    if (!alive) return;
    if (curSent >= 0 && words.length && (prefs.highlight === "both" || prefs.highlight === "word")) {
      const t = paused ? posBase : posBase + (performance.now() - tBase) / 1000;
      let wi = -1;
      for (let k = 0; k < words.length; k++) if (words[k][0] <= t && t < words[k][1]) { wi = k; break; }
      if (wi !== wordIdx && wi >= 0) {
        wordIdx = wi;
        const s = doc.sentences[curSent];
        const [, , a, b] = words[wi];
        CSS.highlights.set("listen-word", new Highlight(rangeFor(doc.blocks[s.b], s.s + a, s.s + b)));
      }
    } else if (wordIdx !== -1) {
      CSS.highlights.delete("listen-word");
      wordIdx = -1;
    }
    requestAnimationFrame(frame);
  }

  // ---------- click to jump ----------
  function sentenceAtPoint(x, y) {
    const r = document.caretRangeFromPoint && document.caretRangeFromPoint(x, y);
    if (!r) return -1;
    const node = r.startContainer;
    for (let i = 0; i < doc.sentences.length; i++) {
      const s = doc.sentences[i];
      const b = doc.blocks[s.b];
      if (!b.el.contains(node)) continue;
      const nd = b.nodes.find((n) => n.node === node);
      if (!nd) continue;
      const off = nd.start + r.startOffset;
      if (off >= s.s && off <= s.e) return i;
    }
    return -1;
  }
  const onClick = (e) => {
    if (prefs.jump === "off" || (prefs.jump === "alt-click" && !e.altKey)) return;
    if (e.composedPath().includes(host)) return;
    if (prefs.jump === "click" && (getSelection() + "").length) return; // user is selecting text
    const i = sentenceAtPoint(e.clientX, e.clientY);
    if (i >= 0) { e.preventDefault(); e.stopPropagation(); send({ cmd: "jump", i }); }
  };
  document.addEventListener("click", onClick, true);

  // ---------- keyboard ----------
  const onKey = (e) => {
    if (!e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.target.closest && e.target.closest("input,textarea,[contenteditable]")) return;
    const map = { Space: "toggle", ArrowRight: "next", ArrowLeft: "prev", ArrowDown: "nextPara", ArrowUp: "prevPara" };
    if (map[e.code]) { e.preventDefault(); send({ cmd: map[e.code] }); }
    else if (e.code === "Equal") { e.preventDefault(); send({ cmd: "speed", delta: 0.05 }); }
    else if (e.code === "Minus") { e.preventDefault(); send({ cmd: "speed", delta: -0.05 }); }
  };
  document.addEventListener("keydown", onKey, true);

  // ---------- UI (shadow DOM so page CSS can't touch it) ----------
  const host = document.createElement("div");
  host.id = "__listen-host";
  host.style.cssText = "all: initial; position: fixed; z-index: 2147483647; inset: 0; pointer-events: none;";
  document.documentElement.appendChild(host);
  const shadow = host.attachShadow({ mode: "open" });

  const CSS_TEXT = `
    :host { --bg: rgba(250,250,250,.94); --fg: #1d1d1f; --mut: #6e6e73; --line: rgba(0,0,0,.12);
            --acc: #0a84ff; --btn: rgba(0,0,0,.06); }
    @media (prefers-color-scheme: dark) {
      :host { --bg: rgba(40,40,42,.94); --fg: #f5f5f7; --mut: #a1a1a6; --line: rgba(255,255,255,.14); --btn: rgba(255,255,255,.10); }
    }
    * { box-sizing: border-box; font: 13px/1.3 -apple-system, BlinkMacSystemFont, sans-serif; color: var(--fg); }
    .card { pointer-events: auto; position: fixed; background: var(--bg); border: 1px solid var(--line);
            border-radius: 14px; box-shadow: 0 8px 30px rgba(0,0,0,.18); -webkit-backdrop-filter: blur(20px); backdrop-filter: blur(20px); }
    button { border: 0; background: var(--btn); border-radius: 8px; min-width: 30px; height: 30px; padding: 0 8px; cursor: pointer; font-size: 14px; }
    button:hover { filter: brightness(.93); }
    button.play { background: var(--acc); color: white; min-width: 40px; }
    select.pending { color: var(--acc); border-color: var(--acc); }
    select { font-size: 12px; border-radius: 6px; border: 1px solid var(--line); background: transparent; height: 26px; }
    .mut { color: var(--mut); font-size: 11px; }
    .row { display: flex; align-items: center; gap: 6px; }
    .speed { font-variant-numeric: tabular-nums; min-width: 48px; text-align: center; font-weight: 600; }
    .pending { color: var(--acc); }

    /* A: bottom bar */
    .bar { left: 50%; bottom: 18px; transform: translateX(-50%); padding: 8px 10px; }
    .bar .status { margin-left: 6px; max-width: 220px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

    /* B: corner pill, expands on hover */
    .pill { right: 18px; bottom: 18px; padding: 6px; border-radius: 22px; }
    .pill .more { display: none; }
    .pill:hover .more { display: flex; }

    /* C: toolbar popover imitation */
    .popover { right: 14px; top: 10px; width: 280px; padding: 14px; }
    .popover::before { content: ""; position: absolute; top: -7px; right: 26px; width: 12px; height: 12px;
                       background: var(--bg); border-left: 1px solid var(--line); border-top: 1px solid var(--line); transform: rotate(45deg); }
    .popover .big { display: flex; justify-content: center; gap: 8px; margin: 10px 0; }
    .popover .big button { height: 38px; min-width: 42px; font-size: 16px; }
    .popover input[type=range] { width: 100%; }
    .popover .progress { height: 4px; background: var(--btn); border-radius: 2px; overflow: hidden; margin: 6px 0 2px; }
    .popover .progress > div { height: 100%; background: var(--acc); }

    /* prototype panel */
    .proto { left: 14px; top: 10px; width: 300px; padding: 10px; font-size: 12px; }
    .proto h4 { margin: 0 0 6px; font-size: 12px; font-weight: 700; display: flex; justify-content: space-between; align-items: center; }
    .proto label { display: flex; justify-content: space-between; align-items: center; margin: 4px 0; }
    .proto .log { margin-top: 8px; max-height: 180px; overflow: auto; font: 10.5px/1.35 ui-monospace, Menlo, monospace;
                  color: var(--mut); border-top: 1px solid var(--line); padding-top: 6px; white-space: pre-wrap; }
    .proto.closed { width: auto; }
    .proto.closed .body { display: none; }
  `;

  function send(c) {
    cmds.push(c);
    log("ui → " + JSON.stringify(c));
  }
  function log(line) {
    const t = new Date().toTimeString().slice(0, 8);
    logLines.push(t + "  " + line);
    if (logLines.length > 200) logLines.shift();
    const el = shadow.querySelector(".log");
    if (el) { el.textContent = logLines.slice(-60).join("\n"); el.scrollTop = el.scrollHeight; }
  }

  const voicePending = () => state && state.playingVoice && state.playingVoice !== state.voice;
  const voiceSelect = () =>
    `<select data-voice ${voicePending() ? 'class="pending" title="applies at next sentence"' : ""}>${voices.map((v) => `<option ${state && state.voice === v ? "selected" : ""}>${v}</option>`).join("")}</select>`;

  function speedLabel() {
    if (!state) return "1.00×";
    const pend = state.playingSpeed !== state.speed;
    return pend ? `<span class="pending" title="applies at next sentence">${state.speed.toFixed(2)}×</span>` : `${state.speed.toFixed(2)}×`;
  }
  const playIcon = () => (state && !state.paused && !state.done ? "❚❚" : "▶");
  const statusText = () => {
    if (!state) return "connecting…";
    if (state.done) return "Finished";
    return (state.status ? state.status + " · " : "") + `sentence ${state.cur + 1}/${state.n}`;
  };

  function controlsHTML() {
    if (prefs.controls === "bar") return `
      <div class="card bar row">
        <button data-cmd="prevPara" title="Previous paragraph (⌥↑)">⏮</button>
        <button data-cmd="prev" title="Previous sentence (⌥←)">◀︎</button>
        <button class="play" data-cmd="toggle" title="Play/pause (⌥Space)">${playIcon()}</button>
        <button data-cmd="next" title="Next sentence (⌥→)">▶︎</button>
        <button data-cmd="nextPara" title="Next paragraph (⌥↓)">⏭</button>
        <span style="width:8px"></span>
        <button data-speed="-0.05" title="Slower (⌥−)">−</button>
        <span class="speed">${speedLabel()}</span>
        <button data-speed="0.05" title="Faster (⌥=)">+</button>
        ${voiceSelect()}
        <span class="mut status">${statusText()}</span>
        <button data-cmd="close" title="Stop and close">✕</button>
      </div>`;
    if (prefs.controls === "pill") return `
      <div class="card pill row">
        <button class="play" data-cmd="toggle">${playIcon()}</button>
        <span class="speed">${speedLabel()}</span>
        <span class="more row">
          <button data-cmd="prev">◀︎</button><button data-cmd="next">▶︎</button>
          <button data-speed="-0.05">−</button><button data-speed="0.05">+</button>
          ${voiceSelect()}
          <button data-cmd="close">✕</button>
        </span>
      </div>`;
    const pct = state ? ((state.cur + 1) / state.n) * 100 : 0;
    return `
      <div class="card popover">
        <div class="row" style="justify-content:space-between"><b>Listen</b><button data-cmd="close">✕</button></div>
        <div class="progress"><div style="width:${pct}%"></div></div>
        <div class="mut">${statusText()}</div>
        <div class="big">
          <button data-cmd="prevPara">⏮</button><button data-cmd="prev">◀︎</button>
          <button class="play" data-cmd="toggle">${playIcon()}</button>
          <button data-cmd="next">▶︎</button><button data-cmd="nextPara">⏭</button>
        </div>
        <div class="row" style="justify-content:space-between"><span>Speed</span>
          <span class="row"><button data-speed="-0.05">−</button><span class="speed">${speedLabel()}</span><button data-speed="0.05">+</button></span></div>
        <input type="range" min="0.5" max="2" step="0.05" value="${state ? state.speed : 1}" data-slider>
        <div class="row" style="justify-content:space-between;margin-top:6px"><span>Voice</span>${voiceSelect()}</div>
        <label class="row" style="justify-content:space-between;margin-top:8px" title="Keep the spoken sentence in view">
          <span>Follow along on page</span><input type="checkbox" data-follow ${prefs.follow ? "checked" : ""}></label>
      </div>`;
  }

  const opt = (name, values, cur) =>
    `<select data-pref="${name}">${values.map((v) => `<option ${String(cur) === String(v) ? "selected" : ""}>${v}</option>`).join("")}</select>`;

  function protoHTML() {
    return `
      <div class="card proto ${prefs.panelOpen ? "" : "closed"}">
        <h4><span>Prototype panel</span><button data-toggle-panel style="height:22px;min-width:22px">${prefs.panelOpen ? "–" : "+"}</button></h4>
        <div class="body">
          <label>Controls ${opt("controls", ["bar", "pill", "popover"], prefs.controls)}</label>
          <label>Highlight ${opt("highlight", ["both", "sentence", "word", "none"], prefs.highlight)}</label>
          <label>Follow scroll ${opt("follow", ["true", "false"], prefs.follow)}</label>
          <label>Click to jump ${opt("jump", ["alt-click", "click", "off"], prefs.jump)}</label>
          <label>Changes apply ${opt("mode", ["next", "now"], state ? state.mode : "next")}</label>
          <div class="mut">Keys (page focused): ⌥Space play/pause · ⌥←/→ sentence · ⌥↑/↓ paragraph · ⌥−/= speed</div>
          <div class="log"></div>
        </div>
      </div>`;
  }

  let lastControls = "";
  function render(force) {
    const html = controlsHTML();
    if (!force && html === lastControls) return;
    // Don't rebuild while the user is using a dropdown or slider; it would close/drop it.
    const active = shadow.activeElement;
    if (!force && active && (active.tagName === "SELECT" || active.tagName === "INPUT")) return;
    lastControls = html;
    let c = shadow.querySelector(".controls");
    c.innerHTML = html;
  }

  shadow.innerHTML = `<style>${CSS_TEXT}</style><div class="controls"></div><div class="protoWrap">${protoHTML()}</div>`;
  const renderProto = () => {
    shadow.querySelector(".protoWrap").innerHTML = protoHTML();
    log("prefs " + JSON.stringify({ ...prefs, panelOpen: undefined }));
  };

  shadow.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.cmd) send({ cmd: b.dataset.cmd });
    else if (b.dataset.speed) send({ cmd: "speed", delta: parseFloat(b.dataset.speed) });
    else if ("togglePanel" in b.dataset) { prefs.panelOpen = !prefs.panelOpen; savePrefs(); renderProto(); }
  });
  shadow.addEventListener("change", (e) => {
    const t = e.target;
    if ("follow" in t.dataset) {
      prefs.follow = t.checked;
      savePrefs();
      t.blur();
      renderProto();
      if (prefs.follow && curSent >= 0) { lastUserScroll = -Infinity; setSentence(curSent); } // snap back
      return;
    }
    if (t.tagName === "INPUT" || t.tagName === "SELECT") setTimeout(() => t.blur(), 0);
    if ("voice" in t.dataset) send({ cmd: "voice", voice: t.value });
    else if ("slider" in t.dataset) send({ cmd: "setSpeed", value: parseFloat(t.value) });
    else if (t.dataset.pref === "mode") send({ cmd: "mode", mode: t.value });
    else if (t.dataset.pref) {
      prefs[t.dataset.pref] = t.value === "true" ? true : t.value === "false" ? false : t.value;
      savePrefs();
      render(true);
      if (t.dataset.pref === "follow" && prefs.follow) lastUserScroll = -Infinity;
      if (curSent >= 0) setSentence(curSent);
      log("pref " + t.dataset.pref + " = " + t.value);
    }
  });

  // ---------- bridge API ----------
  let alive = true;
  let rttSamples = [];
  let lastTick = performance.now();

  window.__listen = {
    init(cfg) {
      voices = cfg.voices;
      log(`extracted: root <${doc.rootDesc}>, ${doc.blocks.length} blocks, ${doc.sentences.length} sentences`);
      render(true);
      requestAnimationFrame(frame);
      return { sentences: doc.sentences.map((s) => ({ t: s.t, p: s.b, tag: doc.blocks[s.b].el.tagName })) };
    },
    tick(s) {
      const now = performance.now();
      rttSamples.push(now - lastTick);
      lastTick = now;
      if (rttSamples.length >= 50) {
        const avg = rttSamples.reduce((a, b) => a + b, 0) / rttSamples.length;
        log(`tick interval avg ${avg.toFixed(0)}ms`);
        rttSamples = [];
      }
      state = s;
      (s.log || []).forEach(log);
      if (s.words) words = s.words;
      if (s.seq !== this._seq) { this._seq = s.seq; setSentence(s.cur); }
      posBase = s.pos;
      tBase = now;
      paused = s.paused || s.done;
      render(false);
      const out = cmds.splice(0);
      return out;
    },
    destroy() {
      alive = false;
      CSS.highlights.delete("listen-sent");
      CSS.highlights.delete("listen-word");
      document.removeEventListener("click", onClick, true);
      document.removeEventListener("keydown", onKey, true);
      window.removeEventListener("wheel", onUserScroll);
      window.removeEventListener("touchmove", onUserScroll);
      host.remove();
      styleEl.remove();
      delete window.__listen;
    },
  };
  return "ok";
})();
