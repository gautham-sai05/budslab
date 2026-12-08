/* BudsLab UI logic — polls the local daemon, drives verified controls only. */
(function () {
  const $ = s => document.querySelector(s);
  const CIRC = 2 * Math.PI * 52; // battery ring circumference

  // ---- experimental (honest gate): opcodes known but NOT verified on this unit
  const EXPERIMENTAL = [
    ['Custom EQ bands', '0x0418', 'Per-band gains; payload layout not confirmed.'],
    ['Game / low-latency', '0x0420', 'On/off not confirmed on this unit.'],
    ['Gesture remap', '0x0401', 'Write format pending a watched capture.'],
    ['Absolute volume', '0x0427', 'Value scale unknown.'],
    ['Bass engine', '0x041B', 'Needs a readback to set safely.'],
    ['Hi-res codec select', '0x041A', 'Codec-id enum unknown.'],
  ];
  function renderExperimental() {
    $('#exp-grid').innerHTML = EXPERIMENTAL.map(([n, op, d]) =>
      `<div class="exp-item"><h3>${n} <code>${op}</code></h3><p>${d}</p></div>`).join('');
  }

  function setStatus(state, text) {
    const s = $('#status'); s.dataset.state = state; $('#status-text').textContent = text;
    if (window.BudsScene) BudsScene.setConnected(state === 'connected');
  }

  function arc(id, pct) {
    const el = $(id); if (!el) return;
    if (pct == null) { el.style.strokeDashoffset = CIRC; return; }
    el.style.strokeDashoffset = CIRC * (1 - Math.max(0, Math.min(100, pct)) / 100);
    el.style.stroke = pct <= 15 ? 'var(--bad)' : pct <= 35 ? 'var(--warn)' : 'var(--accent)';
  }
  function batt(id, arcId, pct) {
    $(id).textContent = pct == null ? '–' : pct + '%'; arc(arcId, pct);
  }

  // ANC: the device returns a single state byte; map the known level/mode values.
  const ANC_VALUE_LABEL = { 0x01: ['off', null], 0x02: ['anc', null], 0x04: ['transparency', null],
    0x08: ['anc', 'high'], 0x10: ['anc', 'normal'], 0x20: ['anc', 'dynamic'] };
  function reflectAnc(v) {
    const [mode, level] = ANC_VALUE_LABEL[v] || [null, null];
    document.querySelectorAll('#anc-mode button').forEach(b =>
      b.setAttribute('aria-selected', b.dataset.mode === mode));
    document.querySelectorAll('#anc-level button').forEach(b =>
      b.setAttribute('aria-selected', b.dataset.level === level));
    $('#card-anc').classList.toggle('is-off', mode === 'off' || mode == null);
  }
  function reflectEq(m) {
    document.querySelectorAll('#eq-chips button').forEach(b =>
      b.setAttribute('aria-selected', +b.dataset.eq === m));
  }

  async function post(path, body) {
    try {
      const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body) });
      return await r.json();
    } catch (e) { return { error: String(e) }; }
  }

  async function refresh() {
    let st;
    try { st = await (await fetch('/api/state')).json(); }
    catch { setStatus('offline', 'Daemon unreachable'); return; }
    if (!st.connected) {
      setStatus('connecting', st.last_error ? 'Reaching earbuds…' : 'Connecting…');
    } else {
      setStatus('connected', 'Connected');
      $('#device-sub').textContent = st.firmware ? 'Firmware ' + st.firmware : 'OnePlus Buds 4';
      const b = st.battery || {};
      batt('#batt-l', '#batt-l-arc', b.left); batt('#batt-r', '#batt-r-arc', b.right);
      batt('#batt-c', '#batt-c-arc', b.case != null ? b.case : null);
      if (st.anc_value != null) reflectAnc(st.anc_value);
      if (st.eq_mode != null) reflectEq(st.eq_mode);
      $('#kv-fw').textContent = st.firmware || '—';
      $('#kv-zen').textContent = st.zenmode == null ? '—' : (st.zenmode ? 'On' : 'Off');
      $('#kv-mac').textContent = st.mac || '—';
    }
  }

  function wire() {
    document.querySelectorAll('#anc-mode button').forEach(b => b.onclick = async () => {
      await post('/api/anc', { mode: b.dataset.mode }); setTimeout(refresh, 400);
    });
    document.querySelectorAll('#anc-level button').forEach(b => b.onclick = async () => {
      await post('/api/anc', { level: b.dataset.level }); setTimeout(refresh, 400);
    });
    document.querySelectorAll('#eq-chips button').forEach(b => b.onclick = async () => {
      await post('/api/eq', { mode: +b.dataset.eq }); setTimeout(refresh, 400);
    });
    $('#find-btn').onclick = async () => {
      $('#find-btn').classList.add('ping'); setTimeout(() => $('#find-btn').classList.remove('ping'), 600);
      await post('/api/find', { on: true });
    };
    $('#exp-toggle').onclick = () => {
      const body = $('#exp-body'); body.hidden = !body.hidden;
    };
  }

  renderExperimental(); wire(); refresh(); setInterval(refresh, 4000);
})();
