/* Casa AI - card, sidebar panel and full screen chat. MIT License */
(() => {
  if (customElements.get('casa-ai-card')) return;

  /* ---------------------------------------------------------------- texts */
  const TX = {
    it: {
      ready: 'pronta', listen: 'ti ascolto…', think: 'sto pensando…', speak: 'sto parlando…', hello: 'Ciao', sub: 'Scrivimi o premi il microfono: rispondo e comando la casa.',
      write: 'Scrivi qui…', voice: 'Voce', cont: 'Conversazione continua', fresh: 'Nuova', yes: 'Sì', no: 'No', close: 'Chiudi', tap: 'Tocca per parlare',
      sugg: ['Quali luci sono accese?', 'Che temperatura c\'è in casa?', 'Che tempo fa domani?', 'Fammi un riassunto della casa'],
      nomic: 'Il microfono qui non si può usare: serve una connessione sicura (https), per esempio Home Assistant Cloud.', micerr: 'Microfono non disponibile: ',
      nostt: 'Non c\'è nessun motore per l\'ascolto: aggiungi la chiave Gemini oppure scegline uno in Casa AI → Opzioni → Voce.',
      off: 'Casa AI non è ancora configurata: Impostazioni → Dispositivi e servizi.', err: 'Qualcosa non ha funzionato: ', hush: 'Non ho sentito niente.', set: 'Opzioni',
      mode: 'Aspetto', mini: 'Tessera piccola', full: 'Chat completa', name: 'Nome mostrato', height: 'Altezza della chat (px)', demo: 'Dimostrazione', menu: 'Menu',
      who: 'Con chi sto parlando?', guest: 'Ospite', iam: 'Ti ho riconosciuto: ', voices: 'Voci', vt: 'Le voci di casa', vs: 'Ognuno registra la sua voce una volta: premi Registra e leggi ad alta voce il testo che compare, per 20 secondi. Poi vi riconosco da solo.',
      rec: 'Registra', again: 'Ripeti', norec: 'non registrata', samples: 'registrata', add: 'Altra persona', sure: 'Cancello?', ready3: 'preparati… ', read: 'leggi ad alta voce… ', saving: 'salvo la voce…', cancel: 'Annulla', back: 'Torna alla chat',
      saved: n => `Voce di ${n} salvata. Puoi ripetere per migliorarla.`, novoice: 'Non ho sentito bene la voce: parla più vicino e riprova.', noaddon: 'Il riconoscimento delle voci non risponde: controlla che l\'add-on Casa AI - Voices sia avviato.', many: 'Ci sono già troppe voci registrate.',
      script: 'Ciao, sono io. La sera mi piace la casa calda, la musica in soggiorno e le luci soffuse. Domani vorrei sapere che tempo fa, chiudere le tapparelle quando fa buio e accendere la luce in cucina. Adesso conto fino a dieci: uno, due, tre, quattro, cinque, sei, sette, otto, nove, dieci.',
    },
    en: {
      ready: 'ready', listen: 'listening…', think: 'thinking…', speak: 'speaking…', hello: 'Hello', sub: 'Write to me or press the microphone: I answer and run the house.',
      write: 'Write here…', voice: 'Voice', cont: 'Continuous conversation', fresh: 'New', yes: 'Yes', no: 'No', close: 'Close', tap: 'Tap to talk',
      sugg: ['Which lights are on?', 'What is the temperature at home?', 'What is the weather tomorrow?', 'Give me a summary of the house'],
      nomic: 'The microphone cannot be used here: a secure connection (https) is needed, for example Home Assistant Cloud.', micerr: 'Microphone not available: ',
      nostt: 'There is no listening engine: add a Gemini key or choose one in Casa AI → Options → Voice.',
      off: 'Casa AI is not configured yet: Settings → Devices & services.', err: 'Something went wrong: ', hush: 'I heard nothing.', set: 'Options',
      mode: 'Look', mini: 'Small tile', full: 'Full chat', name: 'Displayed name', height: 'Chat height (px)', demo: 'Demo', menu: 'Menu',
      who: 'Who am I talking to?', guest: 'Guest', iam: 'I recognised you: ', voices: 'Voices', vt: 'The voices of the house', vs: 'Everyone records their voice once: press Record and read aloud the text that appears, for 20 seconds. Then I will recognise you.',
      rec: 'Record', again: 'Repeat', norec: 'not recorded', samples: 'recorded', add: 'Someone else', sure: 'Delete?', ready3: 'get ready… ', read: 'read aloud… ', saving: 'saving the voice…', cancel: 'Cancel', back: 'Back to the chat',
      saved: n => `${n}'s voice saved. You can repeat to improve it.`, novoice: 'I did not hear the voice well: come closer and try again.', noaddon: 'The voice recognition does not answer: check that the Casa AI - Voices add-on is running.', many: 'Too many voices are already recorded.',
      script: 'Hello, it is me. In the evening I like a warm house, music in the living room and soft lights. Tomorrow I would like to know what the weather is like, close the shutters when it gets dark and turn on the kitchen light. Now I count to ten: one, two, three, four, five, six, seven, eight, nine, ten.',
    },
  };
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const fmt = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\n/g, '<br>');
  const STOP = /^(ok(ay)?|va bene|grazie|allora|well|alright)?\s*(basta|stop|fine|ho finito|abbiamo finito|chiudi|arrivederci|that'?s all|bye|goodbye|we'?re done)(\s+(cos[iì]|grazie|per ora|thanks|thank you|for now))*$/;

  /* ---------------------------------------------------------------- one shared chat for the whole page */
  const LS = 'casa_ai_v1';
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(LS)) || {}; } catch (e) { /* private mode */ }
  const S = {msgs: saved.msgs || [], conv: null, voice: saved.voice !== false, cont: !!saved.cont, phase: '', part: '', els: new Set(), info: null, infoErr: '', hass: null, run: null, silent: 0, user: saved.user, who: '', pend: null, at: 0, pan: false, vo: null, vmsg: '', rec: null, del: ''};
  const t = k => (TX[(S.hass?.language || navigator.language || 'en').slice(0, 2)] || TX.en)[k];
  const shared = () => !!S.info?.shared;   // wall tablet used by everybody: nothing is kept
  const save = () => { try { localStorage.setItem(LS, JSON.stringify({msgs: shared() ? [] : S.msgs.slice(-60), voice: S.voice, cont: S.cont, user: S.user})); } catch (e) { /* full */ } };
  const all = () => S.els.forEach(e => e.refresh());
  const clock = () => new Date().toLocaleTimeString(S.hass?.language || [], {hour: '2-digit', minute: '2-digit'});
  const buzz = () => window.dispatchEvent(new CustomEvent('haptic', {detail: 'light'}));
  const push = (r, txt, more) => { S.at = Date.now(); S.msgs.push({r, t: txt, h: clock(), ...more}); save(); };

  let asking = null, askedAt = 0;
  const setHass = hass => {
    const first = S.hass !== hass; S.hass = hass;
    if (!first) return;
    if (hass.user && S.user !== hass.user.id) { S.user = hass.user.id; S.msgs = []; S.conv = null; save(); }   // a chat never passes from one user to another
    if (!S.info && !asking && Date.now() - askedAt > 5000) {
      askedAt = Date.now();
      asking = hass.callWS({type: 'casa_ai/info'}).then(i => { S.info = i; S.infoErr = ''; if (i.shared) { S.msgs = []; S.conv = null; save(); tellWho(''); } }).catch(e => { S.infoErr = e.code === 'not_found' || e.code === 'unknown_command' ? 'off' : ''; }).finally(() => { asking = null; all(); });
    }
  };

  /* ---------------------------------------------------------------- sound */
  let audio = null;
  const unlock = () => { if (audio) return; audio = new Audio(); audio.playsInline = true; audio.src = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA='; audio.play().catch(() => {}); };
  const hush = () => { if (audio) { audio.onended = audio.onerror = null; audio.pause(); } try { speechSynthesis.cancel(); } catch (e) { /* not available */ } };
  const device = (text, done) => {   // voice of the phone or browser, when the other one is not available
    let end = false; const fin = () => { if (!end) { end = true; done(); } };
    try {
      if (!window.speechSynthesis || !text) return fin();
      const u = new SpeechSynthesisUtterance(text); u.lang = S.hass?.language || 'en';
      u.onend = u.onerror = fin; speechSynthesis.cancel(); speechSynthesis.speak(u);
      setTimeout(() => { if (!speechSynthesis.speaking) fin(); }, 2500); setTimeout(fin, 3000 + text.length * 120);
    } catch (e) { fin(); }
  };

  /* ---------------------------------------------------------------- microphone: 16 kHz PCM to the Assist pipeline */
  const mic = {lvl: 0};
  const micOff = () => {
    if (mic.id != null && mic.on) { try { S.hass.connection.socket.send(new Uint8Array([mic.id])); } catch (e) { /* closed */ } }
    mic.on = false;
    try { mic.node?.disconnect(); mic.stream?.getTracks().forEach(x => x.stop()); mic.ctx?.close(); } catch (e) { /* closed */ }
    mic.node = mic.stream = mic.ctx = mic.id = null; mic.lvl = 0;
  };
  const micOn = async () => {
    mic.id = null; mic.buf = []; mic.rec = null; mic.max = 0;
    mic.stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true}});
    mic.ctx = new (window.AudioContext || window.webkitAudioContext)();
    if (mic.ctx.state === 'suspended') await mic.ctx.resume();
    const ratio = mic.ctx.sampleRate / 16000, src = mic.ctx.createMediaStreamSource(mic.stream);
    mic.on = true; mic.node = mic.ctx.createScriptProcessor(4096, 1, 1);
    mic.node.onaudioprocess = e => {
      if (!mic.on) return;
      const f = e.inputBuffer.getChannelData(0), n = Math.floor(f.length / ratio), out = new Int16Array(n); let peak = 0;
      for (let i = 0; i < n; i++) {
        const a = Math.floor(i * ratio), b = Math.max(a + 1, Math.floor((i + 1) * ratio)); let s = 0;
        for (let j = a; j < b; j++) s += f[j];
        const v = Math.max(-1, Math.min(1, s / (b - a))); if (Math.abs(v) > peak) peak = Math.abs(v); out[i] = v * 32767;
      }
      mic.lvl = mic.lvl * .6 + peak * .4; if (mic.rec) { if (mic.len < mic.max) { mic.rec.push(out); mic.len += out.length; } } if (!S.rec) micSend(new Uint8Array(out.buffer));
      S.els.forEach(x => x.style.setProperty('--lv', Math.min(1, mic.lvl * 4).toFixed(2)));
    };
    src.connect(mic.node); mic.node.connect(mic.ctx.destination);
  };
  const micSend = b => {
    if (mic.id == null) { mic.buf.push(b); return; }
    const p = new Uint8Array(b.length + 1); p[0] = mic.id; p.set(b, 1);
    try { S.hass.connection.socket.send(p); } catch (e) { /* closed */ }
  };

  const keep = sec => { mic.rec = []; mic.len = 0; mic.max = sec * 16000; };   // keep a copy, to recognise the voice
  const kept = () => { const out = new Int16Array(mic.len || 0); let i = 0; (mic.rec || []).forEach(x => { out.set(x, i); i += x.length; }); mic.rec = null; mic.len = 0; return out; };
  const b64 = pcm => { const u = new Uint8Array(pcm.buffer, pcm.byteOffset, pcm.byteLength); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return btoa(s); };
  const ws = (type, data, sec = 20) => Promise.race([S.hass.callWS({type: 'casa_ai/' + type, ...data}), new Promise((_, no) => setTimeout(() => no(new Error('timeout')), sec * 1000))]);

  /* ---------------------------------------------------------------- shared tablet: who is talking */
  const tellWho = name => ws('speaker', {name}).catch(() => {});
  const setWho = async name => {   // a new person never sees the conversation of another one
    if (S.who && S.who !== name) { S.conv = null; S.msgs = S.msgs.slice(-1).filter(m => m.r === 'u'); }
    S.who = name; await tellWho(name === t('guest') ? '' : name);
  };
  const people = () => [...new Set([...(S.info?.people || []), ...Object.keys(S.vo || {})])];
  const nameIn = text => {
    const low = ' ' + text.toLowerCase().replace(/[^\p{L}\s']/gu, ' ').replace(/\s+/g, ' ').trim() + ' ';
    const known = people().concat(t('guest')).find(n => low.includes(' ' + n.toLowerCase() + ' ')); if (known) return known;
    const m = text.match(/^(?:ciao |hello |hi )?(?:sono|mi chiamo|i am|i'm|my name is)\s+(\p{L}{2,20})[.!]?$/iu); return m ? m[1][0].toUpperCase() + m[1].slice(1) : '';
  };
  const askWho = (text, spoken) => {
    S.pend = {text, spoken}; setPhase('');
    if (spoken) { S.phase = 'speak'; all(); device(t('who'), () => { if (S.phase !== 'speak') return; setPhase(''); listen(true); }); }
  };
  const pick = async name => {
    if (S.phase) stopAll(); const p = S.pend; S.pend = null; S.phase = 'think'; all(); await setWho(name);
    if (S.phase !== 'think') return; S.phase = ''; if (p) start(p.text, false, p.spoken); else all();
  };
  const heardBy = async (text, pcm) => {   // after the voice became text, before answering
    let gone = false; S.run = {stop: () => { gone = true; }}; setPhase('think');
    let n = ''; if (S.info.voices && pcm.length > 12000) { try { n = (await ws('voice_identify', {audio: b64(pcm)}, 8)).name || ''; } catch (e) { /* asks */ } }
    if (gone) return; S.run = null;
    const p = S.pend, said = p && nameIn(text);
    if (n && n !== S.who) { await setWho(n); if (gone) return; push('n', t('iam') + n); }
    if (p && said) { S.pend = null; if (!n) await setWho(said); start(p.text, false, true); }
    else if (p && !S.who) { S.pend = p; setPhase(''); }
    else if (!S.who) askWho(text, true);
    else { S.pend = null; start(text, false, true); }
  };
  const forgetWho = () => { if (S.phase) stopAll(); S.msgs = []; S.conv = null; S.who = ''; S.pend = null; S.pan = false; save(); tellWho(''); all(); };
  setInterval(() => { if (shared() && !S.phase && !S.rec && (S.who || S.pend || S.msgs.length) && Date.now() - S.at > 300000) forgetWho(); }, 20000);

  /* ---------------------------------------------------------------- the voices of the house */
  const loadVoices = async () => {
    try { const x = await ws('voices'); if (x.error) throw x; S.vo = x.people || {}; } catch (e) { S.vmsg = t('noaddon'); } all();
  };
  const sleep = ms => new Promise(x => setTimeout(x, ms));
  const record = async name => {
    name = (name || '').trim().replace(/\s+/g, ' ').slice(0, 40); if (!name || S.rec) return;
    if (S.phase) stopAll(); S.vmsg = '';
    if (!navigator.mediaDevices?.getUserMedia || !window.isSecureContext) { S.vmsg = t('nomic'); all(); return; }
    const me = S.rec = {name, txt: t('ready3')}; all();
    try { await Promise.race([micOn(), sleep(15000).then(() => { throw new Error('timeout'); })]); }
    catch (e) { micOff(); if (S.rec === me) S.rec = null; S.vmsg = t('micerr') + (e.message || e); all(); return; }
    if (S.rec !== me) return micOff();
    const tick = async (key, n) => { for (let i = n; i > 0; i--) { if (S.rec !== me) return false; me.txt = t(key) + i; all(); await sleep(1000); } return S.rec === me; };
    if (!await tick('ready3', 3)) return micOff();
    keep(21); const fine = await tick('read', 20), pcm = kept(); micOff(); if (!fine) return;
    me.txt = t('saving'); all(); let ok = 0, err = '';
    for (let i = 0; i + 24000 < pcm.length; i += 80000) {
      try { const x = await ws('voice_enroll', {name, audio: b64(pcm.subarray(i, i + 80000))}, 30); if (x.samples) ok++; else err = x.error; } catch (e) { err = e.message || e.code; }
    }
    if (S.rec !== me) return; S.rec = null; await loadVoices();
    S.vmsg = ok ? t('saved')(name) : err === 'not_available' ? t('noaddon') : err === 'too_many' ? t('many') : !err || err === 'too_short' ? t('novoice') : t('err') + err; all();
  };
  const forgetVoice = async name => {
    if (S.del !== name) { S.del = name; all(); setTimeout(() => { if (S.del === name) { S.del = ''; all(); } }, 4000); return; }   // two taps
    S.del = ''; try { await ws('voice_delete', {name}); } catch (e) { S.vmsg = t('err') + (e.message || e.code); } loadVoices();
  };
  const voicesPage = () => {
    if (S.rec) return `<div class="rc"><b>${esc(S.rec.name)}: ${esc(S.rec.txt)}</b><p>${esc(t('script'))}</p><button class="ch" data-a="recno">${t('cancel')}</button></div>`;
    return `<div class="vp"><b class="vh">${t('vt')}</b>${S.vmsg ? `<div class="vm">${esc(S.vmsg)}</div>` : ''}<span>${t('vs')}</span>` + people().map(n => { const k = (S.vo || {})[n];
      return `<div class="vr"><div><b>${esc(n)}</b><small class="${k ? 'ok' : ''}">${k ? '✓ ' + t('samples') : t('norec')}</small></div><button class="ch on" data-a="rec" data-n="${esc(n)}"><ha-icon icon="mdi:microphone"></ha-icon>${k ? t('again') : t('rec')}</button>${k ? `<button class="ch ${S.del === n ? 'sure' : 'ic'}" data-a="vdel" data-n="${esc(n)}">${S.del === n ? t('sure') : '<ha-icon icon="mdi:delete-outline"></ha-icon>'}</button>` : ''}</div>`; }).join('')
      + `<div class="vr"><input class="vn" maxlength="30" placeholder="${t('add')}"><button class="ch on" data-a="recnew"><ha-icon icon="mdi:microphone"></ha-icon>${t('rec')}</button></div><button class="ch bk" data-a="voices"><ha-icon icon="mdi:arrow-left"></ha-icon>${t('back')}</button></div>`;
  };

  /* ---------------------------------------------------------------- a question */
  const setPhase = p => { S.phase = p; all(); };
  const stopAll = () => { S.rec = null; S.run?.stop(); micOff(); hush(); S.run = null; S.part = ''; setPhase(''); };

  const start = async (text, audioIn, spoken) => {
    const hass = S.hass, info = S.info;
    if (!info?.pipeline) { push('e', t('off')); all(); return; }
    let unsub = null, over = false, reply = '', speakUrl = null, heard = !audioIn, silence = false, wantSpeak = S.voice || audioIn || spoken, check = audioIn && shared();
    const run = S.run = {stop: () => { over = true; try { unsub?.(); } catch (e) { /* gone */ } clearTimeout(watch); }};
    const watch = setTimeout(() => finish('timeout'), 120000);
    const finish = err => {
      if (over) return; run.stop(); micOff(); S.part = ''; S.run = null;
      if (silence) { if (++S.silent <= 3 && S.cont) return listen(true); if (!S.cont) push('e', t('hush')); setPhase(''); return; }
      if (reply) push('a', reply, {f: 1}); else if (err) push('e', t('err') + err);
      if (!reply || !wantSpeak) { setPhase(''); return; }
      setPhase('speak');
      let ended = false;
      const after = () => { if (ended) return; ended = true; if (S.phase !== 'speak') return; setPhase(''); if ((audioIn || spoken) && S.cont) { S.silent = 0; listen(true); } };
      if (!speakUrl || !audio) return device(reply, after);
      const guard = setTimeout(() => { if (audio.paused || !audio.currentTime) { hush(); device(reply, after); } }, 12000);
      audio.onended = () => { clearTimeout(guard); after(); }; audio.onerror = () => { clearTimeout(guard); device(reply, after); };
      audio.src = hass.hassUrl ? hass.hassUrl(speakUrl) : speakUrl; audio.play().catch(() => { clearTimeout(guard); device(reply, after); });
    };
    setPhase(audioIn ? 'listen' : 'think');
    const onEvent = ev => {
      if (over) return; const d = ev.data || {};
      if (ev.type === 'run-start') { if (audioIn) { mic.id = d.runner_data?.stt_binary_handler_id; (mic.buf || []).splice(0).forEach(micSend); } }
      else if (ev.type === 'stt-vad-end') { micOff(); setPhase('think'); }
      else if (ev.type === 'stt-end') {
        micOff(); heard = true; const x = (d.stt_output?.text || '').trim();
        if (!x) { silence = true; return finish(); }
        push('u', x, {v: 1}); S.silent = 0;
        if (STOP.test(x.toLowerCase().replace(/[.,!?]/g, '').trim())) { S.cont && (S.silent = 9); run.stop(); S.run = null; setPhase(''); return; }
        if (check) { run.stop(); S.run = null; heardBy(x, kept()); return; }
        setPhase('think');
      }
      else if (ev.type === 'intent-progress') {
        const dl = d.chat_log_delta || {};
        if (dl.role === 'assistant') S.part = '';
        if (dl.content) { S.part += dl.content; S.at = Date.now(); S.els.forEach(x => x.partial()); }
      }
      else if (ev.type === 'intent-end') {
        S.conv = d.intent_output?.conversation_id || S.conv;
        reply = (d.intent_output?.response?.speech?.plain?.speech || '').trim();
        if (!wantSpeak || !info.tts) finish();
      }
      else if (ev.type === 'tts-end') { speakUrl = d.tts_output?.url; finish(); }
      else if (ev.type === 'error') {
        if (d.code === 'stt-no-text-recognized' || d.code === 'wake-word-timeout') { silence = true; return finish(); }
        finish(reply ? '' : d.message || d.code);   // the answer is there and only the voice failed: the device reads it
      }
      else if (ev.type === 'run-end') finish(reply ? '' : '?');
    };
    const msg = {type: 'assist_pipeline/run', pipeline: info.pipeline, start_stage: audioIn ? 'stt' : 'intent', end_stage: check ? 'stt' : wantSpeak && info.tts ? 'tts' : 'intent', conversation_id: S.conv, timeout: 115,
      input: audioIn ? {sample_rate: 16000} : {text}};
    try { unsub = await hass.connection.subscribeMessage(onEvent, msg); if (over) unsub(); } catch (e) { finish(e.message || String(e)); }
  };
  const ask = text => {
    text = (text || '').trim(); if (!text || S.phase === 'think' || S.phase === 'listen') return;
    if (S.phase) stopAll();
    buzz(); unlock(); push('u', text);
    if (shared()) { const n = S.pend && nameIn(text); if (n) return pick(n); if (!S.who) return askWho(text, false); }
    start(text, false);
  };
  const listen = async auto => {
    if (S.phase || S.rec) return;
    if (!S.info) { push('e', t('off')); all(); return; }
    if (!auto) { buzz(); unlock(); S.silent = 0; }
    if (!navigator.mediaDevices?.getUserMedia || !window.isSecureContext) {
      const ext = S.hass?.auth?.external;   // inside the app without https: use the app's own assistant
      if (!auto && ext?.config?.hasAssist) return ext.fireMessage({type: 'assist/show', payload: {pipeline_id: S.info.pipeline, start_listening: true}});
      push('e', t('nomic')); all(); return;
    }
    if (!S.info.stt) { push('e', t('nostt')); all(); return; }
    S.phase = 'listen'; all();
    try { await micOn(); } catch (e) { micOff(); S.phase = ''; push('e', t('micerr') + (e.message || e)); all(); return; }
    if (S.phase !== 'listen') return micOff();
    if (shared()) keep(10);
    start('', true);
  };
  const micTap = () => { if (S.phase === 'listen') { micOff(); setPhase('think'); } else if (S.phase) stopAll(); else listen(false); };

  /* ---------------------------------------------------------------- style */
  const CSS = `
  :host { display: block; --lv: 0; --c1: #7c4dff; --c2: #00e5ff; --c3: #ff4081; }
  * { box-sizing: border-box; }
  button { all: unset; box-sizing: border-box; cursor: pointer; -webkit-tap-highlight-color: transparent; user-select: none; -webkit-user-select: none; transition: transform .15s, background .3s, box-shadow .3s; }
  button:active { transform: scale(.92); } button:focus-visible { outline: 2px solid var(--c2); outline-offset: 2px; }
  .box { position: relative; isolation: isolate; overflow: hidden; color: #fff; font-family: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif; border-radius: var(--ha-card-border-radius, 20px); display: flex; flex-direction: column;
    background: radial-gradient(60% 80% at 0 0, #7c4dff45, transparent 60%), radial-gradient(60% 80% at 100% 100%, #00e5ff33, transparent 60%), linear-gradient(160deg, #161030, #0b0a14); }
  .box::before { content: ''; position: absolute; inset: 0; border-radius: inherit; padding: 1.5px; pointer-events: none; background: linear-gradient(120deg, var(--c1), var(--c2), var(--c3), var(--c1)); background-size: 300% 300%; animation: flow 8s linear infinite; opacity: .6;
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0); -webkit-mask-composite: xor; mask: linear-gradient(#000 0 0) content-box exclude, linear-gradient(#000 0 0); }
  .box.fs { border-radius: 0; } .box.fs::before { display: none; }
  .box[data-p=think]::before, .box[data-p=listen]::before, .box[data-p=speak]::before { opacity: 1; animation-duration: 2s; }
  @keyframes flow { to { background-position: 300% 0; } }
  .orb { position: relative; width: 44px; height: 44px; flex: none; display: grid; place-items: center; }
  .orb i { position: absolute; inset: 0; border-radius: 50%; background: conic-gradient(var(--c1), var(--c2), var(--c3), var(--c1)); animation: rot 4s linear infinite; -webkit-mask: radial-gradient(circle, transparent 54%, #000 57%); mask: radial-gradient(circle, transparent 54%, #000 57%); }
  .orb::after { content: ''; position: absolute; inset: 4px; border-radius: 50%; box-shadow: 0 0 18px #7c4dffaa; }
  .orb ha-icon { --mdc-icon-size: 22px; color: #e0d4ff; filter: drop-shadow(0 0 8px #b388ff); animation: breathe 2.6s ease-in-out infinite; }
  .orb.big { width: 84px; height: 84px; } .orb.big ha-icon { --mdc-icon-size: 40px; }
  [data-p=think] .orb i { animation-duration: .9s; } [data-p=speak] .orb ha-icon { animation-duration: .5s; }
  @keyframes rot { to { transform: rotate(360deg); } } @keyframes breathe { 50% { transform: scale(1.15); } }
  .hd { display: flex; align-items: center; gap: 10px; padding: 14px 14px 10px; flex-wrap: wrap; }
  .tt { display: grid; flex: 1; min-width: 100px; } .tt b { font-size: 18px; background: linear-gradient(90deg, #fff, #b388ff, var(--c2)); -webkit-background-clip: text; background-clip: text; color: transparent; }
  .st { font-size: 12px; color: #a99ccf; } [data-p=listen] .st { color: #ff80ab; } [data-p=think] .st { color: #18ffff; } [data-p=speak] .st { color: #b9f6ca; }
  .tg, .tr { display: flex; gap: 6px; flex-wrap: wrap; } .tr:empty { display: none; }
  .hd { container-type: normal; } .chat { container-type: inline-size; } @container (max-width: 640px) { .tr { order: 1; } .tg { order: 2; flex-basis: 100%; } }
  .ch { display: inline-flex; align-items: center; gap: 5px; padding: 7px 11px; border-radius: 99px; font-size: 12px; font-weight: 700; color: #cfc6ea; background: #ffffff10; box-shadow: inset 0 0 0 1px #ffffff26; }
  .ch ha-icon { --mdc-icon-size: 16px; } .ch.on { color: #fff; background: #7c4dff66; box-shadow: inset 0 0 0 1px #b388ff, 0 0 12px #7c4dff88; } .ch.ic { padding: 7px; }
  .ls { flex: 1; min-height: 0; overflow-y: auto; padding: 6px 14px; display: flex; flex-direction: column; gap: 10px; overscroll-behavior: contain; -webkit-overflow-scrolling: touch; }
  .m { display: flex; flex-direction: column; max-width: 84%; animation: in .3s ease-out; } @keyframes in { from { opacity: 0; transform: translateY(8px); } }
  .m .b { padding: 10px 14px; border-radius: 18px; font-size: 15px; line-height: 1.4; overflow-wrap: anywhere; } .m s { text-decoration: none; font-size: 10px; color: #8c80b0; padding: 3px 6px 0; }
  .m.u { align-self: flex-end; align-items: flex-end; } .m.u .b { background: linear-gradient(135deg, #7c4dff, #5e35d8); border-bottom-right-radius: 6px; }
  .m.a { align-self: flex-start; } .m.a .b { background: #ffffff14; box-shadow: inset 0 0 0 1px #ffffff1f; border-bottom-left-radius: 6px; }
  .m.e { align-self: center; max-width: 94%; } .m.e .b { background: #ff525226; color: #ffcdd2; font-size: 13px; text-align: center; } .m ha-icon { --mdc-icon-size: 15px; vertical-align: -2px; }
  .m.n { align-self: center; } .m.n .b { background: #00e5ff1f; color: #b2f5ff; font-size: 13px; padding: 6px 14px; } .m.n s { display: none; }
  .wq { display: grid; gap: 10px; justify-items: center; padding: 8px 0; } .wq b { font-size: 17px; } .sg button.pp { font-size: 16px; font-weight: 700; padding: 12px 22px; background: #7c4dff55; box-shadow: inset 0 0 0 1px #b388ff; }
  .vp { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; padding: 4px 0 16px; width: 100%; max-width: 640px; margin: 0 auto; } .vp > span { color: #b9aedb; font-size: 14px; line-height: 1.4; } .vh { font-size: 20px; } .vm { padding: 11px 14px; border-radius: 14px; background: #00e5ff1f; color: #d6fbff; font-size: 14px; }
  .vr { display: flex; align-items: center; gap: 8px; padding: 10px 12px; border-radius: 16px; background: #ffffff10; } .vr > div { flex: 1; display: grid; min-width: 0; } .vr small { color: #a99ccf; } .vr small.ok { color: #69f0ae; } .vr .ch { padding: 10px 14px; font-size: 13px; } .vr .ch.ic { padding: 10px; } .ch.sure { background: #ff5252; color: #fff; }
  .vn { flex: 1; min-width: 0; height: 40px; border: 0; border-radius: 99px; padding: 0 16px; font: inherit; font-size: 16px; color: #fff; background: #ffffff14; outline: none; } .bk { justify-self: center; margin-top: 6px; padding: 10px 16px; }
  .rc { flex: 1; display: grid; align-content: center; justify-items: center; gap: 14px; text-align: center; padding: 8px; } .rc > b { font-size: 20px; color: #ff80ab; } .rc p { margin: 0; font-size: clamp(20px, 3.4vw, 36px); line-height: 1.4; font-weight: 600; max-width: 1000px; }
  .yn { display: flex; gap: 8px; padding-top: 8px; } .yn button { padding: 9px 22px; border-radius: 99px; font-weight: 800; font-size: 14px; } .yn .y { background: #00c853; color: #04210f; } .yn .n { background: #ffffff1c; }
  .dt { display: flex; gap: 5px; } .dt i { width: 8px; height: 8px; border-radius: 50%; background: var(--c2); animation: dot 1s infinite alternate; } .dt i:nth-child(2) { animation-delay: .2s; } .dt i:nth-child(3) { animation-delay: .4s; } @keyframes dot { from { opacity: .2; transform: translateY(2px); } }
  .em { flex: 1; display: grid; align-content: center; justify-items: center; gap: 10px; text-align: center; padding: 14px; } .em b { font-size: 24px; } .em span { color: #b9aedb; font-size: 14px; max-width: 320px; }
  .sg { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; padding-top: 8px; } .sg button { padding: 10px 14px; border-radius: 99px; font-size: 13px; background: #ffffff12; box-shadow: inset 0 0 0 1px #ffffff26; }
  .in { display: flex; align-items: center; gap: 8px; padding: 10px 14px calc(14px + var(--sb, 0px)); }
  .in input { flex: 1; min-width: 0; height: 46px; border-radius: 99px; border: 0; padding: 0 18px; font: inherit; font-size: 16px; color: #fff; background: #ffffff14; box-shadow: inset 0 0 0 1px #ffffff26; outline: none; } .in input:focus { box-shadow: inset 0 0 0 1.5px var(--c2); } .in input::placeholder { color: #9d92bf; }
  .rd { width: 46px; height: 46px; border-radius: 50%; display: grid; place-items: center; flex: none; } .rd ha-icon { --mdc-icon-size: 22px; }
  .mic { background: linear-gradient(135deg, var(--c3), var(--c1)); box-shadow: 0 0 calc(8px + 30px * var(--lv)) var(--c3); } [data-p=listen] .mic { transform: scale(calc(1 + .18 * var(--lv))); } .snd { background: #ffffff1a; }
  .tile { cursor: pointer; flex-direction: row; align-items: center; gap: 12px; padding: 12px 14px; width: 100%; height: 100%; min-height: 64px; } .tile .tt b { font-size: 16px; } .tile .go { color: #cfc6ea; --mdc-icon-size: 22px; }
  @media (prefers-reduced-motion: reduce) { * { animation: none !important; } }`;

  /* ---------------------------------------------------------------- the chat */
  class Chat extends HTMLElement {
    connectedCallback() { S.els.add(this); if (!this.shadowRoot) this.build(); this.refresh(); }
    disconnectedCallback() { S.els.delete(this); }
    set opts(o) { this._o = o; if (this.shadowRoot) this.refresh(); }
    get o() { return this._o || {}; }
    build() {
      const r = this.attachShadow({mode: 'open'});
      r.innerHTML = `<style>${CSS} :host { height: 100%; } .box { height: 100%; }</style><div class="box chat">
        <div class="hd"><button class="ch ic menu" data-a="menu"><ha-icon icon="mdi:menu"></ha-icon></button><div class="orb"><i></i><ha-icon icon="mdi:creation"></ha-icon></div><div class="tt"><b></b><span class="st"></span></div>
          <div class="tg"><button class="ch vo" data-a="voice"><ha-icon></ha-icon><span></span></button><button class="ch co" data-a="cont"><ha-icon icon="mdi:repeat"></ha-icon><span></span></button><button class="ch wh" data-a="whoask"><ha-icon icon="mdi:account"></ha-icon><span></span></button><button class="ch vs" data-a="voices"><ha-icon icon="mdi:account-voice"></ha-icon><span></span></button><button class="ch nw" data-a="new"><ha-icon icon="mdi:broom"></ha-icon><span></span></button></div>
          <div class="tr"><button class="ch ic op" data-a="set"><ha-icon icon="mdi:cog"></ha-icon></button><button class="ch ic cl" data-a="close"><ha-icon icon="mdi:close"></ha-icon></button></div></div>
        <div class="ls" aria-live="polite"></div>
        <div class="in"><button class="rd mic" data-a="mic"><ha-icon icon="mdi:microphone"></ha-icon></button><input enterkeyhint="send" autocomplete="off"><button class="rd snd" data-a="send"><ha-icon icon="mdi:send"></ha-icon></button></div></div>`;
      const list = r.querySelector('.ls'); ['keydown', 'keyup', 'keypress'].forEach(n => list.addEventListener(n, e => e.stopPropagation())); new ResizeObserver(() => { if (!S.pan) list.scrollTop = list.scrollHeight; }).observe(list);
      const inp = r.querySelector('.in input');
      ['keydown', 'keyup', 'keypress'].forEach(n => inp.addEventListener(n, e => { e.stopPropagation(); if (n === 'keydown' && e.key === 'Enter' && !e.isComposing) { ask(inp.value); inp.value = ''; } }));
      r.addEventListener('click', e => {
        const b = e.target.closest('[data-a]'); if (!b) return; e.stopPropagation(); const a = b.dataset.a;
        if (this.o.demo && a !== 'close') return;
        if (a === 'send') { ask(inp.value); inp.value = ''; }
        else if (a === 'q') ask(b.dataset.q);
        else if (a === 'mic') micTap();
        else if (a === 'voice') { S.voice = !S.voice; if (!S.voice) { hush(); if (S.phase === 'speak') S.phase = ''; } save(); all(); }
        else if (a === 'cont') { S.cont = !S.cont; save(); all(); }
        else if (a === 'who') pick(b.dataset.n);
        else if (a === 'whoask') forgetWho();
        else if (a === 'voices') { if (S.rec) return; if (S.phase) stopAll(); S.pan = !S.pan; S.vmsg = ''; if (S.pan) loadVoices(); all(); }
        else if (a === 'rec') record(b.dataset.n);
        else if (a === 'recnew') { const x = r.querySelector('.vn').value.trim(); if (x) record(x[0].toUpperCase() + x.slice(1)); }
        else if (a === 'recno') { S.rec = null; micOff(); all(); }
        else if (a === 'vdel') forgetVoice(b.dataset.n);
        else if (a === 'new' && shared()) forgetWho();
        else if (a === 'new') { if (S.phase) stopAll(); S.msgs = []; S.conv = null; S.pan = false; save(); all(); }
        else if (a === 'menu') this.dispatchEvent(new CustomEvent('hass-toggle-menu', {bubbles: true, composed: true}));
        else if (a === 'set') { this.o.close?.(); history.pushState(null, '', '/config/integrations/integration/casa_ai'); window.dispatchEvent(new CustomEvent('location-changed')); }
        else if (a === 'close') this.o.close?.();
      });
    }
    partial() {
      const b = this.shadowRoot?.querySelector('.pz .b'); if (!b) return this.refresh();
      b.innerHTML = fmt(S.part); const ls = this.shadowRoot.querySelector('.ls'); ls.scrollTop = ls.scrollHeight;
    }
    refresh() {
      const r = this.shadowRoot; if (!r) return; const $ = q => r.querySelector(q), o = this.o, demo = o.demo;
      const phase = demo ? '' : S.phase, msgs = demo ? demo : S.msgs, show = (q, v) => { $(q).style.display = v ? '' : 'none'; };
      const box = $('.box'); box.dataset.p = phase; box.classList.toggle('fs', !!o.fs);
      $('.tt b').textContent = o.name || S.info?.name || 'Casa AI';
      $('.st').textContent = phase ? t(phase) : S.infoErr === 'off' && !demo ? t('off') : t('ready');
      $('.vo').classList.toggle('on', S.voice); $('.vo ha-icon').setAttribute('icon', S.voice ? 'mdi:volume-high' : 'mdi:volume-off'); $('.vo span').textContent = t('voice');
      $('.co').classList.toggle('on', S.cont); $('.co span').textContent = t('cont'); $('.nw span').textContent = t('fresh');
      show('.wh', !demo && shared() && S.who && !S.pan); $('.wh span').textContent = S.who; show('.vs', !demo && S.info?.voices && !S.rec); $('.vs').classList.toggle('on', S.pan); $('.vs span').textContent = t('voices'); show('.in', demo || !S.pan);
      show('.menu', o.menu); show('.cl', o.close); show('.op', S.hass?.user?.is_admin && o.fs);
      [['.cl', 'close'], ['.op', 'set'], ['.menu', 'menu']].forEach(([q, k]) => { $(q).title = t(k); $(q).setAttribute('aria-label', t(k)); });
      $('.in input').placeholder = t('write'); $('.mic ha-icon').setAttribute('icon', phase === 'listen' ? 'mdi:stop' : phase ? 'mdi:close' : 'mdi:microphone');
      let h = msgs.map(m => `<div class="m ${m.r}"><div class="b">${m.v ? '<ha-icon icon="mdi:microphone"></ha-icon> ' : ''}${fmt(m.t)}</div>${m.r === 'e' ? '' : `<s>${m.h}</s>`}</div>`).join('');
      const last = msgs[msgs.length - 1];
      if (!phase && last?.r === 'a' && /(confermi|do you confirm)\?$/i.test(last.t)) h += `<div class="yn"><button class="y" data-a="q" data-q="${t('yes')}">${t('yes')}</button><button class="n" data-a="q" data-q="${t('no')}">${t('no')}</button></div>`;
      const need = !demo && shared() && !S.who, chips = need ? `<div class="sg">${people().concat(t('guest')).map(n => `<button class="pp" data-a="who" data-n="${esc(n)}">${esc(n)}</button>`).join('')}</div>` : '';
      const hello = !demo && shared() ? (S.who === t('guest') ? '' : S.who) : (S.hass?.user?.name || '').split(' ')[0];
      if (need && S.pend && !S.part) h += `<div class="wq"><b>${t('who')}</b>${chips}</div>`;
      if (!msgs.length) h = `<div class="em"><div class="orb big"><i></i><ha-icon icon="mdi:creation"></ha-icon></div><b>${t('hello')}${hello ? ' ' + esc(hello) : ''}!</b><span>${need ? t('who') : t('sub')}</span>${chips || `<div class="sg">${t('sugg').map(q => `<button data-a="q" data-q="${esc(q)}">${esc(q)}</button>`).join('')}</div>`}</div>`;
      if (S.part && !demo) h += `<div class="m a pz"><div class="b">${fmt(S.part)}</div></div>`;
      else if (phase === 'think') h += '<div class="m a"><div class="b dt"><i></i><i></i><i></i></div></div>';
      if (S.pan && !demo) h = voicesPage();
      const ls = $('.ls'); if (this._h !== h) { this._h = h; ls.innerHTML = h; const down = () => { ls.scrollTop = S.pan ? 0 : ls.scrollHeight; }; down(); requestAnimationFrame(down); setTimeout(down, 350); }
    }
  }
  customElements.define('casa-ai-chat', Chat);

  /* ---------------------------------------------------------------- full screen */
  let dlg = null;
  const closeDlg = back => {
    if (!dlg) return; const d = dlg; dlg = null; stopAll(); d.remove(); document.body.style.overflow = '';
    if (!back && history.state?.casaAi) history.back();
  };
  window.addEventListener('popstate', () => closeDlg(true));
  window.addEventListener('keydown', e => { if (e.key === 'Escape' && dlg) closeDlg(); });
  const openDlg = opts => {
    if (dlg) return; unlock(); buzz();
    dlg = document.createElement('div'); dlg.className = 'casa-ai-dialog'; dlg.setAttribute('role', 'dialog');
    dlg.style.cssText = 'position:fixed;inset:0;z-index:9999;background:#0b0a14;padding-top:env(safe-area-inset-top)';
    const c = document.createElement('casa-ai-chat'); c.opts = {...opts, fs: true, close: () => closeDlg()};
    c.style.setProperty('--sb', 'env(safe-area-inset-bottom)'); dlg.append(c); document.body.append(dlg); document.body.style.overflow = 'hidden';
    const fit = () => { if (!dlg) return; const v = window.visualViewport; dlg.style.height = v ? v.height + 'px' : ''; };   // keyboard open: the bar stays visible
    window.visualViewport?.addEventListener('resize', fit); fit();
    history.pushState({casaAi: 1}, '');
  };

  /* ---------------------------------------------------------------- card */
  class Card extends HTMLElement {
    static getStubConfig() { return {mode: 'mini'}; }
    static getConfigForm() {
      return {
        schema: [
          {name: 'mode', selector: {select: {mode: 'list', options: [{value: 'mini', label: t('mini')}, {value: 'full', label: t('full')}]}}},
          {name: 'name', selector: {text: {}}}, {name: 'height', selector: {number: {min: 300, max: 1200, step: 10, mode: 'box'}}}, {name: 'demo', selector: {boolean: {}}},
        ],
        computeLabel: s => t(s.name) || s.name,
      };
    }
    setConfig(c) { this._c = c || {}; if (this.shadowRoot) this.build(); }
    set hass(h) { setHass(h); if (this.isConnected && !this.shadowRoot?.firstChild) this.build(); }
    connectedCallback() { S.els.add(this); this.build(); }
    disconnectedCallback() { S.els.delete(this); }
    getCardSize() { return this._c?.mode === 'full' ? 9 : 2; }
    getGridOptions() { return this._c?.mode === 'full' ? {columns: 12, min_columns: 6} : {columns: 6, rows: 'auto', min_columns: 3}; }
    get demo() { return this._c.demo ? (Array.isArray(this._c.demo) ? this._c.demo : [{r: 'u', t: t('sugg')[0], h: '20:15'}, {r: 'a', t: S.hass?.language?.startsWith('it') ? 'È accesa solo la luce della cucina, al 60%.' : 'Only the kitchen light is on, at 60%.', h: '20:15'}]) : null; }
    build() {
      if (!this._c) return;
      const r = this.shadowRoot || this.attachShadow({mode: 'open'});
      if (this._c.mode === 'full') {
        r.innerHTML = `<style>:host{display:block}casa-ai-chat{display:block;height:${Math.max(300, +this._c.height || 560)}px}</style><casa-ai-chat></casa-ai-chat>`;
        r.querySelector('casa-ai-chat').opts = {name: this._c.name, demo: this.demo};
        return;
      }
      r.innerHTML = `<style>${CSS} :host{height:100%}</style><button class="box tile"><div class="orb"><i></i><ha-icon icon="mdi:creation"></ha-icon></div><div class="tt"><b></b><span class="st"></span></div><ha-icon class="go" icon="mdi:microphone"></ha-icon></button>`;
      r.querySelector('button').addEventListener('click', () => openDlg({name: this._c.name, demo: this.demo}));
      this.refresh();
    }
    refresh() {
      const b = this.shadowRoot?.querySelector('.tt b'); if (!b) return;
      b.textContent = this._c.name || S.info?.name || 'Casa AI';
      this.shadowRoot.querySelector('.box').dataset.p = S.phase;
      this.shadowRoot.querySelector('.st').textContent = S.phase ? t(S.phase) : S.infoErr === 'off' && !this._c.demo ? t('off') : t('tap');
    }
    partial() {}
  }
  customElements.define('casa-ai-card', Card);

  /* ---------------------------------------------------------------- sidebar panel */
  class Panel extends HTMLElement {
    set hass(h) { setHass(h); }
    set narrow(n) { this._n = n; this.upd(); }
    connectedCallback() {
      if (!this.firstChild) {
        this.style.cssText = 'display:block;height:100vh;height:100dvh;background:#0b0a14;padding-top:env(safe-area-inset-top);box-sizing:border-box';
        const c = document.createElement('casa-ai-chat'); c.style.setProperty('--sb', 'env(safe-area-inset-bottom)'); this.append(c);
      }
      this.upd();
    }
    disconnectedCallback() { stopAll(); }
    upd() { if (this.firstChild) this.firstChild.opts = {fs: true, menu: this._n}; }
  }
  customElements.define('casa-ai-panel', Panel);

  (window.customCards = window.customCards || []).push({type: 'casa-ai-card', name: 'Casa AI', preview: true, documentationURL: 'https://github.com/Gapman1980/ha-casa-ai',
    description: navigator.language?.startsWith('it') ? 'Parla e scrivi con la tua casa' : 'Talk and chat with your home'});
})();
