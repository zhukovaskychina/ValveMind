/* ValveMind demo UI — static prototype with sample extraction data */

(() => {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const narrowSidebar = () => window.matchMedia('(max-width: 900px)').matches;

  /* ------------------------------------------------------------------ data */

  const SAMPLE = {
    meta: {
      drawing_no: 'GV-2026-0182',
      title: '闸阀装配图',
      project: 'PN16 DN150 闸阀',
      revision: 'B',
      date: '2026-12-10',
      scale: '1:5',
      sheet: '1/1'
    },
    valve: {
      type: 'gate',
      dn: 150,
      pn: 16,
      body_material: 'WCB',
      trim_material: '13Cr',
      gasket_material: '石墨',
      end_connection: 'RF 法兰',
      operator: '手轮',
      face_to_face_mm: 280,
      height_mm: 620,
      design_standard: 'GB/T 12234',
      test_standard: 'GB/T 13927'
    },
    bom: [
      { item: 1, part_no: 'GV-001', description: '阀体', material: 'WCB', qty: 1, remark: null },
      { item: 2, part_no: 'GV-002', description: '阀盖', material: 'WCB', qty: 1, remark: null },
      { item: 3, part_no: 'GV-003', description: '闸板', material: '13Cr', qty: 1, remark: null },
      { item: 4, part_no: 'GV-004', description: '阀杆', material: '2Cr13', qty: 1, remark: null },
      { item: 5, part_no: 'GV-005', description: '填料', material: '石墨', qty: 2, remark: null },
      { item: 6, part_no: 'GV-006', description: '垫片', material: '石墨', qty: 1, remark: null },
      { item: 7, part_no: 'GV-007', description: '螺栓', material: '8.8', qty: 8, remark: 'M16×60' },
      { item: 8, part_no: 'GV-008', description: '螺母', material: '8', qty: 8, remark: 'M16' },
      { item: 9, part_no: 'GV-009', description: '手轮', material: 'HT200', qty: 1, remark: null }
    ],
    dimensions: [
      { name: 'L', nominal_mm: 280, tolerance: '±2' },
      { name: 'H', nominal_mm: 620, tolerance: '±3' },
      { name: 'D', nominal_mm: 285, tolerance: '±1.5', prefix: 'Ø' },
      { name: 'D1', nominal_mm: 240, tolerance: '±1', prefix: 'Ø' }
    ],
    notes: [
      '未注公差按 GB/T 1804-m 执行。',
      '铸件不得有裂纹、缩孔、夹砂等缺陷。',
      '装配后按 GB/T 13927 进行壳体压力试验。',
      '非加工面涂灰色底漆，加工面涂防锈油。'
    ],
    checks: [
      { level: 'pass', title: '标题栏字段完整', detail: '图号、图名、材料、比例等标题栏字段齐全' },
      { level: 'pass', title: '图号与标题栏一致', detail: 'GV-2026-0182，全图无重复' },
      { level: 'pass', title: 'DN / PN 在有效范围', detail: 'DN 150 / PN 16' },
      { level: 'pass', title: 'BOM 零件号无重复', detail: '9 个零件号唯一' },
      { level: 'pass', title: 'BOM 数量均为正', detail: '最小 1，最大 8' },
      { level: 'pass', title: '尺寸数值均为正', detail: 'L / H / D / D1 共 4 项' },
      { level: 'warn', title: 'D1 缺少独立标注', detail: '螺栓孔中心圆由法兰规格推断，建议对照原图复核' },
      { level: 'warn', title: '填料规格未注明', detail: 'BOM 第 5 项数量为 2，技术要求未写填料规格' }
    ]
  };

  const VALVE_LABELS = {
    gate: '闸阀', ball: '球阀', globe: '截止阀', check: '止回阀', butterfly: '蝶阀'
  };

  const STEPS = ['读取标题栏', '提取 BOM 表格', '读取尺寸标注', '规则校验'];
  const SUGGESTIONS = ['这个阀门多大？', '阀体什么材质？', 'BOM 第 3 项是什么？', '列出尺寸标注'];

  /* ------------------------------------------------------------------ state */

  const ui = {
    sessions: [],
    activeId: null,
    seq: 0,
    query: '',
    panelTab: 'drawing',
    svgText: null,
    svgLoading: null,
    busy: false
  };

  const app = $('#app');
  const chat = $('#chat');
  const chatInner = $('#chat-inner');
  const panelBtn = $('#panel-btn');
  const menuBtn = $('#menu-btn');
  const promptEl = $('#prompt');
  const sendBtn = $('#send');

  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[ch]));

  const formatText = (text) => esc(text)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>');

  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const truncate = (text, max) => text.length > max ? `${text.slice(0, max - 1)}…` : text;

  const current = () => ui.sessions.find((s) => s.id === ui.activeId);

  function createSession() {
    const session = {
      id: ++ui.seq,
      title: '新分析',
      messages: [],
      extraction: null,
      drawing: null,
      listed: false,
      panelOpen: false
    };
    ui.sessions.unshift(session);
    ui.activeId = session.id;
    return session;
  }

  function sessionForUpload() {
    const session = current();
    if (session && session.messages.length === 0) return session;
    return createSession();
  }

  /* ------------------------------------------------------------------ theme */

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    const dark = theme === 'dark';
    $('#theme-label').textContent = dark ? '浅色模式' : '深色模式';
    const use = $('#theme-btn .theme-btn__icon use');
    if (use) use.setAttribute('href', dark ? '#i-sun' : '#i-moon');
  }

  function initTheme() {
    let saved = null;
    try { saved = localStorage.getItem('vm-theme'); } catch (_) { /* private mode */ }
    const theme = saved || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    applyTheme(theme);
  }

  function toggleTheme() {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    applyTheme(next);
    try { localStorage.setItem('vm-theme', next); } catch (_) { /* ignore */ }
  }

  /* ------------------------------------------------------------------ sidebar */

  function renderSidebar() {
    const wrap = $('#sessions');
    const query = ui.query.trim().toLowerCase();
    const list = ui.sessions.filter((s) => s.listed && (!query || s.title.toLowerCase().includes(query)));

    if (!list.length) {
      wrap.innerHTML = `<p class="sessions__empty">${query ? '没有匹配的图纸' : '还没有分析记录'}</p>`;
      return;
    }

    wrap.innerHTML = `<div class="sessions__group">
      <div class="sessions__label">今天</div>
      ${list.map((s) => `
        <button class="session" type="button" data-session="${s.id}" aria-current="${s.id === ui.activeId}">
          <svg class="icon" aria-hidden="true"><use href="#i-file"/></svg>
          <span>${esc(s.title)}</span>
        </button>`).join('')}
    </div>`;
  }

  /* ------------------------------------------------------------------ topbar */

  function renderTopbar() {
    const s = current();
    $('#session-title').textContent = s ? s.title : '新分析';
    promptEl.placeholder = s && s.extraction
      ? '问图纸里的参数，比如口径或材质'
      : '先上传一张图纸，或输入问题';
    $('#demo-pill').hidden = !(s && s.extraction);
    panelBtn.hidden = !(s && s.drawing);
    panelBtn.setAttribute('aria-expanded', app.dataset.panel === 'open' ? 'true' : 'false');
  }

  /* ------------------------------------------------------------------ chat */

  function renderChat() {
    const s = current();
    chatInner.innerHTML = '';

    if (!s || s.messages.length === 0) {
      chatInner.classList.add('chat__inner--empty');
      chatInner.appendChild($('#tpl-empty').content.cloneNode(true));
      bindDropzone();
      return;
    }

    chatInner.classList.remove('chat__inner--empty');
    s.messages.forEach((message) => chatInner.appendChild(renderMessage(message, s)));
  }

  function renderMessage(message, session) {
    const el = document.createElement('article');
    el.className = `msg msg--${message.role}`;

    if (message.role === 'user') {
      el.innerHTML = `<div class="msg__bubble">
        ${message.image ? `<button class="msg__thumb" type="button" data-action="open-drawing" aria-label="查看图纸">
          <img src="${esc(message.image)}" alt="上传的阀门图纸">
        </button>` : ''}
        <p>${formatText(message.text)}</p>
      </div>`;
      return el;
    }

    if (message.kind === 'extraction') {
      el.innerHTML = `${`<p>${formatText(message.text)}</p>`}${artifactHtml(session)}${suggestionsHtml()}`;
      return el;
    }

    const refs = message.refs && message.refs.length
      ? `<span class="grounding"><svg class="icon" aria-hidden="true"><use href="#i-database"/></svg>依据 ${message.refs.map(esc).join(' / ')}</span>`
      : '';
    el.innerHTML = `<p>${formatText(message.text)}</p>${refs}`;
    return el;
  }

  function artifactHtml(session) {
    const e = session.extraction;
    if (!e) return '';
    const v = e.valve;
    const warns = e.checks.filter((c) => c.level === 'warn');
    const passes = e.checks.length - warns.length;

    const keyvals = [
      ['图号', e.meta.drawing_no, true],
      ['图名', e.meta.title],
      ['项目', e.meta.project],
      ['版本', e.meta.revision],
      ['比例', e.meta.scale],
      ['日期', e.meta.date]
    ].map(([label, value, mono]) => `<div><dt>${label}</dt><dd${mono ? ' class="mono"' : ''}>${esc(value)}</dd></div>`).join('');

    const specs = [
      ['类型', VALVE_LABELS[v.type] || v.type],
      ['通径', `DN ${v.dn}`],
      ['压力', `PN ${v.pn}`],
      ['阀体材料', v.body_material],
      ['密封面', v.trim_material],
      ['垫片', v.gasket_material],
      ['连接形式', v.end_connection],
      ['操作方式', v.operator],
      ['端面距', `${v.face_to_face_mm} mm`],
      ['总高', `${v.height_mm} mm`],
      ['设计标准', v.design_standard],
      ['试验标准', v.test_standard]
    ].map(([label, value]) => `<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('');

    const rows = e.bom.map((row) => `<tr data-part="${row.item}">
      <td class="num">${row.item}</td>
      <td class="part">${esc(row.part_no)}</td>
      <td>${esc(row.description)}</td>
      <td>${esc(row.material || '—')}</td>
      <td class="qty">${row.qty}</td>
    </tr>`).join('');

    const dims = e.dimensions.map((d) => `<span class="dim-chip">
      <b>${esc(d.name)}</b><span>${esc(d.prefix || '')}${d.nominal_mm} ${esc(d.tolerance)} mm</span>
    </span>`).join('');

    const warnItems = warns.map((c) => `<li>
      <svg class="icon" aria-hidden="true"><use href="#i-alert"/></svg>
      <span>${esc(c.title)}：${esc(c.detail)}</span>
    </li>`).join('');

    return `<div class="artifact">
      <div class="artifact__head">
        <div class="artifact__title">抽取结果 <span class="badge">示例数据</span></div>
        <div class="artifact__tools">
          <button class="tool-btn" type="button" data-action="open-json" aria-label="查看 JSON" title="查看 JSON">
            <svg class="icon"><use href="#i-file"/></svg>
          </button>
          <button class="tool-btn" type="button" data-action="copy-json" aria-label="复制 JSON" title="复制 JSON">
            <svg class="icon"><use href="#i-copy"/></svg>
          </button>
        </div>
      </div>

      <dl class="keyvals">${keyvals}</dl>

      <section class="artifact__section">
        <div class="section__head"><h4>阀门参数</h4><span class="section__path">valve</span></div>
        <dl class="specs">${specs}</dl>
      </section>

      <section class="artifact__section">
        <div class="section__head"><h4>BOM</h4><span class="section__path">bom[${e.bom.length}]</span></div>
        <div class="table-wrap">
          <table class="bom">
            <thead><tr><th>序号</th><th>零件号</th><th>名称</th><th>材料</th><th class="qty">数量</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      </section>

      <section class="artifact__section">
        <div class="section__head"><h4>尺寸</h4><span class="section__path">dimensions[${e.dimensions.length}]</span></div>
        <div class="dims">${dims}</div>
      </section>

      <div class="artifact__foot">
        <span class="check-count">
          <svg class="icon" aria-hidden="true"><use href="#i-check"/></svg>
          ${passes} 项通过，<span class="warn">${warns.length} 条提示</span>
        </span>
        <button class="btn btn--ghost btn--sm" type="button" data-action="open-checks">查看校验</button>
        <ul class="warn-list">${warnItems}</ul>
      </div>
    </div>`;
  }

  function suggestionsHtml() {
    return `<div class="suggestions">${SUGGESTIONS.map((q) =>
      `<button class="chip" type="button" data-action="ask" data-q="${esc(q)}">${esc(q)}</button>`
    ).join('')}</div>`;
  }

  /* ------------------------------------------------------------------ panel */

  function renderPanel() {
    const s = current();
    const e = s && s.extraction;
    const drawing = s && s.drawing;

    if (!drawing) {
      $('#viewer').innerHTML = '';
      $('#json-code').innerHTML = '';
      $('#checks-list').innerHTML = '';
      return;
    }

    renderViewer(drawing);
    const isUpload = drawing.kind === 'upload';
    $('#open-full').href = drawing.url;
    $('#viewer-no').textContent = isUpload ? s.title : (e ? e.meta.drawing_no : (s.title || '图纸'));
    $('#viewer-sub').textContent = isUpload ? '示例抽取结果' : (e ? `${e.meta.title} ${e.meta.scale}` : '等待抽取');
    $('#viewer-hint').textContent = drawing.kind === 'sample'
      ? '悬停 BOM 行可定位图中零件，点击标注可在对话中定位'
      : '界面原型：上传预览，抽取结果为示例数据';

    const legend = $('#legend');
    if (drawing.kind === 'sample' && e) {
      legend.hidden = false;
      legend.innerHTML = `<div class="legend__title">图中标注</div>${e.bom.map((row) => `
        <button class="legend__item" type="button" data-legend-part="${row.item}">
          <i>${row.item}</i><span>${esc(row.description)}</span><em>${esc(row.part_no)}</em>
        </button>`).join('')}`;
    } else {
      legend.hidden = true;
      legend.innerHTML = '';
    }

    if (e) {
      $('#json-code').innerHTML = highlightJson(toJson(e));
      $('#checks-list').innerHTML = checksHtml(e);
      const warnCount = e.checks.filter((c) => c.level === 'warn').length;
      $('#check-count').textContent = warnCount;
      $('#check-count').hidden = warnCount === 0;
      $('#panel-summary').textContent = `${isUpload ? '示例结果 / ' : ''}字段 12 / BOM ${e.bom.length} / 尺寸 ${e.dimensions.length}`;
    } else {
      $('#json-code').textContent = '';
      $('#checks-list').innerHTML = '<li class="check-row"><div class="check-row__body">抽取完成后显示校验结果。</div></li>';
      $('#check-count').hidden = true;
      $('#panel-summary').textContent = '等待抽取';
    }

    applyPanelTab();
  }

  async function renderViewer(drawing) {
    const viewer = $('#viewer');
    viewer.classList.remove('is-focused');
    viewer.innerHTML = '';

    if (drawing.kind === 'upload') {
      viewer.innerHTML = `<img src="${esc(drawing.url)}" alt="上传的阀门图纸">`;
      return;
    }

    const svg = await loadSampleSvg();
    if (drawing !== (current() && current().drawing)) return;
    if (svg) {
      viewer.innerHTML = svg;
    } else {
      viewer.innerHTML = '<img src="sample-drawing.svg" alt="闸阀装配图 GV-2026-0182">';
    }
  }

  function loadSampleSvg() {
    if (ui.svgText) return Promise.resolve(ui.svgText);
    if (ui.svgLoading) return ui.svgLoading;
    ui.svgLoading = fetch('sample-drawing.svg')
      .then((res) => res.ok ? res.text() : null)
      .catch(() => null)
      .then((text) => { ui.svgText = text; return text; });
    return ui.svgLoading;
  }

  function checksHtml(e) {
    const order = { warn: 0, pass: 1 };
    return [...e.checks].sort((a, b) => order[a.level] - order[b.level]).map((c) => `
      <li class="check-row check-row--${c.level}">
        <span class="check-row__icon">
          <svg class="icon" aria-hidden="true"><use href="#i-${c.level === 'warn' ? 'alert' : 'check'}"/></svg>
        </span>
        <div class="check-row__body">
          <div class="check-row__title">${esc(c.title)}</div>
          <div class="check-row__detail">${esc(c.detail)}</div>
        </div>
      </li>`).join('');
  }

  function toJson(e) {
    return {
      drawing_no: e.meta.drawing_no,
      title: e.meta.title,
      project: e.meta.project,
      revision: e.meta.revision,
      date: e.meta.date,
      scale: e.meta.scale,
      sheet: e.meta.sheet,
      valve: {
        type: e.valve.type,
        dn: e.valve.dn,
        pn: e.valve.pn,
        body_material: e.valve.body_material,
        trim_material: e.valve.trim_material,
        gasket_material: e.valve.gasket_material,
        end_connection: 'RF',
        operator: 'handwheel',
        face_to_face_mm: e.valve.face_to_face_mm,
        height_mm: e.valve.height_mm,
        design_standard: e.valve.design_standard,
        test_standard: e.valve.test_standard
      },
      bom: e.bom,
      dimensions: e.dimensions.map(({ name, nominal_mm, tolerance }) => ({ name, nominal_mm, tolerance })),
      notes: e.notes
    };
  }

  function highlightJson(data) {
    const json = JSON.stringify(data, null, 2);
    const re = /("(?:\\u[a-fA-F0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d+)?(?:[eE][+\-]?\d+)?)/g;
    let out = '';
    let last = 0;
    let match;
    while ((match = re.exec(json)) !== null) {
      out += esc(json.slice(last, match.index));
      let cls = 'num';
      if (match[0].startsWith('"')) cls = /:$/.test(match[0]) ? 'key' : 'str';
      else if (/true|false/.test(match[0])) cls = 'bool';
      else if (/null/.test(match[0])) cls = 'null';
      out += `<span class="j-${cls}">${esc(match[0])}</span>`;
      last = match.index + match[0].length;
    }
    return out + esc(json.slice(last));
  }

  /* ------------------------------------------------------------------ panel state */

  function applyPanelTab() {
    $$('.tab').forEach((tab) => {
      const on = tab.dataset.tab === ui.panelTab;
      tab.setAttribute('aria-selected', String(on));
      tab.tabIndex = on ? 0 : -1;
    });
    $$('.tabpane').forEach((pane) => {
      pane.hidden = pane.id !== `pane-${ui.panelTab}`;
    });
  }

  function setPanelTab(tab, focus = false) {
    ui.panelTab = tab;
    applyPanelTab();
    if (focus) {
      const el = $(`.tab[data-tab="${tab}"]`);
      if (el) el.focus();
    }
  }

  function syncPanelState() {
    const s = current();
    const open = Boolean(s && s.drawing && s.panelOpen);
    app.dataset.panel = open ? 'open' : 'closed';
    panelBtn.setAttribute('aria-expanded', String(open));
  }

  function openPanel(tab = 'drawing') {
    const s = current();
    if (!s || !s.drawing) return;
    s.panelOpen = true;
    app.dataset.panel = 'open';
    panelBtn.setAttribute('aria-expanded', 'true');
    setPanelTab(tab);
    closeSidebar();
  }

  function closePanel() {
    const s = current();
    if (s) s.panelOpen = false;
    const hadFocus = $('#panel').contains(document.activeElement);
    app.dataset.panel = 'closed';
    panelBtn.setAttribute('aria-expanded', 'false');
    if (hadFocus) panelBtn.focus();
  }

  function closeSidebar() {
    app.dataset.sidebar = 'closed';
    menuBtn.setAttribute('aria-expanded', 'false');
  }

  function openLightbox() {
    const s = current();
    if (!s || !s.drawing) return;
    $('#lightbox-body').innerHTML = `<img class="lightbox__sheet" src="${esc(s.drawing.url)}" alt="图纸大图">`;
    $('#lightbox-title').textContent = s.drawing.kind === 'upload'
      ? s.title
      : (s.extraction ? `${s.extraction.meta.drawing_no} ${s.extraction.meta.title}` : s.title);
    $('#lightbox').hidden = false;
    $('#lightbox-close').focus();
  }

  function closeLightbox() {
    $('#lightbox').hidden = true;
    $('#lightbox-body').innerHTML = '';
    const trigger = $('.viewer__actions [data-action="open-lightbox"]');
    if (trigger) trigger.focus();
  }

  /* ------------------------------------------------------------------ rendering */

  function renderAll() {
    renderSidebar();
    renderTopbar();
    renderChat();
    renderPanel();
    syncPanelState();
  }

  function scrollChat(smooth = true) {
    requestAnimationFrame(() => {
      chat.scrollTo({ top: chat.scrollHeight, behavior: smooth && !reduceMotion ? 'smooth' : 'auto' });
    });
  }

  function scrollToExtraction() {
    const messages = chatInner.querySelectorAll('.msg--assistant');
    const last = messages[messages.length - 1];
    if (!last) { scrollChat(); return; }
    requestAnimationFrame(() => {
      last.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
    });
  }

  /* ------------------------------------------------------------------ extraction flow */

  async function handleFile(file) {
    if (ui.busy) { toast('正在读取上一张图纸，请稍候'); return; }
    if (!file.type.startsWith('image/')) { toast('请上传 PNG 或 JPG 图片'); return; }
    if (file.size > 10 * 1024 * 1024) { toast('文件超过 10 MB'); return; }

    const session = sessionForUpload();
    const url = URL.createObjectURL(file);
    const base = file.name.replace(/\.[^.]+$/, '') || '未命名图纸';

    session.drawing = { kind: 'upload', url, name: file.name };
    session.title = truncate(base, 30);
    session.listed = true;
    session.panelOpen = false;
    session.messages.push({
      role: 'user',
      text: '请抽取这张图纸的标题栏、BOM 和尺寸。',
      image: url
    });

    renderAll();
    scrollChat();
    await runExtraction(session, true);
  }

  async function useSample() {
    if (ui.busy) { toast('正在读取上一张图纸，请稍候'); return; }

    const session = sessionForUpload();
    session.drawing = { kind: 'sample', url: 'sample-drawing.svg', name: 'GV-2026-0182 闸阀装配图' };
    session.title = '闸阀装配图 GV-2026-0182';
    session.listed = true;
    session.panelOpen = false;
    session.messages.push({
      role: 'user',
      text: '请抽取这张图纸的标题栏、BOM 和尺寸。',
      image: 'sample-drawing.svg'
    });

    closeSidebar();
    renderAll();
    scrollChat();
    await runExtraction(session, false);
  }

  async function runExtraction(session, isUpload) {
    ui.busy = true;
    showWorking();

    for (let i = 0; i < STEPS.length; i += 1) {
      updateWorking(i);
      await wait(reduceMotion ? 50 : 380);
    }
    updateWorking(STEPS.length);
    await wait(reduceMotion ? 50 : 220);

    session.extraction = JSON.parse(JSON.stringify(SAMPLE));
    session.messages.push({
      role: 'assistant',
      kind: 'extraction',
      text: isUpload
        ? '已收到图纸。当前是界面原型，下面用示例数据展示抽取结果如何呈现；接入模型后会替换为真实字段。'
        : '已读取图纸 **GV-2026-0182**。阀门参数 12 项全部命中，识别到 9 行 BOM 和 4 项尺寸，规则校验有 2 条提示。'
    });
    session.panelOpen = true;
    ui.busy = false;

    if (session.id === ui.activeId) {
      renderAll();
      openPanel('drawing');
      scrollToExtraction();
      if (!reduceMotion) setTimeout(scrollToExtraction, 300);
    }
  }

  function showWorking() {
    removeWorking();
    const el = document.createElement('div');
    el.className = 'working';
    el.id = 'working';
    el.innerHTML = `<div class="spinner" aria-hidden="true"></div>
      <div class="working__steps">${STEPS.map((step) =>
        `<div class="working__step"><i class="dot"></i><span>${step}</span></div>`
      ).join('')}</div>`;
    chatInner.appendChild(el);
    scrollChat(false);
  }

  function updateWorking(index) {
    const el = $('#working');
    if (!el) return;
    $$('.working__step', el).forEach((row, i) => {
      row.className = `working__step${i < index ? ' is-done' : i === index ? ' is-active' : ''}`;
      if (i < index && !row.querySelector('.tick')) {
        const marker = row.querySelector('.dot');
        if (marker) {
          marker.outerHTML = '<svg class="tick" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6L9 17l-5-5" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
        }
      }
    });
    scrollChat(false);
  }

  function removeWorking() {
    const el = $('#working');
    if (el) el.remove();
  }

  /* ------------------------------------------------------------------ Q&A */

  async function ask(text) {
    const q = String(text || '').trim();
    const session = current();
    if (!q) return;

    if (!session || !session.extraction) {
      toast('先上传一张图纸，或使用示例图纸');
      return;
    }

    session.messages.push({ role: 'user', text: q });
    renderChat();
    scrollChat();

    showThinking();
    await wait(reduceMotion ? 60 : 460);
    removeThinking();

    const answer = answerFor(q, session.extraction);
    session.messages.push({ role: 'assistant', text: answer.text, refs: answer.refs });

    if (session.id === ui.activeId) {
      renderChat();
      scrollChat();
    }
  }

  function showThinking() {
    removeThinking();
    const el = document.createElement('div');
    el.className = 'working';
    el.id = 'thinking';
    el.innerHTML = '<div class="spinner" aria-hidden="true"></div><span>正在查找图纸字段…</span>';
    chatInner.appendChild(el);
    scrollChat(false);
  }

  function removeThinking() {
    const el = $('#thinking');
    if (el) el.remove();
  }

  function answerFor(question, e) {
    const text = question.toLowerCase();
    const v = e.valve;
    const bom = e.bom;

    const bomMatch = text.match(/第\s*(\d+)\s*(?:项|行|个)/) || text.match(/第\s*([一二三四五六七八九])\s*项/);
    if (bomMatch) {
      const digits = { 一: 1, 二: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9 };
      const index = Number(bomMatch[1]) || digits[bomMatch[1]];
      const row = bom.find((item) => item.item === index);
      if (row) {
        return {
          text: `BOM 第 ${index} 项是 **${row.description}**（${row.part_no}），材料 ${row.material || '未注明'}，数量 ${row.qty}。`,
          refs: [`bom[${index - 1}]`]
        };
      }
      return { text: `BOM 只有 ${bom.length} 行，没有第 ${index} 项。`, refs: ['bom[]'] };
    }

    if (/材质|材料|material/i.test(question)) {
      return {
        text: `阀体材料为 **${v.body_material}**，密封面 ${v.trim_material}，垫片与填料为${v.gasket_material}；阀杆 2Cr13 见 BOM 第 4 项。`,
        refs: ['valve.body_material', 'valve.trim_material']
      };
    }

    if (/压力|pn|pressure/i.test(question)) {
      return {
        text: `压力等级为 **PN ${v.pn}**，对应公称压力 1.6 MPa；设计标准 ${v.design_standard}。`,
        refs: ['valve.pn']
      };
    }

    if (/多大|口径|通径|dn|diameter/i.test(question)) {
      return {
        text: `通径 **DN ${v.dn}**，压力等级 PN ${v.pn}，端面到端面长度 ${v.face_to_face_mm} mm。`,
        refs: ['valve.dn', 'valve.pn', 'valve.face_to_face_mm']
      };
    }

    if (/尺寸|长度|总高|公差|dimension/i.test(question)) {
      const list = e.dimensions.map((d) => `${d.name} ${d.prefix || ''}${d.nominal_mm} ${d.tolerance} mm`).join('；');
      return { text: `图纸标注了 4 项尺寸：${list}。`, refs: ['dimensions[]'] };
    }

    if (/螺栓|法兰|连接|flange/i.test(question)) {
      const bolts = bom.find((item) => item.description === '螺栓');
      return {
        text: `两端为 **RF 法兰**；BOM 第 7、8 项为 ${bolts ? bolts.qty : 8} 组 M16×60 螺栓与 M16 螺母。`,
        refs: ['valve.end_connection', 'bom[6]']
      };
    }

    if (/标准|gb/i.test(question)) {
      return {
        text: `设计标准 **${v.design_standard}**，压力试验标准 ${v.test_standard}。`,
        refs: ['valve.design_standard', 'valve.test_standard']
      };
    }

    if (/校验|检查|问题|风险|警告/i.test(question)) {
      const warns = e.checks.filter((c) => c.level === 'warn');
      return {
        text: `共 ${e.checks.length} 项校验，${e.checks.length - warns.length} 项通过，${warns.length} 条提示：${warns.map((w) => w.title).join('；')}。`,
        refs: ['checks[]']
      };
    }

    if (/几个|多少.*(零件|行)|bom.*(几|行)/i.test(question)) {
      return {
        text: `BOM 共 **${bom.length} 行**，包含阀体、阀盖、闸板、阀杆、填料、垫片、螺栓、螺母和手轮。`,
        refs: ['bom[]']
      };
    }

    if (/bom|零件|物料/i.test(question)) {
      return {
        text: `BOM 共 ${bom.length} 行，零件号从 GV-001 到 GV-009。可以问“BOM 第 3 项是什么”。`,
        refs: ['bom[]']
      };
    }

    return {
      text: '当前 demo 只支持基于已抽取字段的问题。可以问口径、压力、材质、BOM 某项或尺寸标注。',
      refs: []
    };
  }

  /* ------------------------------------------------------------------ interactions */

  function bindDropzone() {
    const zone = $('#dropzone');
    if (!zone) return;

    zone.addEventListener('click', (event) => {
      if (event.target.closest('button')) return;
      $('#file').click();
    });
    zone.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        $('#file').click();
      }
    });
    ['dragenter', 'dragover'].forEach((type) => {
      zone.addEventListener(type, (event) => {
        event.preventDefault();
        zone.classList.add('is-drag');
      });
    });
    ['dragleave', 'dragend'].forEach((type) => {
      zone.addEventListener(type, () => zone.classList.remove('is-drag'));
    });
    zone.addEventListener('drop', (event) => {
      event.preventDefault();
      event.stopPropagation();
      zone.classList.remove('is-drag');
      const file = event.dataTransfer.files[0];
      if (file) handleFile(file);
    });
  }

  function highlightPart(part, on) {
    const viewer = $('#viewer');
    if (!viewer) return;
    viewer.querySelectorAll('.callout').forEach((callout) => {
      callout.classList.toggle('is-active', on && callout.dataset.part === String(part));
    });
    viewer.classList.toggle('is-focused', on);
  }

  function flashBomRow(part) {
    const row = chatInner.querySelector(`tr[data-part="${part}"]`);
    if (!row) return;
    row.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });
    row.classList.add('is-flash');
    setTimeout(() => row.classList.remove('is-flash'), 1200);
  }

  function toast(message) {
    const wrap = $('#toasts');
    const el = document.createElement('div');
    el.className = 'toast';
    el.textContent = message;
    wrap.appendChild(el);
    requestAnimationFrame(() => el.classList.add('is-in'));
    setTimeout(() => {
      el.classList.remove('is-in');
      setTimeout(() => el.remove(), 250);
    }, 2200);
  }

  function copyJson() {
    const s = current();
    if (!s || !s.extraction) return;
    const text = JSON.stringify(toJson(s.extraction), null, 2);
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(() => toast('已复制 JSON')).catch(() => toast('复制失败，请手动选择'));
    } else {
      toast('当前浏览器不支持剪贴板');
    }
  }

  function exportJson() {
    const s = current();
    if (!s || !s.extraction) return;
    const data = toJson(s.extraction);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${data.drawing_no}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast('已导出 JSON');
  }

  function selectSession(id) {
    ui.activeId = id;
    const s = current();
    if (s && narrowSidebar()) s.panelOpen = false;
    closeSidebar();
    renderAll();
    scrollChat(false);
  }

  function newAnalysis() {
    const s = current();
    if (!s || s.messages.length > 0) createSession();
    closeSidebar();
    closePanel();
    renderAll();
    setTimeout(() => promptEl.focus(), 0);
  }

  /* ------------------------------------------------------------------ listeners */

  $('#composer').addEventListener('submit', (event) => {
    event.preventDefault();
    const text = promptEl.value;
    promptEl.value = '';
    resizePrompt();
    updateSendState();
    ask(text);
  });

  promptEl.addEventListener('input', () => {
    resizePrompt();
    updateSendState();
  });

  promptEl.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      $('.composer').requestSubmit();
    }
  });

  function resizePrompt() {
    promptEl.style.height = 'auto';
    promptEl.style.height = `${Math.min(promptEl.scrollHeight, 160)}px`;
  }

  function updateSendState() {
    sendBtn.disabled = promptEl.value.trim().length === 0;
  }

  $('#attach').addEventListener('click', () => $('#file').click());

  $('#file').addEventListener('change', (event) => {
    const file = event.target.files[0];
    event.target.value = '';
    if (file) handleFile(file);
  });

  document.addEventListener('dragover', (event) => event.preventDefault());
  document.addEventListener('drop', (event) => event.preventDefault());

  panelBtn.addEventListener('click', () => {
    if (app.dataset.panel === 'open') closePanel();
    else openPanel(ui.panelTab);
  });

  $('#panel-close').addEventListener('click', closePanel);

  $('#sidebar-close').addEventListener('click', () => {
    closeSidebar();
    menuBtn.focus();
  });

  menuBtn.addEventListener('click', () => {
    if (app.dataset.sidebar === 'open') {
      closeSidebar();
    } else {
      closePanel();
      app.dataset.sidebar = 'open';
      menuBtn.setAttribute('aria-expanded', 'true');
    }
  });

  $('#scrim').addEventListener('click', () => {
    closePanel();
    closeSidebar();
  });

  $('#theme-btn').addEventListener('click', toggleTheme);

  $('#search').addEventListener('input', (event) => {
    ui.query = event.target.value;
    renderSidebar();
  });

  $('#sessions').addEventListener('click', (event) => {
    const item = event.target.closest('[data-session]');
    if (item) selectSession(Number(item.dataset.session));
  });

  $('.tabs').addEventListener('click', (event) => {
    const tab = event.target.closest('.tab');
    if (tab) setPanelTab(tab.dataset.tab);
  });

  $('.tabs').addEventListener('keydown', (event) => {
    const keys = ['ArrowLeft', 'ArrowRight', 'Home', 'End'];
    if (!keys.includes(event.key)) return;
    event.preventDefault();
    const tabs = $$('.tab');
    const index = tabs.indexOf(document.activeElement);
    if (index < 0) return;
    let next = index;
    if (event.key === 'ArrowLeft') next = (index - 1 + tabs.length) % tabs.length;
    if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
    if (event.key === 'Home') next = 0;
    if (event.key === 'End') next = tabs.length - 1;
    setPanelTab(tabs[next].dataset.tab, true);
  });

  document.addEventListener('click', (event) => {
    const actionEl = event.target.closest('[data-action]');
    if (!actionEl) return;
    const action = actionEl.dataset.action;

    if (action === 'new') { event.preventDefault(); newAnalysis(); }
    if (action === 'pick') $('#file').click();
    if (action === 'sample') useSample();
    if (action === 'ask') ask(actionEl.dataset.q);
    if (action === 'copy-json') copyJson();
    if (action === 'export') exportJson();
    if (action === 'open-json') openPanel('json');
    if (action === 'open-checks') openPanel('checks');
    if (action === 'open-lightbox') openLightbox();
    if (action === 'close-lightbox') closeLightbox();
    if (action === 'open-drawing') {
      const s = current();
      if (s && s.drawing) openPanel('drawing');
    }
  });

  $('#viewer').addEventListener('mouseover', (event) => {
    const callout = event.target.closest('.callout');
    if (callout) highlightPart(callout.dataset.part, true);
  });

  $('#viewer').addEventListener('mouseout', (event) => {
    const callout = event.target.closest('.callout');
    if (callout && !callout.contains(event.relatedTarget)) highlightPart(callout.dataset.part, false);
  });

  $('#viewer').addEventListener('click', (event) => {
    const callout = event.target.closest('.callout');
    if (callout) {
      flashBomRow(callout.dataset.part);
      return;
    }
    openLightbox();
  });

  $('#legend').addEventListener('mouseover', (event) => {
    const item = event.target.closest('[data-legend-part]');
    if (item) highlightPart(item.dataset.legendPart, true);
  });

  $('#legend').addEventListener('mouseout', (event) => {
    const item = event.target.closest('[data-legend-part]');
    if (item && !item.contains(event.relatedTarget)) highlightPart(item.dataset.legendPart, false);
  });

  $('#legend').addEventListener('click', (event) => {
    const item = event.target.closest('[data-legend-part]');
    if (!item) return;
    flashBomRow(item.dataset.legendPart);
    highlightPart(item.dataset.legendPart, true);
    setTimeout(() => highlightPart(item.dataset.legendPart, false), 1600);
  });

  chatInner.addEventListener('mouseover', (event) => {
    const row = event.target.closest('tr[data-part]');
    if (row) highlightPart(row.dataset.part, true);
  });

  chatInner.addEventListener('mouseout', (event) => {
    const row = event.target.closest('tr[data-part]');
    if (row && !row.contains(event.relatedTarget)) highlightPart(row.dataset.part, false);
  });

  chatInner.addEventListener('click', (event) => {
    const row = event.target.closest('tr[data-part]');
    if (!row) return;
    if (app.dataset.panel !== 'open') openPanel('drawing');
    highlightPart(row.dataset.part, true);
    setTimeout(() => highlightPart(row.dataset.part, false), 1600);
  });

  window.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      if (!$('#lightbox').hidden) {
        closeLightbox();
        return;
      }
      closePanel();
      closeSidebar();
    }
  });

  window.addEventListener('resize', () => {
    if (!narrowSidebar()) closeSidebar();
  });

  /* ------------------------------------------------------------------ init */

  initTheme();
  createSession();
  renderAll();
  updateSendState();
})();
