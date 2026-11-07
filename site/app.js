// stoatspace: the bits of 2007 that need JavaScript. Nothing here leaves the
// browser: no requests, no cookies. localStorage only holds this visitor's own
// calm-mode choice, view count and comments, and every read and write is
// guarded so a private window or blocked storage just means none of that sticks.
(() => {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  const store = {
    get(key, fallback) {
      try {
        const raw = localStorage.getItem('stoatspace.' + key);
        return raw === null ? fallback : JSON.parse(raw);
      } catch { return fallback; }
    },
    set(key, value) {
      try { localStorage.setItem('stoatspace.' + key, JSON.stringify(value)); } catch { /* fine */ }
    },
  };

  /* ───────── toast ───────── */
  const toastBox = $('[data-toastbox]');
  let toastTimer = 0;
  function toast(msg) {
    toastBox.textContent = msg;
    toastBox.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastBox.classList.remove('is-on'), 2600);
  }
  $$('[data-toast]').forEach(b => b.addEventListener('click', () => toast(b.dataset.toast)));

  /* ───────── last login is always today, obviously ───────── */
  const d = new Date();
  const pad = n => String(n).padStart(2, '0');
  $$('[data-today]').forEach(el => { el.textContent = `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`; });

  /* ───────── hit counter ───────── */
  const visits = (store.get('views', 0) | 0) + 1;
  store.set('views', visits);
  $$('[data-views]').forEach(el => { el.textContent = String(13370 + visits).padStart(6, '0'); });

  /* ───────── forward to friend ───────── */
  $$('[data-share]').forEach(b => b.addEventListener('click', async () => {
    const url = 'https://myspace.stoatworks-labs.com/';
    try {
      if (navigator.share) { await navigator.share({ title: 'xX StOaTwOrKs LaBs Xx', url }); return; }
      await navigator.clipboard.writeText(url);
      toast('link copied!!! send it 2 ur bff ♥');
    } catch (e) {
      if (e && e.name === 'AbortError') return;
      toast(url);
    }
  }));

  /* ───────── calm mode ───────── */
  const calmBtn = $('[data-calm]');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  function setCalm(on) {
    document.body.classList.toggle('calm', on);
    calmBtn.setAttribute('aria-pressed', String(on));
    calmBtn.innerHTML = on ? 'bring back the <b>sparkles</b>' : 'too much? <b>calm mode</b>';
  }
  setCalm(Boolean(store.get('calm', false)));
  calmBtn.addEventListener('click', () => {
    const on = !document.body.classList.contains('calm');
    setCalm(on);
    store.set('calm', on);
    toast(on ? 'ok ok, calming down :(' : 'RAWR!!! xD');
  });

  /* ───────── sparkle cursor trail ───────── */
  const SPARKS = ['✦', '✧', '★', '♥', '✶', '✩'];
  const COLOURS = ['#ff2fa8', '#00e5ff', '#b6ff00', '#b14cff', '#ffe600', '#ffffff'];
  const finePointer = window.matchMedia('(pointer: fine)');
  let lastSpark = 0, live = 0;
  window.addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse' || !finePointer.matches || reduced.matches) return;
    if (document.body.classList.contains('calm')) return;
    const now = performance.now();
    if (now - lastSpark < 32 || live > 40) return;
    lastSpark = now;
    const s = document.createElement('span');
    s.className = 'spark';
    s.setAttribute('aria-hidden', 'true');
    s.textContent = SPARKS[(Math.random() * SPARKS.length) | 0];
    s.style.left = (e.clientX - 6) + 'px';
    s.style.top = (e.clientY - 6) + 'px';
    s.style.color = COLOURS[(Math.random() * COLOURS.length) | 0];
    s.style.fontSize = (9 + Math.random() * 10) + 'px';
    s.style.setProperty('--dx', ((Math.random() - 0.5) * 40).toFixed(1) + 'px');
    live++;
    s.addEventListener('animationend', () => { s.remove(); live--; }, { once: true });
    document.body.appendChild(s);
  }, { passive: true });

  /* ───────── the profile song(s) ───────── */
  const player = $('.player');
  const nowEl = $('[data-now]');
  const volEl = $('[data-vol]');
  const TRACKS = [
    'Line-Up Tone (1kHz, -18dBFS) [Radio Edit]',
    'Pink Noise (Live at FOH)',
    '2am Changeover (Emo Chiptune Mix)',
    'Dante Clock Drift (feat. PTP)',
    'Mic Check (Sibilance Sessions)',
  ];
  let ctx = null, master = null, current = 2, playing = false;
  let nodes = [], timer = 0;

  const vol = () => (Number(volEl.value) || 0) / 100;

  function ensureCtx() {
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
      master = ctx.createGain();
      master.gain.value = vol();
      master.connect(ctx.destination);
    }
    if (ctx.state === 'suspended') ctx.resume();
    return ctx;
  }

  volEl.addEventListener('input', () => {
    if (master) master.gain.setTargetAtTime(vol(), ctx.currentTime, 0.02);
  });

  function keep(...n) { nodes.push(...n); return n[0]; }

  function stop() {
    clearInterval(timer); timer = 0;
    for (const n of nodes) {
      try { if (n.stop) n.stop(); } catch { /* already stopped */ }
      try { n.disconnect(); } catch { /* fine */ }
    }
    nodes = [];
    if ('speechSynthesis' in window) speechSynthesis.cancel();
    playing = false;
    player.classList.remove('is-playing');
    $$('.tracks li').forEach(li => li.classList.remove('is-current'));
    nowEl.textContent = 'stopped. press play 4 more emo';
  }

  // 1 kHz at -18 dBFS when the volume is all the way up: an honest line-up tone.
  function playTone() {
    const o = keep(ctx.createOscillator());
    const g = keep(ctx.createGain());
    o.frequency.value = 1000;
    g.gain.value = 0.126;
    o.connect(g).connect(master);
    o.start();
  }

  // Paul Kellet's refined pink filter over white noise, looped from a 6 s buffer.
  function playPink() {
    const len = ctx.sampleRate * 6;
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buf.getChannelData(0);
    let b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0, peak = 0;
    for (let i = 0; i < len; i++) {
      const w = Math.random() * 2 - 1;
      b0 = 0.99886 * b0 + w * 0.0555179; b1 = 0.99332 * b1 + w * 0.0750759;
      b2 = 0.96900 * b2 + w * 0.1538520; b3 = 0.86650 * b3 + w * 0.3104856;
      b4 = 0.55000 * b4 + w * 0.5329522; b5 = -0.7616 * b5 - w * 0.0168980;
      const p = b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362;
      b6 = w * 0.115926;
      data[i] = p;
      peak = Math.max(peak, Math.abs(p));
    }
    for (let i = 0; i < len; i++) data[i] /= peak;
    const src = keep(ctx.createBufferSource());
    const g = keep(ctx.createGain());
    src.buffer = buf; src.loop = true;
    g.gain.value = 0.22;
    src.connect(g).connect(master);
    src.start();
  }

  // Two "clocks" a hair apart, one per ear, wandering in and out of lock.
  function playDrift() {
    const mk = (freq, pan) => {
      const o = keep(ctx.createOscillator());
      const g = keep(ctx.createGain());
      o.frequency.value = freq;
      g.gain.value = 0.14;
      let out = o.connect(g);
      if (ctx.createStereoPanner) {
        const p = keep(ctx.createStereoPanner());
        p.pan.value = pan;
        out = out.connect(p);
      }
      out.connect(master);
      o.start();
      return o;
    };
    mk(440, -0.7);
    const b = mk(440.8, 0.7);
    const lfo = keep(ctx.createOscillator());
    const depth = keep(ctx.createGain());
    lfo.frequency.value = 0.07;
    depth.gain.value = 0.7;
    lfo.connect(depth).connect(b.frequency);
    lfo.start();
  }

  // i–VI–III–VII in A minor at 150 bpm, as required by scene law.
  function playChip() {
    const bpm = 150, step = 60 / bpm / 4; // sixteenths
    const mtof = m => 440 * Math.pow(2, (m - 69) / 12);
    const chords = [
      [57, 60, 64], // Am
      [53, 57, 60], // F
      [48, 52, 55], // C
      [55, 59, 62], // G
    ];
    const arp = [0, 1, 2, 1, 0, 2, 1, 2, 0, 1, 2, 1, 2, 1, 0, 1];
    const lead = [76, null, 74, 72, null, 72, 71, 72, 76, null, 79, null, 77, 76, 74, null];
    const noiseBuf = (() => {
      const b = ctx.createBuffer(1, ctx.sampleRate * 0.1, ctx.sampleRate);
      const c = b.getChannelData(0);
      for (let i = 0; i < c.length; i++) c[i] = Math.random() * 2 - 1;
      return b;
    })();

    const note = (type, freq, t, dur, level) => {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.type = type;
      o.frequency.value = freq;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(level, t + 0.005);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      o.connect(g).connect(master);
      o.start(t); o.stop(t + dur + 0.02);
      o.onended = () => { o.disconnect(); g.disconnect(); };
    };
    const kick = t => {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.frequency.setValueAtTime(140, t);
      o.frequency.exponentialRampToValueAtTime(40, t + 0.12);
      g.gain.setValueAtTime(0.5, t);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.16);
      o.connect(g).connect(master);
      o.start(t); o.stop(t + 0.18);
      o.onended = () => { o.disconnect(); g.disconnect(); };
    };
    const hat = (t, level) => {
      const s = ctx.createBufferSource();
      const f = ctx.createBiquadFilter();
      const g = ctx.createGain();
      s.buffer = noiseBuf;
      f.type = 'highpass'; f.frequency.value = 7000;
      g.gain.setValueAtTime(level, t);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.05);
      s.connect(f).connect(g).connect(master);
      s.start(t); s.stop(t + 0.06);
      s.onended = () => { s.disconnect(); f.disconnect(); g.disconnect(); };
    };

    let n = 0;
    let next = ctx.currentTime + 0.08;
    const tick = () => {
      while (next < ctx.currentTime + 0.12) {
        const bar = Math.floor(n / 16) % 4;
        const s = n % 16;
        const ch = chords[bar];
        note('square', mtof(ch[arp[s]] + 12), next, step * 0.9, 0.05);
        if (s % 2 === 0) note('triangle', mtof(ch[0] - 12), next, step * 1.8, 0.22);
        if (Math.floor(n / 64) % 2 === 1 && lead[s] !== null) {
          note('square', mtof(lead[s] + (bar === 1 ? -3 : bar === 3 ? -2 : 0)), next, step * 1.6, 0.04);
        }
        if (s % 4 === 0) kick(next);
        if (s % 4 === 2) hat(next, 0.12);
        if (s === 12 && bar === 3) hat(next, 0.2);
        next += step;
        n++;
      }
    };
    tick();
    timer = setInterval(tick, 25);
  }

  function playMicCheck() {
    if (!('speechSynthesis' in window)) {
      toast('ur browser has no voice :( try a different track');
      stop();
      return;
    }
    const lines = ['Check.', 'Check.', 'One, two.', 'One, two.', 'Sibilance.', 'Sssssibilance.', 'Is this thing on?', 'Check, check.'];
    lines.forEach((line, i) => {
      const u = new SpeechSynthesisUtterance(line);
      u.lang = 'en-GB';
      u.volume = Math.max(0.05, vol());
      u.rate = 0.95;
      if (i === lines.length - 1) u.onend = () => { if (playing && current === 4) stop(); };
      speechSynthesis.speak(u);
    });
  }

  function play(i) {
    stop();
    current = i;
    if (i !== 4 && !ensureCtx()) { toast('no Web Audio in this browser :('); return; }
    playing = true;
    player.classList.add('is-playing');
    $$('.tracks li')[i].classList.add('is-current');
    nowEl.textContent = `♫ StOaTwOrKs LaBs — ${TRACKS[i]} ♫`;
    [playTone, playPink, playChip, playDrift, playMicCheck][i]();
  }

  $('[data-play]').addEventListener('click', () => play(current));
  $('[data-stop]').addEventListener('click', stop);
  $$('[data-track]').forEach(b => b.addEventListener('click', () => play(Number(b.dataset.track))));
  stop();
  nowEl.textContent = 'press play (no autoplay, i\'m not a monster)';

  /* ───────── comments that only live in your browser ───────── */
  const list = $('[data-comments]');
  const form = $('[data-addc]');
  const baseCount = list.children.length;

  function stamp(t) {
    const dt = new Date(t);
    const m = dt.toLocaleString('en-GB', { month: 'short' });
    let h = dt.getHours();
    const ampm = h >= 12 ? 'PM' : 'AM';
    h = h % 12 || 12;
    return `${m} ${dt.getDate()} ${dt.getFullYear()} ${h}:${pad(dt.getMinutes())} ${ampm}`;
  }

  function renderMine() {
    $$('.c--mine', list).forEach(li => li.remove());
    const mine = store.get('comments', []);
    const valid = Array.isArray(mine) ? mine.filter(c => c && typeof c.who === 'string' && typeof c.text === 'string') : [];
    valid.forEach((c, idx) => {
      const li = document.createElement('li');
      li.className = 'c c--mine';
      const who = document.createElement('div');
      who.className = 'c__who';
      const img = document.createElement('img');
      img.src = 'img/icon-64.png'; img.alt = ''; img.width = 64; img.height = 64;
      who.append(img, document.createTextNode(c.who.slice(0, 40)));
      const body = document.createElement('div');
      body.className = 'c__body';
      const date = document.createElement('p');
      date.className = 'c__date';
      date.textContent = stamp(c.at || Date.now()) + ' ';
      const del = document.createElement('button');
      del.type = 'button';
      del.textContent = '[delete]';
      del.style.cssText = 'background:none;border:0;color:inherit;font:inherit;cursor:pointer;text-decoration:underline;padding:0';
      del.addEventListener('click', () => {
        const now = store.get('comments', []);
        now.splice(idx, 1);
        store.set('comments', now);
        renderMine();
        toast('deleted. it never happened xD');
      });
      date.appendChild(del);
      const text = document.createElement('p');
      text.textContent = c.text.slice(0, 400);
      body.append(date, text);
      li.append(who, body);
      list.prepend(li);
    });
    const total = baseCount + valid.length;
    $$('[data-ccount],[data-ctotal]').forEach(el => { el.textContent = String(total); });
    return valid.length;
  }
  renderMine();

  form.addEventListener('submit', e => {
    e.preventDefault();
    const fd = new FormData(form);
    const who = String(fd.get('who') || '').trim();
    const text = String(fd.get('text') || '').trim();
    if (!who || !text) return;
    const mine = store.get('comments', []);
    const arr = Array.isArray(mine) ? mine : [];
    arr.push({ who, text, at: Date.now() });
    store.set('comments', arr.slice(-20));
    renderMine();
    const first = list.firstElementChild;
    if (first) first.classList.add('c--new');
    form.reset();
    toast('comment posted!!! (only u can see it lol)');
  });
})();
