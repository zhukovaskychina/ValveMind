(() => {
  'use strict';

  const D = window.VM_DATA;
  const API = () => window.VM_API || null;
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const state = {
    jobs: [],
    activeId: null,
    attachment: null,
    artifactOpen: false,
    artifactTab: 'drawing',
    filter: 'all',
    search: '',
    theme: 'light',
    dragDepth: 0,
    toastTimer: null,
    evidenceTrigger: null,
    view: 'chat',
    kbTab: 'standards',
    kbKind: 'all',
    kbQuery: '',
    kbDocs: [],
    kbChunks: [],
    kbSources: {},
    kbLoading: false,
    kbRemote: false,
    kbCases: [],
    kbCasesRemote: false,
    kbIncludeInternal: false,
    me: null,
    users: [],
    userLoading: false,
    userMode: 'create',
    userTarget: null,
    booted: false
  };

  const el = {
    sidebar: $('#sidebar'),
    sidebarClose: $('#sidebarClose'),
    menuBtn: $('#menuBtn'),
    scrim: $('#scrim'),
    newChatBtn: $('#newChatBtn'),
    knowledgeBtn: $('#knowledgeBtn'),
    kbCount: $('#kbCount'),
    jobSearch: $('#jobSearch'),
    jobLists: $('#jobLists'),
    crumbHome: $('#crumbHome'),
    crumbCurrent: $('#crumbCurrent'),
    reportBtn: $('#reportBtn'),
    workspace: $('#workspace'),
    chatpane: $('#chatpane'),
    chatScroll: $('#chatScroll'),
    thread: $('#thread'),
    emptyState: $('#emptyState'),
    startSample: $('#startSample'),
    openDemo: $('#openDemo'),
    askBoundary: $('#askBoundary'),
    composer: $('#composer'),
    input: $('#composerInput'),
    sendBtn: $('#sendBtn'),
    attachBtn: $('#attachBtn'),
    fileInput: $('#fileInput'),
    attachTray: $('#attachTray'),
    attachName: $('#attachName'),
    attachTag: $('#attachTag'),
    attachRemove: $('#attachRemove'),
    dropOverlay: $('#dropOverlay'),
    artifact: $('#artifact'),
    artifactTitle: $('#artifactTitle'),
    artifactJob: $('#artifactJob'),
    artifactBody: $('#artifactBody'),
    artifactScroll: $('#artifactScroll'),
    artifactClose: $('#artifactClose'),
    artifactExport: $('#artifactExport'),
    lightbox: $('#lightbox'),
    lightboxImg: $('#lightboxImg'),
    lightboxCap: $('#lightboxCap'),
    lightboxClose: $('#lightboxClose'),
    evidence: $('#evidenceDrawer'),
    evidenceBody: $('#evidenceBody'),
    evidenceFoot: $('#evidenceFoot'),
    evidenceClose: $('#evidenceClose'),
    evidenceKicker: $('#evidenceKicker'),
    evidenceMarkIcon: $('#evidenceMarkIcon'),
    knowledgePane: $('#knowledgePane'),
    kbBack: $('#kbBack'),
    kbIngest: $('#kbIngest'),
    kbSearch: $('#kbSearch'),
    kbBody: $('#kbBody'),
    kbStats: $('#kbStats'),
    kbStandardCount: $('#kbStandardCount'),
    kbCaseCount: $('#kbCaseCount'),
    kbTabStandards: $('#kbTabStandards'),
    kbTabCases: $('#kbTabCases'),
    kbMode: $('#kbMode'),
    kbInternal: $('#kbInternal'),
    kbIngestDialog: $('#kbIngestDialog'),
    kbIngestForm: $('#kbIngestForm'),
    kbFile: $('#kbFile'),
    kbKind: $('#kbKind'),
    kbDocId: $('#kbDocId'),
    kbTitle: $('#kbTitle'),
    kbStandard: $('#kbStandard'),
    kbVersion: $('#kbVersion'),
    kbEffective: $('#kbEffective'),
    kbSource: $('#kbSource'),
    kbSensitivity: $('#kbSensitivity'),
    kbLanguage: $('#kbLanguage'),
    kbTags: $('#kbTags'),
    kbFormError: $('#kbFormError'),
    kbSubmit: $('#kbSubmit'),
    kbCancel: $('#kbCancel'),
    kbCancelBtn: $('#kbCancelBtn'),
    appRoot: $('#appRoot'),
    authScreen: $('#authScreen'),
    loginForm: $('#loginForm'),
    loginUser: $('#loginUser'),
    loginPass: $('#loginPass'),
    loginError: $('#loginError'),
    loginSubmit: $('#loginSubmit'),
    logoutBtn: $('#logoutBtn'),
    userAvatar: $('#userAvatar'),
    userName: $('#userName'),
    userRole: $('#userRole'),
    usersBtn: $('#usersBtn'),
    userCount: $('#userCount'),
    userPane: $('#userPane'),
    usersBack: $('#usersBack'),
    userCreateBtn: $('#userCreateBtn'),
    userStats: $('#userStats'),
    userBody: $('#userBody'),
    userDialog: $('#userDialog'),
    userForm: $('#userForm'),
    userDialogKicker: $('#userDialogKicker'),
    userDialogTitle: $('#userDialogTitle'),
    userDialogLead: $('#userDialogLead'),
    userNameField: $('#userNameField'),
    userUsername: $('#userUsername'),
    userPassword: $('#userPassword'),
    userRoleField: $('#userRoleField'),
    userRoleSelect: $('#userRole'),
    userFormError: $('#userFormError'),
    userSubmit: $('#userSubmit'),
    userClose: $('#userClose'),
    userCancelBtn: $('#userCancelBtn'),
    toast: $('#toast'),
    live: $('#live'),
    modeInfo: $('#modeInfo'),
    modePill: $('#modePill')
  };

  const PLAN_STEPS = [
    { label: '转换图纸', sub: 'PDF → PNG 300 DPI', tool: 'convert_pdf' },
    { label: '抽取字段', sub: 'Mock 抽取 12 字段 / 9 零件', tool: 'extract_drawing' },
    { label: '规则校验', sub: '9 项确定性规则', tool: 'check_drawing' },
    { label: '工艺建议', sub: '12 道工序 + 缺失信息', tool: 'suggest_process' },
    { label: '参数化几何', sub: '2D 中截面 · 边界', tool: 'build_geometry' },
    { label: '网格与求解', sub: 'gmsh + OpenFOAM', tool: 'run_cfd' },
    { label: '汇总报告', sub: '指标 · 判定 · 追溯', tool: 'assemble_report' }
  ];

  const STAGE_BY_ID = id => D.STAGES.find(s => s.id === id) || { label: id, sub: '' };
  const TTR = {
    plan: ['计划', 'plan'],
    tool: ['工具', 'tool'],
    observation: ['观察', 'obs'],
    decision: ['决策', 'decision']
  };

  /* ---------------------------------- utils --------------------------------- */

  function esc(s) {
    return String(s ?? '').replace(/[&<>"']/g, c => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }

  function svg(name, cls = '') {
    return `<svg class="icon ${cls}" aria-hidden="true"><use href="#i-${name}"/></svg>`;
  }

  function uid() {
    return Math.random().toString(36).slice(2, 9);
  }

  function pad(n) {
    return String(n).padStart(2, '0');
  }

  function clone(value) {
    return JSON.parse(JSON.stringify(value));
  }

  function num(n, max = 2) {
    const v = Number(n);
    if (!Number.isFinite(v)) return '—';
    return v.toLocaleString('zh-CN', { maximumFractionDigits: max });
  }

  function round(n, d = 1) {
    const f = 10 ** d;
    return Math.round(n * f) / f;
  }

  function clamp(n, lo, hi) {
    return Math.min(hi, Math.max(lo, n));
  }

  function timeShort(ts) {
    if (!ts) return '';
    return new Date(ts).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
  }

  function dateTime(ts) {
    const d = new Date(ts);
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function iso(ts) {
    return new Date(ts).toISOString();
  }

  function duration(ms) {
    return `${(ms / 1000).toFixed(1)} s`;
  }

  function makeJobId() {
    const d = new Date();
    return `vm-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}-${uid().slice(0, 3)}`;
  }

  function toast(message) {
    clearTimeout(state.toastTimer);
    el.toast.textContent = message;
    el.toast.classList.add('is-show');
    state.toastTimer = setTimeout(() => el.toast.classList.remove('is-show'), 2600);
  }

  function announce(message) {
    el.live.textContent = '';
    setTimeout(() => { el.live.textContent = message; }, 30);
  }

  function downloadText(filename, text) {
    const blob = new Blob([text], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1200);
  }

  async function copyText(text, okMessage = '已复制') {
    try {
      await navigator.clipboard.writeText(text);
      toast(okMessage);
    } catch (err) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); toast(okMessage); }
      catch (e) { toast('复制失败，请手动选择'); }
      ta.remove();
    }
  }

  function nearBottom(container, margin = 120) {
    return container.scrollHeight - container.scrollTop - container.clientHeight < margin;
  }

  function activeJob() {
    return state.jobs.find(j => j.id === state.activeId) || null;
  }

  function findRun(job, runId) {
    return job?.runs.find(r => r.id === runId) || null;
  }

  function findMessage(job, msgId) {
    return job?.messages.find(m => m.id === msgId) || null;
  }

  const PROCESS_SOURCE_MAP = {
    'rule-r07': { field: 'heat', value: '正火 + 回火，硬度 ≤ 197 HB' },
    'rule-r09': { field: 'ndt', value: 'RT 20%（对接焊缝）' },
    'rule-r11': { field: 'ra', value: 'Ra 0.8 μm' }
  };

  function findKnowledge(id) {
    return state.kbSources[id] || D.KNOWLEDGE.find(k => k.id === id) || null;
  }

  function registerKnowledgeHits(hits) {
    const ids = [];
    for (const hit of hits || []) {
      if (!hit || !hit.text) continue;
      const id = hit.id || `${hit.doc_id}:${hit.chunk_id || hit.clause || ids.length}`;
      const src = {
        id,
        kind: hit.kind || 'standard',
        docId: hit.kind === 'rule' ? (hit.clause || hit.doc_id) : (hit.standard || hit.doc_id),
        title: hit.title || hit.doc_id,
        standard: hit.standard || hit.doc_id,
        version: hit.version || '',
        effective: hit.effective_date || '',
        status: hit.status || 'current',
        clause: hit.clause || '全文',
        page: hit.page,
        sensitivity: hit.sensitivity || 'public',
        excerpt: hit.text || hit.excerpt || '',
        context: hit.context || '',
        tags: hit.tags || [],
        demo: hit.source === 'demo'
      };
      const process = PROCESS_SOURCE_MAP[hit.doc_id];
      if (process) {
        src.processField = process.field;
        src.processValue = process.value;
      }
      state.kbSources[id] = src;
      ids.push(id);
    }
    return ids;
  }

  async function loadKnowledge({ quiet = true } = {}) {
    const api = API();
    if (!api) {
      state.kbRemote = false;
      renderKnowledge();
      return;
    }
    state.kbLoading = true;
    renderKnowledge();
    try {
      const includeInternal = state.kbIncludeInternal;
      const docs = await api.listKnowledgeDocs(includeInternal);
      const details = await Promise.all(
        docs.map(doc => api.getKnowledgeDoc(doc.doc_id).catch(() => null))
      );
      const sources = {};
      const chunks = [];
      docs.forEach((doc, index) => {
        const detail = details[index] || doc;
        const docChunks = detail.chunks || [];
        const list = docChunks.length
          ? docChunks
          : [{ id: 'doc', clause: '全文', page: null, excerpt: doc.context || '', text: doc.context || '' }];
        for (const chunk of list) {
          const id = `${doc.doc_id}:${chunk.id ?? chunk.clause}`;
          const src = {
            id,
            kind: doc.kind || 'standard',
            docId: doc.kind === 'rule'
              ? (chunk.clause && chunk.clause !== '全文' ? chunk.clause : doc.standard || doc.doc_id)
              : (doc.standard || doc.doc_id),
            title: doc.title,
            standard: doc.standard,
            version: doc.version,
            effective: doc.effective_date,
            status: doc.status || 'current',
            clause: chunk.clause || '全文',
            page: chunk.page,
            sensitivity: doc.sensitivity,
            excerpt: chunk.excerpt || chunk.text || '',
            context: doc.context || '',
            tags: doc.tags || [],
            demo: doc.source === 'demo'
          };
          const process = PROCESS_SOURCE_MAP[doc.doc_id];
          if (process) {
            src.processField = process.field;
            src.processValue = process.value;
          }
          sources[id] = src;
          chunks.push(src);
        }
      });
      state.kbDocs = docs;
      state.kbChunks = chunks;
      state.kbSources = { ...state.kbSources, ...sources };
      state.kbRemote = true;
      if (!quiet) toast(`知识库已加载 ${docs.length} 个文档`);
    } catch (err) {
      if (isAuthError(err)) {
        state.kbLoading = false;
        doLogout();
        return;
      }
      state.kbRemote = false;
      state.kbDocs = [];
      state.kbChunks = [];
      if (!quiet) toast(`知识库接口不可用：${err.message}`);
    }
    try {
      const { cases } = await api.listCases(!state.kbIncludeInternal);
      state.kbCases = (cases || []).map(caseView);
      state.kbCasesRemote = true;
    } catch (err) {
      if (isAuthError(err)) {
        state.kbLoading = false;
        doLogout();
        return;
      }
      state.kbCases = [];
      state.kbCasesRemote = false;
    }
    state.kbLoading = false;
    renderKnowledge();
  }

  function caseView(card) {
    const conditions = card.conditions || {};
    const metrics = card.metrics || {};
    const verdictState = card.verdict?.state;
    const feasible = verdictState === 'feasible' ? true : verdictState === 'infeasible' ? false : null;
    const label = verdictState === 'feasible' ? '水力可行'
      : verdictState === 'infeasible' ? '水力超限' : '不确定/未收敛';
    const dp = metrics.dp_kpa ?? metrics.deltaP;
    const vmax = metrics.max_velocity_m_s ?? metrics.vmax;
    return {
      id: card.case_id,
      kind: 'case',
      caseId: card.case_id,
      title: card.title,
      valve: `PN${card.pn ?? '—'} DN${card.dn ?? '—'} 阀`,
      material: card.material || '—',
      date: card.date || '',
      similarity: card.similarity ?? null,
      source: card.sensitivity === 'public' ? 'record' : 'internal',
      sensitivity: card.sensitivity || 'public',
      review: card.review === 'reviewed' ? 'confirmed' : 'pending',
      conditions: {
        fluid: conditions.fluid || 'water',
        temp: conditions.temperature_c ?? 20,
        opening: conditions.opening_pct ?? card.opening,
        inletVelocity: conditions.inlet_velocity_m_s,
        outletPressureKpa: conditions.outlet_pressure_kpa_abs
      },
      metrics: {
        deltaP: dp,
        kv: metrics.kv_100pct ?? metrics.kv,
        vmax,
        pmin: metrics.min_pressure_kpa_abs ?? metrics.pmin,
        sigma: metrics.cavitation_index ?? metrics.sigma
      },
      verdict: label,
      feasible,
      summary: `历史运行：ΔP ${num(dp, 2)} kPa，vmax ${num(vmax, 2)} m/s。数值只作参考。`,
      note: '历史运行记录，数值不参与当前判定。'
    };
  }

  function currentCases() {
    return state.kbCasesRemote ? state.kbCases : D.CASES;
  }

  function findCase(id) {
    return currentCases().find(c => c.id === id) || D.CASES.find(c => c.id === id) || null;
  }

  function anyRunningRun() {
    for (const job of state.jobs) {
      for (const run of job.runs) if (run.state === 'running') return run;
    }
    return null;
  }

  function activeRunningRun() {
    const job = activeJob();
    if (!job) return null;
    return job.runs.find(r => r.state === 'running') || null;
  }

  /* ---------------------------------- theme --------------------------------- */

  function initTheme() {
    let stored = null;
    try { stored = localStorage.getItem('vm-theme'); } catch (e) { /* ignore */ }
    const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    applyTheme(stored === 'dark' || stored === 'light' ? stored : (prefersDark ? 'dark' : 'light'), false);
  }

  function applyTheme(theme, persist = true) {
    state.theme = theme;
    document.documentElement.dataset.theme = theme;
    $$('.js-theme-icon use').forEach(use => use.setAttribute('href', theme === 'dark' ? '#i-sun' : '#i-moon'));
    $$('.js-theme-label').forEach(label => { label.textContent = theme === 'dark' ? '浅色模式' : '深色模式'; });
    $$('.js-theme').forEach(btn => btn.setAttribute('aria-label', theme === 'dark' ? '切换到浅色模式' : '切换到深色模式'));
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#212121' : '#ffffff');
    if (persist) {
      try { localStorage.setItem('vm-theme', theme); } catch (e) { /* ignore */ }
    }
  }

  function toggleTheme() {
    applyTheme(state.theme === 'dark' ? 'light' : 'dark');
  }

  /* -------------------------------- params/cfd ------------------------------- */

  function baseParams(job) {
    const ex = job?.report?.extraction || D.SAMPLE;
    const dn = parseInt(String(ex.valve.dn).replace(/\D/g, ''), 10) || 150;
    const pn = parseInt(String(ex.valve.pn).replace(/\D/g, ''), 10) || 16;
    return {
      dn,
      pn,
      fluid: 'water',
      temp: 20,
      flow: 180,
      outletPressure: 0.30,
      dpAllow: 50,
      vmaxAllow: 4.0,
      pMargin: 10,
      opening: 100,
      mesh: 'medium'
    };
  }

  function normalizeParams(job, params) {
    const base = baseParams(job);
    const p = { ...base, ...(params || {}) };
    p.dn = base.dn;
    p.pn = base.pn;
    p.fluid = D.FLUIDS[p.fluid] ? p.fluid : 'water';
    p.temp = clamp(Number(p.temp) || 20, -20, 350);
    p.flow = clamp(Number(p.flow) || 180, 0.1, 100000);
    p.outletPressure = clamp(Number(p.outletPressure) || 0.3, 0.01, 10);
    p.dpAllow = clamp(Number(p.dpAllow) || 50, 0.1, 5000);
    p.vmaxAllow = clamp(Number(p.vmaxAllow) || 4, 0.1, 100);
    p.pMargin = clamp(Number(p.pMargin) || 0, 0, 500);
    p.opening = clamp(Number(p.opening) || 100, 10, 100);
    p.mesh = D.MESH[p.mesh] ? p.mesh : 'medium';
    return p;
  }

  function apiParams(p) {
    const area = Math.PI * ((p.dn / 1000) ** 2) / 4;
    return {
      flow_m3h: p.flow,
      inlet_velocity_m_s: (p.flow / 3600) / area,
      outlet_pressure_mpa: p.outletPressure,
      outlet_pressure_kpa_abs: p.outletPressure * 1000 + 101.325,
      allowable_dp_kpa: p.dpAllow,
      max_velocity_m_s: p.vmaxAllow,
      min_pressure_margin_kpa: p.pMargin,
      opening_pct: p.opening,
      mesh_level: p.mesh,
      temperature_c: p.temp,
      dn: p.dn,
      pn: p.pn,
      roi: p.roi
    };
  }

  function buildAnalyzePayload(job) {
    const p = normalizeParams(job, baseParams(job));
    const area = Math.PI * ((p.dn / 1000) ** 2) / 4;
    const velocity = (p.flow / 3600) / area;
    const nominal = value => {
      const match = String(value || '').match(/[\d.]+/);
      return match ? Number(match[0]) : 1;
    };
    return {
      drawing_data: {
        drawing_no: D.SAMPLE.meta.drawingNo,
        title: D.SAMPLE.meta.title,
        valve: {
          type: 'gate', dn: p.dn, pn: p.pn, face_to_face_mm: 280,
          opening_pct: p.opening, body_material: 'WCB', trim_material: '13Cr',
          end_connection: 'RF', operator: 'handwheel'
        },
        bom: D.SAMPLE.bom.map(b => ({
          item: b.no, part_no: b.code, description: b.name,
          material: b.material, qty: b.qty
        })),
        dimensions: D.SAMPLE.dimensions.map(d => ({
          name: d.code, nominal_mm: nominal(d.value), tolerance: d.value
        })),
        notes: D.SAMPLE.notes.slice()
      },
      conditions: {
        fluid: 'water', temperature_c: p.temp, inlet_type: 'velocity',
        inlet_velocity_m_s: velocity,
        outlet_pressure_kpa_abs: p.outletPressure * 1000 + 101.325,
        allowable_dp_kpa: p.dpAllow, max_velocity_m_s: p.vmaxAllow,
        min_pressure_margin_kpa: p.pMargin,
        upstream_length_d: 5, downstream_length_d: 10, mesh_level: p.mesh
      },
      process: {}
    };
  }

  function mockCfd(params) {
    const p = params;
    const mesh = D.MESH[p.mesh] || D.MESH.medium;
    const area = Math.PI * ((p.dn / 1000) ** 2) / 4;
    const q = p.flow;
    const scale = q / 180;
    const x = clamp(p.opening / 100, 0.1, 1);
    const deltaP = round(4.2 * (1 + 18 * ((1 - x) ** 2)) * (scale ** 1.8), 1);
    const vmax = round(3.1 * (1 + 2.2 * ((1 - x) ** 1.5)) * (scale ** 0.9), 2);
    const kv = Math.round(q / Math.sqrt(Math.max(deltaP, 0.001) / 100));
    const inletV = round((q / 3600) / area, 2);
    const pminRel = -round(1.1 * ((vmax / 3.1) ** 2), 2);
    const pmin = round(p.outletPressure * 1000 + pminRel, 1);
    const sigma = round((pmin - 2.34) / (0.5 * 998 * vmax * vmax / 1000), 1);
    const pminLimit = round(2.34 + p.pMargin, 1);

    const checks = [
      {
        key: 'dp',
        ok: deltaP <= p.dpAllow,
        text: `ΔP ${num(deltaP, 1)} ${deltaP <= p.dpAllow ? '≤' : '>'} ${num(p.dpAllow, 1)} kPa`
      },
      {
        key: 'vmax',
        ok: vmax <= p.vmaxAllow,
        text: `vmax ${num(vmax, 2)} ${vmax <= p.vmaxAllow ? '≤' : '>'} ${num(p.vmaxAllow, 1)} m/s`
      },
      {
        key: 'pmin',
        ok: pmin >= pminLimit,
        text: `pmin ${num(pmin, 1)} ${pmin >= pminLimit ? '≥' : '<'} ${num(pminLimit, 1)} kPa`
      },
      {
        key: 'sigma',
        ok: sigma >= 1.5,
        text: `σ ${num(sigma, 1)} ${sigma >= 1.5 ? '≥' : '<'} 1.5`
      }
    ];
    const failures = [];
    if (deltaP > p.dpAllow) failures.push(`压降 ${num(deltaP, 1)} kPa 超过允许值 ${num(p.dpAllow, 1)} kPa`);
    if (vmax > p.vmaxAllow) failures.push(`最大流速 ${num(vmax, 2)} m/s 超过允许值 ${num(p.vmaxAllow, 1)} m/s`);
    if (pmin < pminLimit) failures.push(`最低压力 ${num(pmin, 1)} kPa 低于下限 ${num(pminLimit, 1)} kPa`);
    if (sigma < 1.5) failures.push(`汽蚀指数 σ ${num(sigma, 1)} 低于 1.5`);
    const feasible = failures.length === 0;

    return {
      status: 'ok',
      params: p,
      metrics: { deltaP, kv, vmax, pmin, sigma, inletV },
      limits: { dp: p.dpAllow, vmax: p.vmaxAllow, pmin: pminLimit, sigma: 1.5 },
      checks,
      verdict: {
        feasible,
        label: feasible ? '水力可行' : '水力不可行',
        failures
      },
      solver: {
        name: 'simpleFoam (OpenFOAM v2312)',
        turbulence: 'kOmegaSST',
        mesh: `${num(mesh.cells, 0)} cells · y+ ${mesh.yplus}`,
        iterations: mesh.iterations,
        residual: '8.4e-5',
        time: `${parseInt(mesh.cells / 4400, 10)} s (Mock)`,
        fluid: `${D.FLUIDS[p.fluid]?.label || '水'} ${num(p.temp, 0)}°C`,
        inlet: `${num(inletV, 2)} m/s`,
        outlet: `${num(p.outletPressure, 2)} MPa(G)`,
        opening: p.opening,
        meshLevel: mesh.label
      },
      images: {
        velocity: 'cfd-velocity.svg',
        pressure: 'cfd-pressure.svg',
        residuals: 'cfd-residuals.svg'
      },
      assumptions: D.ASSUMPTIONS.slice(),
      boundaries: D.BOUNDARIES.slice()
    };
  }

  function parseParams(text) {
    const p = {};
    let any = false;
    const set = (key, val) => { p[key] = val; any = true; };

    let m = text.match(/(\d{1,3})\s*%/);
    if (m) set('opening', clamp(parseInt(m[1], 10), 10, 100));
    m = text.match(/开度[^\d]{0,5}(\d{1,3})/);
    if (m) set('opening', clamp(parseInt(m[1], 10), 10, 100));
    if (/全开/.test(text)) set('opening', 100);
    m = text.match(/(\d+(?:\.\d+)?)\s*(?:m3\/h|m³\/h|方|立方)/i);
    if (m) set('flow', parseFloat(m[1]));
    m = text.match(/(\d+(?:\.\d+)?)\s*mpa/i);
    if (m) set('outletPressure', parseFloat(m[1]));
    m = text.match(/(?:压降|δp|Δp|dp)[^\d]{0,8}(\d+(?:\.\d+)?)/i);
    if (m) set('dpAllow', parseFloat(m[1]));
    m = text.match(/(?:最大流速|流速|vmax)[^\d]{0,8}(\d+(?:\.\d+)?)/i);
    if (m) set('vmaxAllow', parseFloat(m[1]));
    m = text.match(/(\d+(?:\.\d+)?)\s*°?\s*c/);
    if (m && Number(m[1]) >= -20 && Number(m[1]) <= 350) set('temp', parseFloat(m[1]));
    const fluidText = text.replace(/水力/g, '');
    if (/水/.test(fluidText)) set('fluid', 'water');
    else if (/空气/.test(text)) set('fluid', 'air');
    else if (/蒸汽/.test(text)) set('fluid', 'steam');
    else if (/油/.test(text)) set('fluid', 'oil');
    m = text.match(/(粗|中|细)\s*网格/);
    if (m) set('mesh', m[1] === '粗' ? 'coarse' : m[1] === '细' ? 'fine' : 'medium');
    m = text.match(/(\d+(?:\.\d+)?)\s*(?:kpa|千帕)/i);
    if (m && /压降|允许|δp|Δp/i.test(text)) set('dpAllow', parseFloat(m[1]));
    return { params: p, any };
  }

  function paramSentence(p) {
    const fluid = D.FLUIDS[p.fluid]?.label || '水';
    return `${fluid} ${num(p.temp, 0)}°C · ${num(p.flow, 1)} m³/h · 出口 ${num(p.outletPressure, 2)} MPa · ΔP ≤ ${num(p.dpAllow, 1)} kPa · 开度 ${num(p.opening, 0)}% · ${D.MESH[p.mesh]?.label || '中'}网格`;
  }

  /* ---------------------------------- jobs ---------------------------------- */

  function createJob({ demo = false, title = '新对话' } = {}) {
    const now = Date.now();
    const job = {
      id: demo ? 'vm-20261210-1402' : makeJobId(),
      title,
      createdAt: now,
      updatedAt: now,
      status: 'draft',
      demo,
      drawing: null,
      messages: [],
      report: null,
      params: null,
      runs: [],
      awaitingCfd: false,
      apiId: null,
      apiError: null
    };
    state.jobs.push(job);
    return job;
  }

  function sampleDrawing() {
    return {
      kind: 'sample',
      name: 'GV-2026-0182.pdf',
      size: 2411724,
      pages: 1,
      dpi: 300,
      preview: 'sample-drawing.svg',
      demo: true
    };
  }

  function drawingLabel(job) {
    if (!job?.drawing) return '未上传图纸';
    if (job.drawing.kind === 'sample') return `${D.SAMPLE.meta.drawingNo} · ${D.SAMPLE.meta.title}`;
    return job.drawing.name;
  }

  function provenanceLabel(job) {
    const pipeline = job?.report?.provenance?.pipeline;
    if (pipeline === 'openfoam') return '图纸抽取 · OpenFOAM 实算';
    if (pipeline === 'fake') return '图纸抽取 · OpenFOAM 合成演示';
    return 'Mock 抽取 · 本地演示';
  }

  function buildSkeleton(job, intakeRun) {
    return {
      extraction: clone(D.SAMPLE),
      checks: clone(D.CHECKS),
      process: {
        rows: clone(D.PROCESS),
        review: clone(D.PROCESS_REVIEW),
        missing: clone(D.MISSING)
      },
      cfd: { status: 'none' },
      drawing: job.drawing,
      params: null,
      trace: intakeRun ? intakeRun.trace.slice() : [],
      log: intakeRun ? intakeRun.log.slice() : [],
      createdAt: job.createdAt,
      duration: intakeRun ? (intakeRun.finishedAt - intakeRun.startedAt) : 0
    };
  }

  function checksCounts(job) {
    const checks = job?.report?.checks || [];
    return {
      total: checks.length,
      pass: checks.filter(c => c.severity === 'pass').length,
      warn: checks.filter(c => c.severity === 'warn').length,
      error: checks.filter(c => c.severity === 'error').length
    };
  }

  function processCounts(job) {
    const rows = job?.report?.process?.rows || [];
    return {
      total: rows.length,
      missing: rows.filter(r => r.status === 'missing').length,
      filled: rows.filter(r => r.status === 'filled').length,
      review: job?.report?.process?.review || { status: 'pending' }
    };
  }

  /* --------------------------------- sidebar -------------------------------- */

  function statusMeta(job) {
    const run = job.runs.find(r => r.state === 'running');
    if (job.status === 'reading') return { dot: 'running', text: '读取图纸…' };
    if (job.status === 'running') return { dot: 'running', text: `运行中 ${run ? run.progress : 0}%` };
    if (job.status === 'ready') return { dot: 'warn', text: '已读图 · 可提问' };
    if (job.status === 'done') return { dot: 'ok', text: job.demo ? '示例 · 已完成' : '分析完成' };
    if (job.status === 'cancelled') return { dot: 'muted', text: '已停止' };
    return { dot: 'muted', text: '新对话' };
  }

  function renderSidebar() {
    const q = state.search.trim().toLowerCase();
    const all = state.jobs.slice().sort((a, b) => b.updatedAt - a.updatedAt);
    const visible = all.filter(j => !q || j.title.toLowerCase().includes(q) || j.id.toLowerCase().includes(q));
    const today = visible.filter(j => !j.demo);
    const demos = visible.filter(j => j.demo);

    const group = (label, jobs, emptyText) => {
      let html = `<div class="jobgroup"><div class="jobgroup__label">${label}<span>${jobs.length ? jobs.length : ''}</span></div>`;
      if (!jobs.length) {
        html += `<div class="jobempty">${emptyText}</div>`;
      } else {
        for (const job of jobs) {
          const meta = statusMeta(job);
          html += `<button type="button" class="jobitem ${job.id === state.activeId ? 'is-active' : ''}" data-job-id="${job.id}">
            <span class="dot dot--${meta.dot} jobitem__dot" aria-hidden="true"></span>
            <span class="jobitem__body">
              <span class="jobitem__title">${esc(job.title)}</span>
              <span class="jobitem__meta"><span>${meta.text}</span><span class="jobitem__time">${timeShort(job.updatedAt)}</span></span>
            </span>
          </button>`;
        }
      }
      html += '</div>';
      return html;
    };

    el.jobLists.innerHTML =
      group('今天', today, q ? '没有匹配的对话' : '还没有对话。上传图纸，或使用示例对话。') +
      group('示例', demos, '');
  }

  /* -------------------------------- chat view ------------------------------- */

  function renderChat({ force = false } = {}) {
    const job = activeJob();
    const hasMessages = !!(job && job.messages.length);
    el.thread.hidden = !hasMessages;
    el.emptyState.hidden = hasMessages;
    const stick = force || nearBottom(el.chatScroll);
    if (hasMessages) {
      el.thread.innerHTML = job.messages.map(m => messageHTML(m, job)).join('');
    } else {
      el.thread.innerHTML = '';
    }
    refreshTopbar();
    refreshComposer();
    if (stick) {
      requestAnimationFrame(() => { el.chatScroll.scrollTop = el.chatScroll.scrollHeight; });
    }
  }

  function cite(id) {
    const src = findKnowledge(id);
    if (!src) return '';
    const label = src.kind === 'rule'
      ? src.docId
      : `${src.docId.replace(/-\d{4}$/, '')} §${src.clause}`;
    const cls = src.kind === 'rule' ? 'cite cite--rule' : 'cite';
    const aria = src.kind === 'rule' ? src.standard : `${src.standard} §${src.clause}`;
    return `<button type="button" class="${cls}" data-cite="${esc(id)}" aria-label="查看依据：${esc(aria)}">${esc(label)}</button>`;
  }

  function sourceBar(ids) {
    const chips = ids.map(cite).join('');
    if (!chips) return '';
    return `<div class="sourcebar"><span>依据</span>${chips}<span class="sourcebar__hint">点击查看条款与版本</span></div>`;
  }

  function caseCardHTML(c) {
    return `<article class="casecard ${c.feasible ? 'is-ok' : 'is-bad'}">
      <div class="casecard__top">
        <span class="srchip srchip--violet">历史案例</span>
        <span class="casecard__sim">相似度 ${Math.round(c.similarity * 100)}%</span>
      </div>
      <h3>${esc(c.title)}</h3>
      <div class="casecard__meta">${esc(c.material)} · ${num(c.conditions.flow, 0)} m³/h · 出口 ${num(c.conditions.outletPressure, 2)} MPa · 开度 ${num(c.conditions.opening, 0)}%</div>
      <div class="casecard__metrics">
        <span class="casecard__metric"><span>ΔP</span><b>${num(c.metrics.deltaP, 1)}</b><small>kPa</small></span>
        <span class="casecard__metric"><span>vmax</span><b>${num(c.metrics.vmax, 2)}</b><small>m/s</small></span>
        <span class="casecard__metric"><span>Kv</span><b>${num(c.metrics.kv, 0)}</b><small>m³/h</small></span>
        <span class="casecard__metric"><span>σ</span><b>${num(c.metrics.sigma, 1)}</b></span>
      </div>
      <div class="casecard__summary"><span class="chip ${c.feasible ? 'chip--good' : 'chip--bad'}">${esc(c.verdict)}</span>${esc(c.summary)}</div>
      <div class="casecard__foot">
        <span class="casecard__id">${esc(c.caseId)} · ${esc(c.date)}</span>
        <span class="casecard__actions">
          <button type="button" class="quick" data-act="case-open" data-case="${esc(c.id)}">查看案例</button>
          <button type="button" class="quick" data-act="case-prefill" data-case="${esc(c.id)}">用此工况预填</button>
        </span>
      </div>
      <p class="casecard__note">${esc(c.note)}</p>
    </article>`;
  }

  function caseBlockHTML(block) {
    const cards = (block.ids || []).map(findCase).filter(Boolean).map(caseCardHTML).join('');
    return cards ? `<div class="casegrid">${cards}</div>` : '';
  }

  function messageHTML(msg, job) {
    if (msg.role === 'user') {
      const att = msg.attachment ? `<button type="button" class="msgfile" data-act="zoom-drawing" title="放大图纸">${svg('file')}<div class="msgfile__body"><strong>${esc(msg.attachment.name)}</strong><span>${msg.attachment.kind === 'sample' ? '示例图纸' : 'PDF'} · ${msg.attachment.pages || 1} 页</span></div></button>` : '';
      const text = msg.text ? `<div class="msgbubble">${esc(msg.text)}</div>` : '';
      return `<div class="msgrow msgrow--user"><div class="msgmain"><div class="msguser">${att}${text}</div></div></div>`;
    }
    const text = msg.text ? `<div class="msgtext">${msg.text}</div>` : '';
    const blocks = (msg.blocks || []).map(b => blockHTML(b, job, msg)).join('');
    if (!text && !blocks) return '';
    return `<div class="msgrow"><div class="msgavatar">${svg('logo')}</div><div class="msgmain">${text}${blocks}</div></div>`;
  }

  function blockHTML(block, job, msg) {
    switch (block.type) {
      case 'typing': return '<div class="typing" aria-label="正在回复"><i></i><i></i><i></i></div>';
      case 'read': return runBlockHTML(findRun(job, block.runId), { reading: true });
      case 'extract': return extractBlockHTML(job);
      case 'plan': return planBlockHTML();
      case 'quick': return quickHTML(block.items || []);
      case 'toolform': return toolFormHTML(block, msg, job);
      case 'run': return runBlockHTML(findRun(job, block.runId));
      case 'result': return resultBlockHTML(job, block.runId);
      case 'approval': return approvalBlockHTML(block, msg);
      case 'table': return tableBlockHTML(block);
      case 'cases': return caseBlockHTML(block);
      case 'checklist': return checklistBlockHTML(block);
      case 'note': return `<div class="blockcard"><div class="blockbody"><div class="resnote">${svg('info')}<span>${block.text}</span></div></div></div>`;
      default: return '';
    }
  }

  function quickHTML(items) {
    if (!items.length) return '';
    return `<div class="quickrow">${items.map(item => {
      const cls = `quick${item.primary ? ' quick--primary' : ''}`;
      const icon = item.icon ? svg(item.icon) : '';
      if (item.cite) return `<button type="button" class="${cls}" data-cite="${esc(item.cite)}">${icon}${esc(item.label)}</button>`;
      if (item.q) return `<button type="button" class="${cls}" data-q="${esc(item.q)}">${icon}${esc(item.label)}</button>`;
      const opening = item.opening != null ? ` data-opening="${item.opening}"` : '';
      const msgId = item.msgId ? ` data-msg="${item.msgId}"` : '';
      return `<button type="button" class="${cls}" data-act="${esc(item.act || '')}"${opening}${msgId}>${icon}${esc(item.label)}</button>`;
    }).join('')}</div>`;
  }

  function quickBlock(items) {
    return { type: 'quick', items };
  }

  function tableBlockHTML(block) {
    const rows = (block.rows || []).map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('');
    return `<div class="blockcard">
      <div class="blockhead"><div class="blockhead__left"><strong>${esc(block.title)}</strong>${block.chip ? `<span class="chip ${block.chipClass || 'chip--soft'}">${esc(block.chip)}</span>` : ''}</div></div>
      <table class="table"><thead><tr>${(block.head || []).map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>
      ${block.note ? `<div class="blockfoot"><span class="help">${block.note}</span></div>` : ''}
    </div>`;
  }

  function checklistBlockHTML(block) {
    return `<div class="blockcard">
      <div class="blockhead"><div class="blockhead__left">${svg(block.icon || 'alert')}<strong>${esc(block.title)}</strong></div>${block.chip ? `<span class="chip chip--warn">${esc(block.chip)}</span>` : ''}</div>
      <div class="blockbody"><div class="checklist">${(block.items || []).map(item => `
        <div class="checkitem checkitem--${item.severity || 'warn'}">
          <span class="checkitem__icon">${svg(item.severity === 'pass' ? 'check' : 'alert')}</span>
          <div class="checkitem__body">
            <div class="checkitem__top"><strong>${esc(item.title)}</strong></div>
            <p>${esc(item.detail)}</p>
          </div>
        </div>`).join('')}</div></div>
    </div>`;
  }

  /* ------------------------------- extraction ------------------------------- */

  function extractBlockHTML(job) {
    const ex = job.report.extraction;
    const v = ex.valve;
    const meta = ex.meta;
    const warnings = job.report.checks.filter(c => c.severity === 'warn');
    return `<div class="blockcard">
      <div class="blockhead">
        <div class="blockhead__left">${svg('check-circle')}<strong>图纸已读取</strong><span class="chip chip--mock">Mock 抽取</span></div>
        <span class="chip chip--soft">${esc(meta.drawingNo)}</span>
      </div>
      <div class="blockbody">
        <div class="extractsummary">这是一张 <strong>${esc(v.pn)} ${esc(v.dn)} ${esc(v.type)}</strong> 装配图（${esc(meta.revision)} 版 · ${esc(meta.scale)} · ${esc(meta.format)}）。阀体 ${esc(v.bodyMaterial)}，密封面 ${esc(v.trimMaterial)}，${esc(v.flange)}，${esc(v.operation)}操作。</div>
        ${job.drawing?.kind === 'pdf' ? `<div class="mocknote">Mock 抽取使用 GV-2026-0182 示例字段，用于演示交互；原始文件 ${esc(job.drawing.name)} 仅本地保存。</div>` : ''}
        <div class="factgrid">
          <span class="fact">阀型 <b>${esc(v.type)}</b></span>
          <span class="fact">通径 <b>${esc(v.dn)}</b></span>
          <span class="fact">压力 <b>${esc(v.pn)}</b></span>
          <span class="fact">阀体 <b>${esc(v.bodyMaterial)}</b></span>
          <span class="fact">零件 <b>${ex.bom.length} 项</b></span>
          <span class="fact">标准 <b>${esc(v.standards[0])}</b></span>
        </div>
        <div class="findinglist">
          ${warnings.map(c => `<div class="finding finding--warn">${svg('alert')}<span><b>${esc(c.title)}</b> — ${esc(c.detail)}</span></div>`).join('')}
          <div class="finding finding--ok">${svg('check-circle')}<span>其余 ${job.report.checks.length - warnings.length} 项规则通过。</span></div>
        </div>
      </div>
    </div>`;
  }

  function planBlockHTML() {
    return `<details class="blockcard planblock">
      <summary>${svg('chevron')}我的处理计划<span class="chip chip--soft">${PLAN_STEPS.length} 步</span></summary>
      <ol class="plansteps">
        ${PLAN_STEPS.map((s, i) => `<li class="planstep">
          <span class="planstep__num">${i + 1}</span>
          <span class="planstep__body"><strong>${s.label}</strong><small>${s.sub}</small><code class="planstep__tool">${s.tool}</code></span>
        </li>`).join('')}
      </ol>
    </details>`;
  }

  /* --------------------------------- runs ---------------------------------- */

  function createRun(job, kind, stages, ctx = {}) {
    const run = {
      id: `run-${uid()}`,
      jobId: job.id,
      kind,
      stages,
      state: 'running',
      progress: 0,
      stageStates: Object.fromEntries(stages.map(s => [s.id, 'pending'])),
      startedAt: Date.now(),
      finishedAt: null,
      log: [],
      trace: [],
      cancelled: false,
      pending: [],
      solved: false,
      ctx
    };
    job.runs.push(run);
    return run;
  }

  function sleep(run, ms) {
    return new Promise(resolve => {
      const id = setTimeout(() => {
        run.pending = run.pending.filter(p => p.id !== id);
        resolve();
      }, Math.max(40, ms));
      run.pending.push({ id, resolve });
    });
  }

  function cancelRun(run) {
    if (!run || run.state !== 'running') return;
    run.cancelled = true;
    run.pending.forEach(p => { clearTimeout(p.id); p.resolve(); });
    run.pending = [];
  }

  function logLevel(text) {
    if (/warn|missing|required|待确认|缺|不完整|failed/i.test(text)) return 'warn';
    if (/converged|saved|pass=|finished|完成|已|C-0[1-6]/i.test(text)) return 'ok';
    return '';
  }

  function pushLog(run, text) {
    run.log.push({ at: Date.now(), text, level: logLevel(text) });
  }

  function fmtTemplate(text, job, run) {
    const p = run.ctx.params || {};
    const cfd = run.ctx.cfd || {};
    const m = cfd.metrics || {};
    const limits = cfd.limits || {};
    const mesh = D.MESH[p.mesh] || D.MESH.medium;
    const total = run.stages.reduce((a, s) => a + s.ms, 0);
    const map = {
      id: job.id,
      opening: p.opening ?? 100,
      gap: Math.round(80 * (0.3 + 0.7 * clamp((p.opening ?? 100) / 100, 0.1, 1))),
      cells: num(mesh.cells, 0),
      yplus: mesh.yplus,
      dp: num(m.deltaP, 1),
      kv: num(m.kv, 0),
      vmax: num(m.vmax, 2),
      pmin: num(m.pmin, 1),
      pminRel: num(cfd.params ? m.pmin - (cfd.params.outletPressure * 1000) : -1.1, 2),
      sigma: num(m.sigma, 1),
      pminLimit: num(limits.pmin, 1),
      dpAllow: num(limits.dp ?? p.dpAllow, 1),
      vmaxAllow: num(limits.vmax ?? p.vmaxAllow, 1),
      duration: duration(total),
      verdict: cfd.verdict?.label || '待判定'
    };
    return String(text).replace(/\{(\w+)\}/g, (all, key) => map[key] != null ? map[key] : all);
  }

  function runTitle(run) {
    if (!run) return '分析';
    if (run.kind === 'intake') {
      return run.state === 'running' ? '正在读取图纸' : run.state === 'done' ? '图纸读取完成' : '读取已停止';
    }
    if (run.kind === 'rerun') {
      if (run.state === 'running') return '正在重算 CFD…';
      return run.state === 'done' ? '重算完成' : '重算已停止';
    }
    if (run.state === 'running') return '正在做水力校核…';
    return run.state === 'done' ? '水力校核完成' : '水力校核已停止';
  }

  function logHTML(log) {
    if (!log || !log.length) return '<div class="console__empty">等待日志…</div>';
    return log.map(l => `<div class="logline ${l.level || ''}"><span class="logline__t">${timeShort(l.at)}</span><span>${esc(l.text)}</span></div>`).join('');
  }

  function runStagesHTML(run) {
    return run.stages.map(s => {
      const st = run.stageStates[s.id] || 'pending';
      return `<li class="runstage runstage--${st}">
        <span class="runstage__icon">${st === 'done' ? svg('check') : ''}</span>
        <span class="runstage__body"><span class="runstage__label">${esc(s.label)}</span><span class="runstage__sub">${esc(s.sub)}</span></span>
        <span class="runstage__ms">${st === 'done' ? `${(s.ms / 1000).toFixed(1)}s` : st === 'active' ? '进行中' : ''}</span>
      </li>`;
    }).join('');
  }

  function runBlockHTML(run, opts = {}) {
    if (!run) return '';
    const reading = !!opts.reading;
    const running = run.state === 'running';
    const cancelled = run.state === 'cancelled';
    const reachable = run.kind === 'full' ? '复用已完成的图纸抽取、校验与工艺建议' : run.kind === 'rerun' ? '复用图纸抽取与已生成的工艺路线' : '';
    return `<div class="runblock ${cancelled ? 'is-cancelled' : ''}" data-run-card="${run.id}">
      <div class="runblock__head">
        <span class="agentdot" aria-hidden="true"></span>
        <span class="runblock__title" data-run-title>${runTitle(run)}</span>
        <span class="runblock__pct" data-run-pct>${running ? `${run.progress}%` : cancelled ? '已停止' : '100%'}</span>
        ${running ? `<button type="button" class="runblock__stop" data-act="stop" data-run="${run.id}">停止</button>` : ''}
      </div>
      <div class="runblock__bar" role="progressbar" aria-label="分析进度" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${run.progress}" data-run-barwrap><span data-run-bar style="width:${run.progress}%"></span></div>
      <div class="runblock__body">
        ${reachable && !reading ? `<div class="runblock__reuse">${svg('check-circle')}${reachable}</div>` : ''}
        <ul class="runstages" data-run-stages>${runStagesHTML(run)}</ul>
        <details class="runblock__details">
          <summary>${svg('terminal')}运行日志 · ${run.log.length} 行</summary>
          <div class="console">
            <div class="console__head"><span class="dot" aria-hidden="true"></span>job ${esc(run.jobId)}
              <span class="console__actions"><button type="button" data-act="copy-log" data-run="${run.id}">复制</button></span>
            </div>
            <div class="console__body" data-run-log>${logHTML(run.log)}</div>
          </div>
        </details>
        <details class="runresid" data-run-resid ${run.solved ? '' : 'hidden'}>
          <summary>残差曲线（示例资产）</summary>
          <img src="cfd-residuals.svg" alt="simpleFoam 残差收敛曲线">
        </details>
        <div data-run-foot>${cancelled ? runFootHTML(run) : ''}</div>
      </div>
    </div>`;
  }

  function runFootHTML(run) {
    return `<div class="runblock__cancelled">${svg('xcircle')}已停止，未写入结果。<button type="button" class="quick" data-act="retry-run" data-run="${run.id}">重试</button></div>`;
  }

  function refreshRunCard(run) {
    if (!run) return;
    const card = el.thread.querySelector(`[data-run-card="${run.id}"]`);
    if (!card) return;
    card.classList.toggle('is-cancelled', run.state === 'cancelled');
    const title = card.querySelector('[data-run-title]');
    if (title) title.textContent = runTitle(run);
    const pct = card.querySelector('[data-run-pct]');
    if (pct) pct.textContent = run.state === 'running' ? `${run.progress}%` : run.state === 'cancelled' ? '已停止' : '100%';
    const bar = card.querySelector('[data-run-bar]');
    if (bar) bar.style.width = `${run.progress}%`;
    const barwrap = card.querySelector('[data-run-barwrap]');
    if (barwrap) barwrap.setAttribute('aria-valuenow', run.progress);
    const stages = card.querySelector('[data-run-stages]');
    if (stages) stages.innerHTML = runStagesHTML(run);
    const log = card.querySelector('[data-run-log]');
    if (log) {
      const stick = nearBottom(log, 24);
      log.innerHTML = logHTML(run.log);
      if (stick) log.scrollTop = log.scrollHeight;
    }
    const resid = card.querySelector('[data-run-resid]');
    if (resid) resid.hidden = !run.solved;
    const foot = card.querySelector('[data-run-foot]');
    if (foot) foot.innerHTML = run.state === 'cancelled' ? runFootHTML(run) : '';
    const stop = card.querySelector('[data-act="stop"]');
    if (stop) stop.hidden = run.state !== 'running';
  }

  async function executeRun(run, job, { scale = 1, onDone, onCancelled } = {}) {
    for (let i = 0; i < run.stages.length; i++) {
      if (run.cancelled) break;
      const stage = run.stages[i];
      run.stageStates[stage.id] = 'active';
      run.progress = Math.max(run.progress, Math.round((i / run.stages.length) * 100));
      const logs = stage.logs.slice();
      const formattedLogs = logs.map(t => fmtTemplate(t, job, run));
      run.trace.push({
        at: Date.now(),
        type: 'tool',
        stage: stage.id,
        title: stage.tool,
        body: `${stage.label} · ${stage.sub}`,
        raw: formattedLogs.slice()
      });
      refreshRunCard(run);
      for (let k = 0; k < formattedLogs.length; k++) {
        await sleep(run, (stage.ms * scale) / (formattedLogs.length + 1));
        if (run.cancelled) break;
        pushLog(run, formattedLogs[k]);
        run.progress = Math.min(99, Math.round(((i + (k + 1) / (formattedLogs.length + 1)) / run.stages.length) * 100));
        refreshRunCard(run);
        renderSidebar();
      }
      if (run.cancelled) break;
      await sleep(run, 120 * scale);
      if (run.cancelled) break;
      run.stageStates[stage.id] = 'done';
      if (stage.id === 'solve') run.solved = true;
      const obs = fmtTemplate(stage.obs, job, run);
      const detail = fmtTemplate(stage.obsDetail, job, run);
      run.trace.push({ at: Date.now(), type: 'observation', stage: stage.id, title: obs, body: detail });
      if (stage.decision) {
        run.trace.push({
          at: Date.now(),
          type: 'decision',
          stage: stage.id,
          title: fmtTemplate(stage.decision.title, job, run),
          body: fmtTemplate(stage.decision.body, job, run)
        });
      }
      run.progress = Math.min(99, Math.round(((i + 1) / run.stages.length) * 100));
      refreshRunCard(run);
      if (run.stageStates[stage.id] === 'done') renderSidebar();
    }

    if (run.cancelled) {
      run.state = 'cancelled';
      run.finishedAt = Date.now();
      run.pending = [];
      pushLog(run, '[job] cancelled by user');
      refreshRunCard(run);
      renderSidebar();
      refreshComposer();
      if (onCancelled) onCancelled(run, job);
      return;
    }

    run.state = 'done';
    run.progress = 100;
    run.finishedAt = Date.now();
    run.stages.forEach(s => { run.stageStates[s.id] = 'done'; });
    refreshRunCard(run);
    renderSidebar();
    refreshComposer();
    if (onDone) onDone(run, job);
  }

  /* -------------------------------- intake --------------------------------- */

  function startDrawingFlow(job, drawing, text) {
    if (anyRunningRun()) { toast('有一个分析正在运行，先停止它'); return; }
    job.drawing = drawing;
    job.status = 'reading';
    job.updatedAt = Date.now();
    addUser(job, text || '分析这张图纸。', drawing);
    renderChat({ force: true });
    renderSidebar();
    refreshComposer();
    if (API() && drawing.file) {
      const p = normalizeParams(job, baseParams(job));
      API().createJob(drawing.file, buildAnalyzePayload(job))
        .then(res => {
          job.apiId = res.job_id;
          const stages = D.STAGES.filter(s => ['convert', 'extract', 'checks', 'process', 'geometry', 'mesh', 'solve', 'post', 'report'].includes(s.id));
          startApiRun(job, p, 'full', 'full', stages, false, `读取图纸并做水力校核。工况：${paramSentence(p)}。`);
        })
        .catch(err => {
          job.apiError = err.message;
          job.status = 'failed';
          job.updatedAt = Date.now();
          addAssistant(job, `上传或创建任务失败：${esc(err.message)}`, []);
          renderChat();
          renderSidebar();
          refreshComposer();
        });
      return;
    }
    startIntake(job);
  }

  function startIntake(job) {
    if (!job.drawing) return;
    if (anyRunningRun()) { toast('先停止当前分析'); return; }
    job.status = 'reading';
    const stages = D.STAGES.filter(s => ['convert', 'extract', 'checks', 'process'].includes(s.id));
    const run = createRun(job, 'intake', stages, { params: null, cfd: null });
    const msg = addAssistant(job, '', [{ type: 'read', runId: run.id }]);
    renderChat({ force: true });
    renderSidebar();
    refreshComposer();
    executeRun(run, job, {
      scale: 0.55,
      onDone: (r) => finishIntake(job, r, msg),
      onCancelled: (r) => {
        job.status = 'cancelled';
        job.updatedAt = Date.now();
        msg.text = '读取已停止。可以重试，或换一张图纸。';
        msg.blocks = [quickBlock([{ label: '重试读取', act: 'retry-intake', primary: true }, { label: '重新上传', act: 'pick-file' }])];
        renderChat();
        renderSidebar();
        refreshComposer();
      }
    });
  }

  function finishIntake(job, run, msg) {
    job.report = buildSkeleton(job, run);
    job.title = `${D.SAMPLE.meta.drawingNo} · ${D.SAMPLE.meta.valve}`;
    if (job.drawing?.kind === 'pdf') job.title = `${job.drawing.name.replace(/\.pdf$/i, '')} · 图纸分析`;
    job.status = 'ready';
    job.updatedAt = Date.now();
    const lastUser = [...job.messages].reverse().find(m => m.role === 'user');
    const wantsCfd = /水力|校核|cfd|性能|算一下|算一版|压降|流量系数/i.test(lastUser?.text || '');
    msg.text = wantsCfd
      ? `读完了。这是一张 <strong>${esc(D.SAMPLE.meta.valve)}</strong> 装配图。水力校核需要你确认工况，下面是我按图纸给的推荐值。`
      : `读完了。这是一张 <strong>${esc(D.SAMPLE.meta.valve)}</strong> 装配图。你可以直接问我图纸里的事，也可以让我按工况做水力校核。`;
    msg.blocks = [
      { type: 'extract' },
      { type: 'plan' },
      quickBlock([
        { label: '这张图有什么问题？', q: '这张图有什么问题？' },
        { label: '材料与明细', q: '材料是什么？' },
        ...(wantsCfd ? [] : [{ label: '算一下水力性能', q: '算一下水力性能。' }]),
        { label: '生成工艺路线', q: '生成工艺路线。' },
        { label: '规范依据', q: '热处理和 NDT 的规范依据是什么？' },
        { label: '相似案例', q: '有没有类似的 DN150 案例？' },
        { label: '打开图纸', act: 'open-drawing', icon: 'doc' }
      ])
    ];
    if (wantsCfd) appendCfdProposal(job);
    renderChat();
    renderSidebar();
    refreshComposer();
    refreshTopbar();
    if (state.artifactOpen) renderArtifact(true);
  }

  /* ------------------------------- analysis --------------------------------- */

  function startAnalysis(job, params) {
    if (!job?.report) { toast('还没有可分析的图纸'); return; }
    if (anyRunningRun()) { toast('有一个分析正在运行，先停止它'); return; }
    const p = normalizeParams(job, params || baseParams(job));
    job.params = p;
    job.awaitingCfd = false;
    job.status = 'running';
    job.updatedAt = Date.now();
    if (API() && job.apiId) {
      startApiRun(job, p, 'full', 'full', D.STAGES.filter(s => ['geometry', 'mesh', 'solve', 'post', 'report'].includes(s.id)), false);
      return;
    }
    const stages = D.STAGES.filter(s => ['geometry', 'mesh', 'solve', 'post', 'report'].includes(s.id));
    const cfd = mockCfd(p);
    const run = createRun(job, 'full', stages, { params: p, cfd });
    addAssistant(job, `开始水力校核。工况：${paramSentence(p)}。`, [{ type: 'run', runId: run.id }]);
    renderChat({ force: true });
    renderSidebar();
    refreshComposer();
    if (state.artifactOpen) renderArtifact(true);
    executeRun(run, job, {
      scale: 1,
      onDone: (r) => finishAnalysis(job, r),
      onCancelled: (r) => finishRunCancelled(job, r)
    });
  }

  function startRerun(job, params) {
    if (!job?.report) { toast('还没有可重算的图纸'); return; }
    if (anyRunningRun()) { toast('有一个分析正在运行，先停止它'); return; }
    const p = normalizeParams(job, { ...(job.params || baseParams(job)), ...(params || {}) });
    job.params = p;
    job.status = 'running';
    job.updatedAt = Date.now();
    if (API() && job.apiId) {
      startApiRun(job, p, 'full', 'rerun', D.STAGES.filter(s => ['geometry', 'mesh', 'solve', 'post'].includes(s.id)), true);
      return;
    }
    const stages = D.STAGES.filter(s => ['geometry', 'mesh', 'solve', 'post'].includes(s.id));
    const cfd = mockCfd(p);
    const run = createRun(job, 'rerun', stages, { params: p, cfd });
    addAssistant(job, `只重算 CFD，复用图纸与工艺。开度 ${num(p.opening, 0)}%，入口 ${num(p.flow, 1)} m³/h。`, [{ type: 'run', runId: run.id }]);
    renderChat({ force: true });
    renderSidebar();
    refreshComposer();
    if (state.artifactOpen) renderArtifact(true);
    executeRun(run, job, {
      scale: 1,
      onDone: (r) => finishRerun(job, r),
      onCancelled: (r) => finishRunCancelled(job, r)
    });
  }

  function startApiRun(job, p, kind, runKind, stages, rerun, text) {
    const run = createRun(job, runKind, stages, { params: p, cfd: null });
    text = text || (rerun
      ? `只重算 CFD，复用图纸与工艺。开度 ${num(p.opening, 0)}%，入口 ${num(p.flow, 1)} m³/h。`
      : `开始水力校核。工况：${paramSentence(p)}。`);
    addAssistant(job, text, [{ type: 'run', runId: run.id }]);
    renderChat({ force: true });
    renderSidebar();
    refreshComposer();
    if (state.artifactOpen) renderArtifact(true);
    API().startRun(job.apiId, kind, apiParams(p))
      .then(res => {
        run.id = res.run_id || run.id;
        return pollApiRun(job, run, rerun);
      })
      .catch(err => {
        run.state = 'failed';
        run.finishedAt = Date.now();
        pushLog(run, `API 失败：${err.message}`);
        refreshRunCard(run);
        toast(`API 调用失败：${err.message}`);
      });
  }

  function normalizeApiCfd(cfd, fallbackParams) {
    const verdict = cfd.verdict || {};
    const state = verdict.state ||
      (verdict.feasible === true ? 'feasible' : verdict.feasible === false ? 'infeasible' : 'inconclusive');
    const feasible = state === 'feasible' ? true : state === 'infeasible' ? false : null;
    const reasons = verdict.failures || verdict.reasons || [];
    return {
      ...cfd,
      status: 'ok',
      params: cfd.params || fallbackParams,
      metrics: cfd.metrics || {},
      checks: cfd.checks || reasons.map(text => ({ ok: feasible === true, text })),
      verdict: {
        ...verdict,
        feasible,
        state,
        label: verdict.label || (feasible === true ? '水力可行' : feasible === false ? '水力超限' : '不确定/未收敛'),
        failures: reasons
      }
    };
  }

  function apiReportView(job, result) {
    const drawing = result.drawing || {};
    const dn = drawing.valve?.dn;
    const extraction = {
      ...clone(D.SAMPLE),
      ...drawing,
      meta: {
        drawingNo: drawing.drawing_no || '未编号',
        title: drawing.title || '',
        valve: dn ? `DN${dn} ${drawing.valve?.type === 'gate' ? '闸阀' : drawing.valve?.type || '阀门'}` : ''
      }
    };
    return {
      extraction,
      extractionMeta: result.extraction || null,
      checks: result.checks || [],
      process: result.process || { rows: [], missing: [], review: { status: 'pending' } },
      narration: result.narration || null,
      summary: result.summary || '',
      provenance: result.provenance || null,
      cfd: { status: 'none' },
      drawing: job.drawing,
      params: null,
      trace: [],
      log: [],
      createdAt: job.createdAt,
      duration: 0
    };
  }

  async function pollApiRun(job, run, rerun) {
    let after = 0;
    while (true) {
      const events = await API().getEvents(job.apiId, after);
      events.forEach(ev => {
        after = Math.max(after, ev.seq || 0);
        if (ev.title) pushLog(run, ev.title);
        run.trace.push({ type: ev.type || 'log', text: ev.title || ev.stage || '', at: ev.at });
        if (ev.type === 'progress') run.progress = 100;
        const stage = String(ev.stage || '').toLowerCase()
          .replace('case_user', 'solve')
          .replace('solve_user', 'solve');
        if (run.stageStates[stage]) {
          run.stageStates[stage] = ev.type === 'done' ? 'done' : 'active';
        }
      });
      refreshRunCard(run);
      const terminal = events.find(e => ['done', 'failed', 'cancelled'].includes(e.type));
      if (terminal) {
        run.state = terminal.type === 'done' ? 'done'
          : terminal.type === 'cancelled' ? 'cancelled' : 'failed';
        run.finishedAt = Date.now();
        if (terminal.type === 'done') {
          const result = await API().getResult(job.apiId);
          const cfd = normalizeApiCfd(result.cfd || result, run.ctx.params);
          run.ctx.cfd = cfd;
          job.report = apiReportView(job, result);
          job.report.cfd = cfd;
          job.report.params = run.ctx.params;
          job.report.trace = run.trace;
          job.report.log = run.log.map(item => item.text);
          const meta = job.report.extraction.meta || {};
          job.title = `${meta.drawingNo || '图纸'} · ${(job.drawing?.name || '分析').replace(/\.pdf$/i, '')}`;
          job.status = 'done';
          job.updatedAt = Date.now();
          postResult(job, run, rerun);
          renderChat();
          renderSidebar();
          refreshTopbar();
          refreshComposer();
          if (state.artifactOpen) renderArtifact(true);
        } else {
          job.status = terminal.type === 'failed' ? 'failed' : 'cancelled';
          job.updatedAt = Date.now();
          pushLog(run, terminal.type === 'failed' ? 'CFD 运行失败' : 'CFD 已取消');
          renderChat();
          renderSidebar();
          refreshComposer();
        }
        return;
      }
      await new Promise(resolve => setTimeout(resolve, 900));
    }
  }

  function finishAnalysis(job, run) {
    const cfd = run.ctx.cfd;
    job.report.cfd = { ...cfd, status: 'ok' };
    job.report.params = run.ctx.params;
    job.report.trace.push(...run.trace);
    job.report.log.push(...run.log);
    job.report.duration = (job.report.duration || 0) + (run.finishedAt - run.startedAt);
    job.status = 'done';
    job.updatedAt = Date.now();
    postResult(job, run, false);
    renderChat();
    renderSidebar();
    refreshTopbar();
    if (state.artifactOpen) {
      state.artifactTab = 'cfd';
      renderArtifact(true);
    } else if (window.innerWidth >= 1240) {
      openArtifact(job, 'cfd');
      toast('分析完成，报告已打开');
    } else {
      toast('分析完成，点“打开报告”查看完整结果');
    }
    announce(`分析完成。${cfd.verdict.label}。`);
  }

  function finishRerun(job, run) {
    const cfd = run.ctx.cfd;
    job.report.cfd = { ...cfd, status: 'ok' };
    job.report.params = run.ctx.params;
    job.report.trace.push(...run.trace);
    job.report.log.push(...run.log);
    job.report.duration = (job.report.duration || 0) + (run.finishedAt - run.startedAt);
    job.status = 'done';
    job.updatedAt = Date.now();
    postResult(job, run, true);
    renderChat();
    renderSidebar();
    refreshTopbar();
    if (state.artifactOpen) {
      state.artifactTab = 'cfd';
      renderArtifact(true);
    } else {
      toast(cfd.verdict.feasible ? '重算完成：水力可行' : '重算完成：存在超限');
    }
    announce(`重算完成。${cfd.verdict.label}。`);
  }

  function finishRunCancelled(job, run) {
    job.status = 'cancelled';
    job.updatedAt = Date.now();
    renderSidebar();
    refreshComposer();
    if (state.artifactOpen) renderArtifact(true);
  }

  function postResult(job, run, rerun) {
    const cfd = run.ctx.cfd;
    const p = run.ctx.params;
    const verdict = cfd.verdict;
    const text = verdict.feasible
      ? `${rerun ? '重算完成' : '分析完成'}。<strong>${verdict.label}</strong>：ΔP ${num(cfd.metrics.deltaP, 1)} kPa、vmax ${num(cfd.metrics.vmax, 2)} m/s、pmin ${num(cfd.metrics.pmin, 1)} kPa、σ ${num(cfd.metrics.sigma, 1)}，四项判定全部通过。`
      : `${rerun ? '重算完成' : '分析完成'}。<strong>${verdict.label}</strong>：${verdict.failures.join('；')}。`;
    const followups = verdict.feasible
      ? [
          { label: '为什么水力可行？', q: '为什么判定水力可行？' },
          { label: '最大流速在哪里？', q: '最大流速出现在哪里？' },
          { label: '开度 50% 会怎样？', q: '开度降到 50% 会怎样？' },
          { label: '能直接制造吗？', q: '这个结果能直接用于制造吗？' }
        ]
      : [
          { label: '为什么不可行？', q: '为什么判定水力不可行？' },
          { label: '用 100% 开度重算', act: 'rerun-opening', opening: 100 },
          { label: '查看报告', act: 'open-report' }
        ];
    addAssistant(job, text, [
      { type: 'result', runId: run.id },
      quickBlock(followups)
    ]);
    job.awaitingCfd = false;
  }

  /* ------------------------------ tool forms -------------------------------- */

  function toolFormHTML(block, msg, job) {
    if (block.submitted) {
      return `<div class="blockcard">
        <div class="blockhead"><div class="blockhead__left">${svg('check-circle')}<strong>工况已确认</strong></div><span class="chip chip--good">已提交</span></div>
        <div class="blockbody">${paramSummaryHTML(block.values)}</div>
      </div>`;
    }
    const v = block.values || baseParams(job);
    if (block.kind === 'rerun') {
      return `<div class="blockcard">
        <div class="blockhead"><div class="blockhead__left">${svg('refresh')}<strong>重算 CFD</strong></div><span class="chip chip--soft">复用图纸与工艺</span></div>
        <div class="blockbody">
          <form data-form="rerun" data-msg="${msg.id}">
            <div class="toolform__grid">
              <div class="field"><label for="rf-opening-${msg.id}">开度</label><div class="range"><input id="rf-opening-${msg.id}" type="range" name="opening" min="10" max="100" step="5" value="${v.opening}"><output>${v.opening}%</output></div></div>
              <div class="field"><label for="rf-flow-${msg.id}">入口流量</label><div class="inputwrap"><input class="input" id="rf-flow-${msg.id}" type="number" name="flow" min="0.1" step="0.1" value="${v.flow}" required><span>m³/h</span></div></div>
              <div class="field"><label for="rf-mesh-${msg.id}">网格</label><div class="selectwrap"><select id="rf-mesh-${msg.id}" name="mesh"><option value="coarse" ${v.mesh === 'coarse' ? 'selected' : ''}>粗 · ≈9 万</option><option value="medium" ${v.mesh === 'medium' ? 'selected' : ''}>中 · ≈18.6 万</option><option value="fine" ${v.mesh === 'fine' ? 'selected' : ''}>细 · ≈37 万</option></select>${svg('chevron', 'selectwrap__icon')}</div></div>
            </div>
            <div class="toolform__foot"><span class="help">只重算水力，不改图纸与工艺。</span><button type="submit" class="btn btn--primary">开始重算</button></div>
          </form>
        </div>
      </div>`;
    }
    return `<div class="blockcard">
      <div class="blockhead"><div class="blockhead__left">${svg('gauge')}<strong>自定义水力工况</strong></div><span class="chip chip--soft">可修改</span></div>
      <div class="blockbody">
        <div class="toolform__context">
          <span class="chip chip--soft">${esc(D.SAMPLE.valve.dn)} / ${esc(D.SAMPLE.valve.pn)}</span>
          <span class="chip chip--soft">${esc(D.SAMPLE.valve.type)}</span>
          <span class="chip chip--soft">${esc(D.SAMPLE.valve.bodyMaterial)}</span>
        </div>
        <form data-form="conditions" data-msg="${msg.id}">
          <div class="toolform__grid">
            <div class="field"><label for="cf-fluid-${msg.id}">介质</label><div class="selectwrap"><select id="cf-fluid-${msg.id}" name="fluid">${Object.entries(D.FLUIDS).filter(([k]) => k === 'water').map(([k, f]) => `<option value="${k}" ${v.fluid === k ? 'selected' : ''}>${esc(f.label)}</option>`).join('')}</select>${svg('chevron', 'selectwrap__icon')}</div></div>
            <div class="field"><label for="cf-temp-${msg.id}">温度</label><div class="inputwrap"><input class="input" id="cf-temp-${msg.id}" type="number" name="temp" min="-20" max="350" step="1" value="${v.temp}"><span>°C</span></div></div>
            <div class="field"><label for="cf-flow-${msg.id}">入口流量</label><div class="inputwrap"><input class="input" id="cf-flow-${msg.id}" type="number" name="flow" min="0.1" step="0.1" value="${v.flow}" required><span>m³/h</span></div></div>
            <div class="field"><label for="cf-out-${msg.id}">出口压力</label><div class="inputwrap"><input class="input" id="cf-out-${msg.id}" type="number" name="outlet" min="0.01" max="10" step="0.01" value="${v.outletPressure}" required><span>MPa</span></div></div>
            <div class="field"><label for="cf-dp-${msg.id}">允许压降</label><div class="inputwrap"><input class="input" id="cf-dp-${msg.id}" type="number" name="dp" min="0.1" step="0.1" value="${v.dpAllow}" required><span>kPa</span></div></div>
            <div class="field"><label for="cf-vmax-${msg.id}">最大流速</label><div class="inputwrap"><input class="input" id="cf-vmax-${msg.id}" type="number" name="vmax" min="0.1" step="0.1" value="${v.vmaxAllow}" required><span>m/s</span></div></div>
            <div class="field"><label for="cf-margin-${msg.id}">压力裕量</label><div class="inputwrap"><input class="input" id="cf-margin-${msg.id}" type="number" name="margin" min="0" step="0.5" value="${v.pMargin}" required><span>kPa</span></div></div>
            <div class="field"><label for="cf-opening-${msg.id}">开度</label><div class="range"><input id="cf-opening-${msg.id}" type="range" name="opening" min="10" max="100" step="5" value="${v.opening}"><output>${v.opening}%</output></div></div>
            <div class="field"><label for="cf-mesh-${msg.id}">网格</label><div class="selectwrap"><select id="cf-mesh-${msg.id}" name="mesh"><option value="coarse" ${v.mesh === 'coarse' ? 'selected' : ''}>粗</option><option value="medium" ${v.mesh === 'medium' ? 'selected' : ''}>中</option><option value="fine" ${v.mesh === 'fine' ? 'selected' : ''}>细</option></select>${svg('chevron', 'selectwrap__icon')}</div></div>
          </div>
          <div class="toolform__foot"><span class="help">也可以直接在输入框告诉我：水，180 方，出口 0.3 MPa。</span><button type="submit" class="btn btn--primary">开始分析</button></div>
        </form>
      </div>
    </div>`;
  }

  function paramSummaryHTML(p) {
    return `<div class="paramsumbox">
      <div class="paramsum"><span>介质</span><strong>${esc(D.FLUIDS[p.fluid]?.label || '水')} · ${num(p.temp, 0)}°C</strong></div>
      <div class="paramsum"><span>入口流量</span><strong>${num(p.flow, 1)} m³/h</strong></div>
      <div class="paramsum"><span>出口压力</span><strong>${num(p.outletPressure, 2)} MPa</strong></div>
      <div class="paramsum"><span>允许 ΔP</span><strong>≤ ${num(p.dpAllow, 1)} kPa</strong></div>
      <div class="paramsum"><span>最大流速</span><strong>≤ ${num(p.vmaxAllow, 1)} m/s</strong></div>
      <div class="paramsum"><span>开度 / 网格</span><strong>${num(p.opening, 0)}% · ${esc(D.MESH[p.mesh]?.label || '中')}</strong></div>
    </div>`;
  }

  /* -------------------------------- result ---------------------------------- */

  function resultBlockHTML(job, runId) {
    const run = findRun(job, runId);
    if (!run) return '';
    const cfd = run.ctx.cfd;
    const p = run.ctx.params;
    const v = cfd.verdict;
    const cc = checksCounts(job);
    const pc = processCounts(job);
    const processTone = pc.review.status === 'confirmed' ? 'good' : 'warn';
    const processText = pc.review.status === 'confirmed' ? `${pc.total} 道 · 已确认` : `${pc.total} 道 · ${pc.missing} 项待补`;
    return `<div class="resultblock ${v.feasible ? '' : 'is-bad'}">
      <div class="resultblock__head">
        ${svg(v.feasible ? 'check-circle' : 'alert')}
        <div><strong>${run.kind === 'rerun' ? '重算完成' : '分析完成'} · ${duration(run.finishedAt - run.startedAt)}</strong><span>${esc(job.report?.extraction?.meta?.drawingNo || D.SAMPLE.meta.drawingNo)} · ${esc(provenanceLabel(job))}</span></div>
      </div>
      <div class="resultblock__body">
        <div class="resverdict resverdict--${v.feasible ? 'good' : 'bad'}">${svg(v.feasible ? 'check-circle' : 'alert')}${v.label}<span>${v.feasible ? '4 / 4 项判定通过' : `${v.failures.length} 项超限`}</span></div>
        <div class="resbadges">
          <span class="resbadge resbadge--${cc.warn ? 'warn' : 'good'}">${svg(cc.warn ? 'alert' : 'check-circle')}图纸 <b>${cc.pass} 通过 / ${cc.warn} 待确认</b></span>
          <span class="resbadge resbadge--${processTone}">${svg(processTone === 'good' ? 'check-circle' : 'alert')}工艺 <b>${processText}</b></span>
          <span class="resbadge resbadge--${v.feasible ? 'good' : 'bad'}">${svg(v.feasible ? 'check-circle' : 'alert')}水力 <b>${v.label}</b></span>
        </div>
        <div class="resultmetrics">
          <div class="resultmetric"><span>压降 ΔP</span><strong>${num(cfd.metrics.deltaP, 1)}</strong><small>kPa</small></div>
          <div class="resultmetric"><span>流量系数 Kv</span><strong>${num(cfd.metrics.kv, 0)}</strong><small>m³/h</small></div>
          <div class="resultmetric ${cfd.metrics.vmax > p.vmaxAllow ? 'resultmetric--fail' : ''}"><span>最大流速</span><strong>${num(cfd.metrics.vmax, 2)}</strong><small>m/s</small></div>
          <div class="resultmetric"><span>最低压力</span><strong>${num(cfd.metrics.pmin, 1)}</strong><small>kPa</small></div>
        </div>
        <div class="resnote">${svg('info')}<span>σ ${num(cfd.metrics.sigma, 1)} · ${cfd.metrics.sigma >= 1.5 ? '无汽蚀风险' : '存在汽蚀风险'}　<strong>${v.feasible ? '水力可行 ≠ 制造可行' : '水力超限，需调整工况'}</strong>，${pc.review.status === 'confirmed' ? '工艺已确认' : '工艺仍需人工确认'}。</span></div>
        <div class="resultactions">
          <button type="button" class="quick quick--primary" data-act="open-report">${svg('doc')}打开报告</button>
          ${pc.review.status !== 'confirmed' ? `<button type="button" class="quick" data-act="confirm-process">确认工艺</button>` : ''}
          <button type="button" class="quick" data-act="rerun-form">重算 CFD</button>
          <button type="button" class="quick" data-act="export">导出 JSON</button>
        </div>
      </div>
    </div>`;
  }

  /* -------------------------------- approval -------------------------------- */

  function approvalBlockHTML(block, msg) {
    if (block.status === 'confirmed') {
      return `<div class="approvalcard is-done">
        <div class="approvalcard__head"><strong>${svg('check-circle')}工艺路线已确认</strong><p>${esc(block.reviewer || '工艺工程师')} · ${esc(block.confirmedAtText || '')}${block.note ? ` · ${esc(block.note)}` : ''}</p></div>
        <div class="approvalcard__done">${svg('lock')}3 项缺失已补充，工艺路线已冻结，确认记录写入 process.review。</div>
        ${quickHTML([{ label: '重新确认', act: 'reopen-approval', msgId: msg.id }])}
      </div>`;
    }
    if (block.status === 'dismissed') {
      return `<div class="blockcard"><div class="blockhead"><div class="blockhead__left">${svg('info')}<strong>工艺确认已取消</strong></div></div><div class="blockbody"><div class="resnote">${svg('alert')}<span>工艺路线仍保持待确认；确认前不会冻结。</span></div>${quickHTML([{ label: '重新确认', act: 'reopen-approval', msgId: msg.id }])}</div></div>`;
    }
    const v = block.values || {};
    const ndtOptions = ['RT 20%（对接焊缝）', 'UT 100%（锻件）', 'PT 100%（密封面）', '按合同约定'];
    return `<form class="approvalcard" data-form="approval" data-msg="${msg.id}">
      <div class="approvalcard__head"><strong>${svg('alert')}工艺路线需要人工确认</strong><p>图纸未给出以下 3 项信息，补充后确认。确认记录会写入报告的 process.review，不覆盖 Agent 建议的原始来源。</p></div>
      <div class="approvalcard__body">
        <div class="missingedit">
          <label class="missingedit__row" for="ap-heat-${msg.id}"><span class="srchip srchip--violet">P-03</span><span class="missingedit__label"><strong>热处理制度</strong><small>正火 + 回火，硬度 ≤ 197 HB</small></span><input class="input" id="ap-heat-${msg.id}" data-ap="heat" type="text" value="${esc(v.heat || '正火 + 回火，硬度 ≤ 197 HB')}"></label>
          <label class="missingedit__row" for="ap-ndt-${msg.id}"><span class="srchip srchip--violet">P-06</span><span class="missingedit__label"><strong>NDT 抽检比例</strong><small>对接焊缝检测比例</small></span><span class="selectwrap missingedit__select"><select id="ap-ndt-${msg.id}" data-ap="ndt">${ndtOptions.map(o => `<option ${o === (v.ndt || ndtOptions[0]) ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>${svg('chevron', 'selectwrap__icon')}</span></label>
          <label class="missingedit__row" for="ap-ra-${msg.id}"><span class="srchip srchip--violet">P-05</span><span class="missingedit__label"><strong>密封面粗糙度</strong><small>阀座密封面最终加工要求</small></span><input class="input" id="ap-ra-${msg.id}" data-ap="ra" type="text" value="${esc(v.ra || 'Ra 0.8 μm')}"></label>
        </div>
        <div class="field"><label for="ap-reviewer-${msg.id}">确认人</label><input class="input" id="ap-reviewer-${msg.id}" data-ap="reviewer" type="text" value="${esc(v.reviewer || '张工')}" autocomplete="off"></div>
        <div class="field"><label for="ap-note-${msg.id}">备注（可选）</label><textarea class="input textarea" id="ap-note-${msg.id}" data-ap="note" rows="2">${esc(v.note || '')}</textarea></div>
        <label class="check"><input type="checkbox" data-ap="ack" ${v.ack ? 'checked' : ''}><span>我已核对 12 道工序及来源，确认可进入工艺冻结。</span></label>
      </div>
      <div class="approvalcard__foot">
        <span class="help">确认前路线不会冻结。</span>
        <button type="button" class="btn" data-act="dismiss-approval" data-msg="${msg.id}">取消</button>
        <button type="submit" class="btn btn--primary" ${v.ack ? '' : 'disabled'}>确认并冻结</button>
      </div>
    </form>`;
  }

  /* ------------------------------- run answers ------------------------------ */

  function answersForChecks(job) {
    const warns = job.report.checks.filter(c => c.severity === 'warn');
    return warns;
  }

  function postAnswer(job, html, blocks = []) {
    addAssistant(job, html, blocks);
    renderChat();
    renderSidebar();
  }

  function proposalBlocks() {
    return [
      quickBlock([
        { label: '用推荐工况开始', act: 'start-default', primary: true, icon: 'play' },
        { label: '50% 开度', act: 'start-opening', opening: 50 },
        { label: '自定义工况', act: 'custom-cfd' },
        { label: '先看图纸问题', q: '这张图有什么问题？' }
      ])
    ];
  }

  function appendCfdProposal(job) {
    const p = baseParams(job);
    job.awaitingCfd = true;
    addAssistant(job, `可以。按图纸 <strong>${esc(D.SAMPLE.valve.dn)} / ${esc(D.SAMPLE.valve.pn)}</strong>，我先用一组推荐工况跑：水 20°C、${num(p.flow, 0)} m³/h、出口 ${num(p.outletPressure, 2)} MPa、允许 ΔP ${num(p.dpAllow, 1)} kPa、vmax ${num(p.vmaxAllow, 1)} m/s、开度 ${num(p.opening, 0)}%。<br>你也可以直接说：水，180 方，出口 0.3 MPa，开度 50%。`, proposalBlocks());
  }

  function postCfdProposal(job) {
    appendCfdProposal(job);
    renderChat();
  }

  function postCfdAnswer(job) {
    const cfd = job.report.cfd;
    if (!cfd || cfd.status !== 'ok') { postCfdProposal(job); return; }
    const m = cfd.metrics;
    const p = cfd.params;
    const rows = [
      ['压降 ΔP', `${num(m.deltaP, 1)} kPa`, `≤ ${num(p.dpAllow, 1)} kPa`],
      ['流量系数 Kv', `${num(m.kv, 0)} m³/h`, '水 · 1 bar 压降'],
      ['最大流速 vmax', `${num(m.vmax, 2)} m/s`, `≤ ${num(p.vmaxAllow, 1)} m/s`],
      ['最低压力 pmin', `${num(m.pmin, 1)} kPa`, `≥ ${num(cfd.limits.pmin, 1)} kPa`],
      ['汽蚀指数 σ', `${num(m.sigma, 1)}`, '≥ 1.5']
    ];
    const html = `当前结果：<strong>${esc(cfd.verdict.label)}</strong>。工况是水 ${num(p.temp, 0)}°C、${num(p.flow, 1)} m³/h、出口 ${num(p.outletPressure, 2)} MPa、开度 ${num(p.opening, 0)}%。${cfd.verdict.feasible ? '' : `<br>${esc(cfd.verdict.failures.join('；'))}。`}`;
    addAssistant(job, html, [
      { type: 'table', title: '水力指标', chip: cfd.verdict.feasible ? '通过' : '超限', chipClass: cfd.verdict.feasible ? 'chip--good' : 'chip--bad', head: ['指标', '结果', '判定'], rows: rows.map(r => r.map(c => esc(c))) },
      quickBlock([
        { label: '打开报告 CFD', act: 'open-cfd', icon: 'gauge' },
        { label: '重算 CFD', act: 'rerun-form', icon: 'refresh' },
        { label: '开度 50% 会怎样？', q: '开度降到 50% 会怎样？' },
        { label: '能直接制造吗？', q: '这个结果能直接用于制造吗？' }
      ])
    ]);
    renderChat();
  }

  function whyAnswer(job, cfd) {
    const checks = cfd.checks.map(c => `<span class="vcheck vcheck--${c.ok ? 'ok' : 'fail'}">${svg(c.ok ? 'check-circle' : 'xcircle')}${esc(c.text)}</span>`).join('');
    const html = cfd.verdict.feasible
      ? `判定看四项：压降、最大流速、最低压力和汽蚀指数。这版全部通过。<div class="verdict__checks">${checks}</div>`
      : `这版没有全部通过：<div class="verdict__checks">${checks}</div>`;
    addAssistant(job, html, [
      quickBlock([
        { label: '打开 CFD 指标', act: 'open-cfd' },
        { label: '最大流速在哪里？', q: '最大流速出现在哪里？' },
        { label: '开度 50% 会怎样？', q: '开度降到 50% 会怎样？' }
      ])
    ]);
    renderChat();
  }

  function whatIfAnswer(job, opening) {
    const cfd = job.report.cfd;
    if (!cfd || cfd.status !== 'ok') {
      addAssistant(job, `还没跑水力。要按 <strong>${num(opening, 0)}% 开度</strong>跑一版吗？`, [
        quickBlock([
          { label: `用 ${num(opening, 0)}% 开度开始`, act: 'start-opening', opening, primary: true },
          { label: '用推荐工况开始', act: 'start-default' },
          { label: '先看图纸问题', q: '这张图有什么问题？' }
        ])
      ]);
      renderChat();
      return;
    }
    const p = { ...(job.params || baseParams(job)), opening };
    const est = mockCfd(p);
    const m = est.metrics;
    const rows = [
      ['压降 ΔP', `${num(m.deltaP, 1)} kPa`, `${num(job.report.cfd.metrics.deltaP, 1)} kPa`],
      ['最大流速', `${num(m.vmax, 2)} m/s`, `${num(job.report.cfd.metrics.vmax, 2)} m/s`],
      ['流量系数 Kv', `${num(m.kv, 0)} m³/h`, `${num(job.report.cfd.metrics.kv, 0)} m³/h`],
      ['最低压力', `${num(m.pmin, 1)} kPa`, `${num(job.report.cfd.metrics.pmin, 1)} kPa`]
    ];
    const estSentence = `按当前 Mock 公式估算，开度 <strong>${num(opening, 0)}%</strong> 时：ΔP ≈ ${num(m.deltaP, 1)} kPa，vmax ≈ ${num(m.vmax, 2)} m/s，Kv ≈ ${num(m.kv, 0)}，pmin ≈ ${num(m.pmin, 1)} kPa。`;
    const warn = est.verdict.feasible ? '<br>按当前阈值，这版仍会通过。' : `<br>按当前阈值，这版会<strong>不可行</strong>：${esc(est.verdict.failures.join('；'))}。`;
    addAssistant(job, `${estSentence}${warn}<br>这是估算，实际以重算结果为准。`, [
      { type: 'table', title: `开度 ${num(opening, 0)}% 估算`, chip: '估算', head: ['指标', '估算值', '当前值'], rows: rows.map(r => r.map(c => esc(c))) },
      quickBlock([
        { label: `用 ${num(opening, 0)}% 重算`, act: 'rerun-opening', opening, primary: true },
        { label: '看当前结果', act: 'open-cfd' }
      ])
    ]);
    renderChat();
  }

  function processSummaryHTML(job) {
    const rows = job.report.process.rows;
    const review = job.report.process.review;
    const missing = rows.filter(r => r.status === 'missing');
    return { rows, review, missing };
  }

  function answerMaterials(job) {
    const ex = job.report.extraction;
    addAssistant(job, `材料主要来自明细栏和技术要求；阀体 WCB / 密封面 13Cr 的匹配依据见 ${cite('kb-12234-4-2')}。`, [
      {
        type: 'table',
        title: '材料与明细',
        chip: `${ex.bom.length} 项`,
        head: ['序号', '零件', '材料', '数量'],
        rows: ex.bom.map(b => [b.no, esc(b.name), esc(b.material), b.qty])
      },
      quickBlock([
        { label: '看尺寸', q: '关键尺寸是多少？' },
        { label: '看校验问题', q: '这张图有什么问题？' },
        { label: '打开图纸', act: 'open-drawing' }
      ])
    ]);
    renderChat();
  }

  function answerDims(job) {
    const dims = job.report.extraction.dimensions;
    addAssistant(job, `关键尺寸如下。注意 <strong>D1 Ø240 没有标公差</strong>，是三项待确认之一。`, [
      {
        type: 'table',
        title: '尺寸标注',
        head: ['代号', '名称', '标注值', '备注'],
        rows: dims.map(d => [esc(d.code), esc(d.name), esc(d.value), d.status === 'warn' ? '<span class="srchip srchip--warn">缺公差</span>' : ''])
      },
      quickBlock([
        { label: '法兰是什么标准？', q: '法兰是什么标准？' },
        { label: '打开图纸', act: 'open-drawing' },
        { label: '这张图有什么问题？', q: '这张图有什么问题？' }
      ])
    ]);
    renderChat();
  }

  function answerStandards(job) {
    const ex = job.report.extraction;
    const [s1, s2] = ex.valve.standards;
    addAssistant(job, `图纸引用了 <strong>${esc(s1)}</strong>${cite('kb-12234-5-3')} 和 <strong>${esc(s2)}</strong>${cite('kb-13927-6-1')}：前者对应阀门结构，后者对应压力试验。法兰为 <strong>${esc(ex.valve.flange)}</strong>（DN150 / PN16）；结构长度 L280 与我按 GB/T 12221 的短系列校核一致。<br>图纸本身没有注设计温度和介质。`, quickBlock([
      { label: '看压力等级', q: '压力等级是多少？' },
      { label: '看试验要求', q: '压力试验怎么做？' },
      { label: '打开校验', act: 'open-checks' }
    ]));
    renderChat();
  }

  function answerBom(job) {
    const ex = job.report.extraction;
    addAssistant(job, `明细栏共 <strong>${ex.bom.length} 项</strong>零件，图中 1–9 号标注一一对应。`, [
      {
        type: 'table',
        title: '明细栏',
        head: ['序号', '名称', '材料', '数量'],
        rows: ex.bom.map(b => [b.no, esc(b.name), esc(b.material), b.qty])
      },
      quickBlock([
        { label: '材料是什么？', q: '材料是什么？' },
        { label: '打开图纸', act: 'open-drawing' }
      ])
    ]);
    renderChat();
  }

  function answerChecks(job) {
    const warns = answersForChecks(job);
    const html = `9 项规则里，<strong>6 项通过、3 项待确认</strong>。<ul>${warns.map(w => `<li><strong>${esc(w.title)}</strong> — ${esc(w.detail)}</li>`).join('')}</ul>这些不阻断 CFD，但工艺冻结前要处理。`;
    addAssistant(job, html, [
      quickBlock([
        { label: '生成工艺路线', q: '生成工艺路线。' },
        { label: '打开校验', act: 'open-checks' },
        { label: '能直接制造吗？', q: '这个结果能直接用于制造吗？' }
      ])
    ]);
    renderChat();
  }

  function missingCite(r) {
    if (r.missingKey === 'heat') return cite('rule-r07');
    if (r.missingKey === 'ndt') return cite('rule-r09');
    if (r.missingKey === 'ra') return cite('rule-r11');
    return '';
  }

  function answerProcess(job) {
    const { rows, review, missing } = processSummaryHTML(job);
    const flow = rows.map(r => `<span>${esc(r.name)}</span>`).join('');
    if (review.status === 'confirmed') {
      addAssistant(job, `工艺路线已由 <strong>${esc(review.reviewer || '工艺工程师')}</strong> 于 ${esc(dateTime(review.confirmedAt))} 确认，3 项缺失已补充。`, [
        { type: 'note', text: `确认记录：${esc(review.note || '无备注')}。路线已冻结，但仍需按图纸与标准执行。` },
        quickBlock([{ label: '打开工艺路线', act: 'open-process' }, { label: '能直接制造吗？', q: '这个结果能直接用于制造吗？' }])
      ]);
      renderChat();
      return;
    }
    addAssistant(job, `我按图纸、规则库和标准生成了 <strong>${rows.length} 道工序</strong>，其中 ${missing.length} 项信息缺失：<ul>${missing.map(r => `<li><strong>${esc(r.missingLabel)}</strong> — ${esc(r.param)} ${missingCite(r)}</li>`).join('')}</ul>确认后才会冻结路线。`, [
      { type: 'note', text: `<div class="processflow">${flow}</div>` },
      quickBlock([
        { label: '确认工艺', act: 'confirm-process', primary: true, icon: 'check' },
        { label: '看规范依据', q: '热处理和 NDT 的规范依据是什么？' },
        { label: '找相似案例', q: '有没有类似的 DN150 案例？' }
      ])
    ]);
    renderChat();
  }

  function knowledgeTopic(text) {
    if (/热处理|正火|回火|硬度/.test(text) && /ndt|无损|探伤|rt\b/i.test(text)) {
      return {
        ids: ['rule-r07', 'rule-r09', 'kb-12234-4-2'],
        lead: '热处理和 NDT 分别看演示工艺规则 <strong>R-07</strong> 与 <strong>R-09</strong>',
        body: '热处理：WCB 粗加工后正火 + 回火，硬度 ≤ 197 HB；NDT：对接焊缝按合同比例做 RT，无合同要求时演示默认 20%。标准侧只要求材料、密封面与介质和压力等级相适应。',
        current: '当前工艺路线把热处理制度、NDT 抽检比例都列为缺失项，确认时会写入 process.review。'
      };
    }
    if (/热处理|正火|回火|硬度/.test(text)) {
      return {
        ids: ['rule-r07', 'kb-12234-4-2'],
        lead: '热处理主要看演示工艺规则 <strong>R-07</strong>',
        body: 'WCB 阀体在粗加工后安排正火 + 回火，硬度 ≤ 197 HB。标准侧只要求材料与介质、温度、压力等级相适应，没有直接给出这张图的硬度值。',
        current: '当前工艺路线第 30 步仍把“热处理制度”列为缺失项，确认时会写入 process.review。'
      };
    }
    if (/ndt|无损|探伤|rt\b/i.test(text)) {
      return {
        ids: ['rule-r09'],
        lead: 'NDT 比例主要看演示工艺规则 <strong>R-09</strong>',
        body: '对接焊缝按合同比例做 RT；没有合同要求时，演示默认 20% 抽检，发现超标缺陷时加倍复检。标准本身不会替你定这张图的抽检比例。',
        current: '当前路线第 60 步仍缺“NDT 抽检比例”，需要工艺工程师确认。'
      };
    }
    if (/材料|材质|wcb|13cr|2cr13/i.test(text)) {
      return {
        ids: ['kb-12234-4-2'],
        lead: '材料主要由 <strong>GB/T 12234</strong> 和图纸明细决定',
        body: 'WCB 阀体适用于常规水/蒸汽工况，13Cr 密封面堆焊与介质相容性需要按实际介质复核。',
        current: '图纸为 WCB + 13Cr，规则 M-01 判定与 PN16 / DN150 匹配。'
      };
    }
    if (/粗糙度|ra\b|研磨|密封面/i.test(text)) {
      return {
        ids: ['rule-r11', 'kb-12234-6-2'],
        lead: '密封面粗糙度主要看演示工艺规则 <strong>R-11</strong>',
        body: '密封面最终 Ra 0.4–0.8 μm，着色检查覆盖不少于 80%；标准侧要求密封面平整、无裂纹和气孔，并与介质相容。',
        current: '当前路线第 50 步仍缺“密封面粗糙度”，默认建议 Ra 0.8 μm。'
      };
    }
    if (/压力试验|试压|壳体|密封试验/.test(text)) {
      return {
        ids: ['kb-13927-6-1'],
        lead: '压力试验按 <strong>GB/T 13927</strong> 的要求',
        body: '壳体强度试验 1.5×PN，密封试验 1.1×PN，保压不少于 5 min。',
        current: '工艺路线第 80 步已经引用这条依据；数值仍需按合同和实际规范版本核对。'
      };
    }
    if (/结构长度|l280|面到面|法兰尺寸/i.test(text)) {
      return {
        ids: ['kb-12234-5-3'],
        lead: '结构长度主要看 <strong>GB/T 12234</strong> 和图纸标注',
        body: 'DN150 闸阀按短系列选用，结构长度应与法兰型式和压力等级匹配。',
        current: '这张图标注 L280，规则 D-02 校核通过；当前分析没有把 L280 直接带入 CFD 几何。'
      };
    }
    if (/铭牌|标识|标志/.test(text)) {
      return {
        ids: ['kb-12220-7-1'],
        lead: '铭牌与标识按 <strong>GB/T 12220</strong>',
        body: '铭牌应标注公称尺寸、公称压力、材料、流向和制造厂信息。',
        current: '工艺路线第 100 步已经引用这条依据。'
      };
    }
    return {
      ids: ['kb-12234-4-2', 'rule-r07'],
      lead: '我先按这张图出现的标准与工艺规则查找',
      body: '这张图涉及 GB/T 12234 的材料与结构、R-07 的热处理，以及 R-09 / R-11 的 NDT 与粗糙度。',
      current: '你可以直接问某个条款，或点下面的依据查看版本和适用范围。'
    };
  }

  function knowledgeNoHit(job, text) {
    addAssistant(job, `知识库未收录与“${esc(text.trim())}”直接匹配的条款。我不会补写条款号或标准原文。可以换一个关键词，或先把授权规范入库再检索。`, [
      quickBlock([
        { label: '打开知识库', act: 'open-knowledge', primary: true, icon: 'doc' },
        { label: '看相似案例', q: '有没有类似的 DN150 案例？' }
      ])
    ]);
    renderChat();
  }

  function knowledgeHitHTML(hits) {
    const ids = registerKnowledgeHits(hits);
    const rows = hits.map(hit => {
      const id = hit.id || `${hit.doc_id}:${hit.chunk_id}`;
      const label = hit.kind === 'rule'
        ? String(hit.doc_id).replace(/^rule-r?/i, 'R-').toUpperCase()
        : `${hit.standard} §${hit.clause}`;
      return `<button type="button" class="kbhit" data-cite="${esc(id)}">
        <span class="kbhit__label">${esc(label)}</span>
        <span class="kbhit__meta">${esc(hit.title)} · ${esc(hit.version)} · 生效 ${esc(hit.effective_date)}</span>
        <span class="kbhit__text">${esc(hit.excerpt || hit.text || '')}</span>
      </button>`;
    }).join('');
    return { ids, rows };
  }

  function knowledgeBlocks(extraNote) {
    return [
      { type: 'note', text: `${extraNote || ''}检索结果只做解释和引用，不改变工艺路线或 CFD 判定；条款是否适用于当前图纸仍由工艺工程师确认。` },
      quickBlock([
        { label: '确认工艺', act: 'confirm-process', primary: true, icon: 'check' },
        { label: '找相似案例', q: '有没有类似的 DN150 案例？' },
        { label: '打开知识库', act: 'open-knowledge' }
      ])
    ];
  }

  function renderKnowledgeAnswer(job, result) {
    const hits = result.hits || [];
    const { ids, rows } = knowledgeHitHTML(hits);
    const warning = result.grounded === false
      ? '<br><strong>回答未通过引用校验，以下是知识库原始命中条款。</strong>'
      : '';
    addAssistant(job, `${esc(result.answer || '').replace(/\n/g, '<br>')}${warning}${sourceBar(ids)}<div class="kbhits">${rows}</div>`,
      knowledgeBlocks(''));
    renderChat();
  }

  function renderKnowledgeHits(job, hits) {
    const { ids, rows } = knowledgeHitHTML(hits);
    addAssistant(job, `我在知识库里检索到 ${hits.length} 条相关条款，按相关度排序。${sourceBar(ids)}<div class="kbhits">${rows}</div>`,
      knowledgeBlocks(''));
    renderChat();
  }

  async function answerKnowledge(job, text) {
    const api = API();
    if (!api) {
      fallbackKnowledgeAnswer(job, text);
      return;
    }
    const pending = addAssistant(job, '', [{ type: 'typing', text: '正在检索知识库…' }]);
    renderChat();
    try {
      const result = await api.answerKnowledge(text, { k: 6, publicOnly: true });
      if (!job.messages.includes(pending)) return;
      job.messages = job.messages.filter(m => m !== pending);
      if (!result.hits || !result.hits.length) {
        knowledgeNoHit(job, text);
        return;
      }
      renderKnowledgeAnswer(job, result);
    } catch (err) {
      if (isAuthError(err)) {
        if (job.messages.includes(pending)) job.messages = job.messages.filter(m => m !== pending);
        doLogout();
        return;
      }
      try {
        const { hits } = await api.searchKnowledge(text, { k: 6, publicOnly: true });
        if (!job.messages.includes(pending)) return;
        job.messages = job.messages.filter(m => m !== pending);
        if (!hits || !hits.length) {
          knowledgeNoHit(job, text);
          return;
        }
        renderKnowledgeHits(job, hits);
      } catch (searchErr) {
        if (!job.messages.includes(pending)) return;
        job.messages = job.messages.filter(m => m !== pending);
        if (isAuthError(searchErr)) {
          doLogout();
          return;
        }
        fallbackKnowledgeAnswer(job, text, searchErr.message);
      }
    }
  }

  function fallbackKnowledgeAnswer(job, text, reason = '') {
    const topic = knowledgeTopic(text);
    const prefix = reason ? `知识库接口暂时不可用（${esc(reason)}），先按演示条目回答。<br>` : '';
    addAssistant(job, `${prefix}${topic.lead}：${topic.body}<br>${topic.current}${sourceBar(topic.ids)}`, [
      { type: 'note', text: '演示知识条目：不是标准原文，不展示全文；依据只做解释和引用，不改变工艺路线或 CFD 判定。' },
      quickBlock([
        { label: '确认工艺', act: 'confirm-process', primary: true, icon: 'check' },
        { label: '找相似案例', q: '有没有类似的 DN150 案例？' },
        { label: '打开工艺路线', act: 'open-process' }
      ])
    ]);
    renderChat();
  }

  function answerCases(job, text) {
    const wants50 = /50|半开/.test(text);
    const wants100 = /全开|100/.test(text);
    const all = currentCases();
    let list = all;
    if (wants50) list = list.filter(c => Number(c.conditions.opening) === 50);
    else if (wants100) list = list.filter(c => Number(c.conditions.opening) === 100);
    if (!list.length) list = all;
    const ordered = list.slice().sort((a, b) => (b.similarity || 0) - (a.similarity || 0));
    const sourceLabel = state.kbCasesRemote ? '来自案例记忆' : '合成数据';
    addAssistant(job, `我找到 ${ordered.length} 个结构化的历史案例（${sourceLabel}），按相似度排序。它们只提供工况和结果作参考，不会改写当前图纸的结论。`, [
      { type: 'cases', ids: ordered.map(c => c.id) },
      { type: 'note', text: '案例数值来自历史运行；用“用此工况预填”只会填入工况，仍需重新运行当前计算。' },
      quickBlock([
        { label: '按当前图纸重算', act: 'rerun-form', primary: true, icon: 'refresh' },
        { label: '看规范依据', q: '热处理和 NDT 的规范依据是什么？' },
        { label: '打开 CFD', act: 'open-cfd' }
      ])
    ]);
    renderChat();
  }

  function answerManufacture(job) {
    const warns = answersForChecks(job);
    const { review, missing } = processSummaryHTML(job);
    const cfd = job.report.cfd;
    const hydro = cfd?.status === 'ok' ? `CFD 当前是<strong>${esc(cfd.verdict.label)}</strong>，但这只覆盖二维中截面的水力性能。` : 'CFD 还没有运行。';
    addAssistant(job, `还不能直接下发制造。${hydro}<br>图纸还有 ${warns.length} 项待确认，工艺路线还有 ${review.status === 'confirmed' ? 0 : missing.length} 项缺失信息。水力可行 ≠ 制造可行。`, [
      quickBlock([
        review.status !== 'confirmed' ? { label: '确认工艺', act: 'confirm-process', primary: true } : { label: '打开工艺路线', act: 'open-process' },
        { label: '打开校验', act: 'open-checks' },
        { label: '看设计边界', q: '这个分析有哪些边界和假设？' }
      ])
    ]);
    renderChat();
  }

  function answerPressure(job) {
    const v = job.report.extraction.valve;
    addAssistant(job, `公称压力 <strong>${esc(v.pn)}</strong>（1.6 MPa）。图纸没有标设计温度；当前水力演示按 20°C 水。温度升高时需要按材料降额重新校核，不能直接套用这组结果。`, quickBlock([
      { label: '看材料', q: '材料是什么？' },
      { label: '看试验要求', q: '压力试验怎么做？' }
    ]));
    renderChat();
  }

  function answerTest(job) {
    addAssistant(job, `技术要求 #3 要求按 <strong>GB/T 13927</strong>${cite('kb-13927-6-1')} 做壳体强度与密封试验。工艺建议排的是：壳体 <strong>1.5×PN</strong>、密封 <strong>1.1×PN</strong>、保压 5 min。`, quickBlock([
      { label: '打开工艺路线', act: 'open-process' },
      { label: '能直接制造吗？', q: '这个结果能直接用于制造吗？' }
    ]));
    renderChat();
  }

  function answerSurface(job) {
    addAssistant(job, `图纸没有规定表面处理；工艺选项默认环氧涂层 80–120 μm（外表面）。如果介质或环境有特殊要求，需要你补充。`, quickBlock([{ label: '打开工艺路线', act: 'open-process' }]));
    renderChat();
  }

  function answerWeight(job) {
    addAssistant(job, `图纸没有标注重量，明细栏也只给材料与数量、没有单重。要估算重量需要零件图或三维模型，不能从这张总装图可靠推出。`, quickBlock([
      { label: '看明细栏', q: '明细栏有哪些零件？' },
      { label: '打开图纸', act: 'open-drawing' }
    ]));
    renderChat();
  }

  function answerMedium(job) {
    addAssistant(job, `图纸没有指定介质。WCB + 13Cr 适用于常规水/蒸汽等，但实际介质、温度和浓度需要你确认；当前演示按水 20°C。`, quickBlock([
      { label: '看材料', q: '材料是什么？' },
      { label: '算一下水力性能', q: '算一下水力性能。' }
    ]));
    renderChat();
  }

  function answerVmax(job) {
    const cfd = job.report.cfd;
    if (cfd?.status !== 'ok') { postCfdProposal(job); return; }
    addAssistant(job, `最大流速 <strong>${num(cfd.metrics.vmax, 2)} m/s</strong>，出现在阀座下游的收缩截面（x≈0.6L）。速度云图的峰值就在阀座出口附近。`, quickBlock([
      { label: '查看速度云图', act: 'open-cfd' },
      { label: '为什么水力可行？', q: '为什么判定水力可行？' }
    ]));
    renderChat();
  }

  function answerKv(job) {
    const cfd = job.report.cfd;
    if (cfd?.status !== 'ok') { postCfdProposal(job); return; }
    addAssistant(job, `当前流量系数 <strong>Kv ≈ ${num(cfd.metrics.kv, 0)} m³/h</strong>（水，1 bar 压降定义）。按 Q / √(ΔP_bar) 估算，会随开度与流量变化。`, quickBlock([
      { label: '看完整指标', act: 'open-cfd' },
      { label: '开度 50% 的 Kv？', q: '开度降到 50% 会怎样？' }
    ]));
    renderChat();
  }

  function answerMock(job) {
    addAssistant(job, `当前图纸抽取是 <strong>Mock</strong>：字段来自 GV-2026-0182 示例图纸，用来先把交互与报告链路走通。CFD 工具接口和追溯字段是真实结构，接入 Qwen3-VL-4B-Instruct + LoRA 后只替换 extract_drawing，不改对话和报告。`, quickBlock([
      { label: '看分析过程', act: 'open-trace' },
      { label: '这个分析有哪些边界？', q: '这个分析有哪些边界和假设？' }
    ]));
    renderChat();
  }

  function answerSecurity(job) {
    addAssistant(job, `图纸只在本地任务目录 <code>outputs/jobs/${esc(job.id)}/</code> 下处理，不上传外部服务、不进入训练；示例数据不含客户信息或访问令牌。`, quickBlock([{ label: '看分析过程', act: 'open-trace' }]));
    renderChat();
  }

  function answerBoundaries(job) {
    addAssistant(job, `适用边界：<ul><li>CFD 只做闸阀二维中截面、稳态、不可压、单相流动；</li><li>不含结构强度、磨损、振动与噪声；</li><li>工艺可行性由工艺工程师确认；</li><li>不替代型式试验或第三方认证。</li></ul>所以“水力可行”只说明这一个截面在这个工况下通过，不等于可以制造。`, quickBlock([
      { label: '打开 CFD 假设', act: 'open-cfd' },
      { label: '能直接制造吗？', q: '这个结果能直接用于制造吗？' }
    ]));
    renderChat();
  }

  function answerSummary(job) {
    addAssistant(job, `这是 <strong>${esc(D.SAMPLE.meta.drawingNo)}</strong>，${esc(D.SAMPLE.meta.valve)} 的装配图。你可以继续问材料、尺寸、标准、明细、校验问题或工艺路线。`, [
      { type: 'extract' },
      quickBlock([
        { label: '材料是什么？', q: '材料是什么？' },
        { label: '关键尺寸？', q: '关键尺寸是多少？' },
        { label: '这张图有什么问题？', q: '这张图有什么问题？' },
        { label: '算一下水力性能', q: '算一下水力性能。' }
      ])
    ]);
    renderChat();
  }

  function capabilities() {
    return `我可以基于图纸做这些事：<ul><li>回答图纸细节：阀型、材料、尺寸、标准、明细、校验问题；</li><li>生成工艺路线，标出来源与缺失信息，并请你人工确认；</li><li>按你的工况做二维 CFD：ΔP、Kv、vmax、pmin、σ；</li><li>在结果上继续追问，或按新开度重算。</li></ul>先上传一张图纸，或直接用示例图纸。`;
  }

  function noDrawingAnswer(job, text) {
    const t = text.trim();
    if (/制造|生产|下发|放行/.test(t)) {
      addAssistant(job, `不能直接制造。这里的分析分三层：图纸校验、工艺路线、CFD 水力。CFD 只验证二维中截面的水力性能，制造放行还要人工确认工艺并做压力试验。<br>没有任何一个“可行”会覆盖全部三层。`, [
        quickBlock([
          { label: '使用示例图纸走一遍', act: 'start-sample', primary: true, icon: 'doc' },
          { label: '看示例对话', act: 'open-demo' }
        ])
      ]);
      renderChat();
      return;
    }
    if (/你好|hi|hello|在吗|能做什么|怎么用|帮助/i.test(t)) {
      addAssistant(job, capabilities(), [quickBlock([{ label: '使用示例图纸', act: 'start-sample', primary: true }, { label: '看示例对话', act: 'open-demo' }])]);
      renderChat();
      return;
    }
    addAssistant(job, `先给我一张图纸吧。点击输入框左下角的 <strong>+</strong> 上传单页 PDF，或者直接用示例图纸。`, [
      quickBlock([
        { label: '使用示例图纸', act: 'start-sample', primary: true, icon: 'doc' },
        { label: '你能做什么？', q: '你能做什么？' }
      ])
    ]);
    renderChat();
  }

  function routeParams(params = {}) {
    const mapped = {};
    if (params.flow != null) mapped.flow = params.flow;
    if (params.outlet_pressure_mpa != null) mapped.outletPressure = params.outlet_pressure_mpa;
    if (params.opening_pct != null) mapped.opening = params.opening_pct;
    if (params.temperature_c != null) mapped.temp = params.temperature_c;
    return mapped;
  }

  function routeReportContext(job) {
    const cfd = job?.report?.cfd;
    if (!cfd) return null;
    return {
      status: job.status,
      cfd: { results: cfd.metrics || {}, verdict: cfd.verdict || {} }
    };
  }

  async function fetchRemoteIntent(job, text) {
    const api = API();
    if (!api || !state.me || state.me.id === 0) return null;
    const timeout = new Promise(resolve => setTimeout(() => resolve(null), 8000));
    const request = api.routeMessage(text, routeReportContext(job)).catch(() => null);
    return Promise.race([request, timeout]);
  }

  function applyRemoteIntent(job, text, intent) {
    if (!intent) return false;
    const params = routeParams(intent.params);
    const hasParams = Object.keys(params).length > 0;
    switch (intent.kind) {
      case 'start_cfd':
        if (!job.report) return false;
        if (anyRunningRun()) {
          addAssistant(job, '分析正在运行，完成后我会把结果贴在这里。你也可以在运行卡里停止。', []);
          renderChat();
          return true;
        }
        if (hasParams) startAnalysis(job, { ...baseParams(job), ...params });
        else if (job.awaitingCfd) startAnalysis(job, baseParams(job));
        else if (job.report.cfd?.status === 'ok') postCfdAnswer(job);
        else postCfdProposal(job);
        return true;
      case 'rerun':
        if (!job.report) return false;
        if (hasParams) startRerun(job, { ...(job.params || {}), ...params });
        else postRerunForm(job);
        return true;
      case 'ask_knowledge':
        answerKnowledge(job, text);
        return true;
      case 'confirm_process':
        if (!job.report) return false;
        postApproval(job);
        return true;
      case 'export':
        if (!job.report) return false;
        downloadJson(job);
        return true;
      case 'custom_plot':
        requestCustomPlot(job);
        return true;
      default:
        return false;
    }
  }

  function postRerunForm(job) {
    addAssistant(job, '调整开度、流量或网格后重算。其它工况保持不变。', [
      { type: 'toolform', kind: 'rerun', values: job.params || baseParams(job), submitted: false }
    ]);
    renderChat();
  }

  function routeLocal(job, text) {
    const t = text.trim();
    const cfd = job.report?.cfd;

    if (!job.report) { noDrawingAnswer(job, t); return; }

    // explicit commands
    if (/(打开|看|显示).*(报告|结果)/.test(t) && !/图纸问题|缺/.test(t)) {
      openArtifact(job, cfd?.status === 'ok' ? 'cfd' : 'drawing');
      addAssistant(job, `报告已打开，可以切换图纸 / 校验 / 工艺 / CFD / 过程 / JSON。`, []);
      renderChat();
      return;
    }
    if (/(打开|看|显示).*(图纸|图)/.test(t)) {
      openArtifact(job, 'drawing');
      postAnswer(job, `图纸已在报告里打开。你也可以继续问我图纸里的具体字段。`, []);
      return;
    }
    if (/(打开|看).*(校验|问题)/.test(t)) {
      openArtifact(job, 'checks');
      postAnswer(job, `校验结果已打开：${checksCounts(job).pass} 通过、${checksCounts(job).warn} 待确认。`, []);
      return;
    }
    if (/(打开|看).*(工艺|路线)/.test(t)) {
      openArtifact(job, 'process');
      postAnswer(job, `工艺路线已打开。${processCounts(job).missing} 项缺失信息需要人工确认。`, []);
      return;
    }
    if (/(打开|看).*(过程|轨迹|日志)/.test(t)) {
      openArtifact(job, 'trace');
      postAnswer(job, `分析过程已打开，包含工具调用、观察与判定。`, []);
      return;
    }
    if (/(导出|下载).*(json|报告)/i.test(t)) {
      downloadJson(job);
      postAnswer(job, `已导出 <code>${esc(job.id)}.json</code>，只包含示例数据和本次分析结果。`, []);
      return;
    }
    if (/确认后.*(改|修改)|还能改/.test(t)) {
      postApproval(job);
      return;
    }
    if (/确认.*工艺|工艺.*确认|冻结/.test(t)) {
      postApproval(job);
      return;
    }
    if (/重算|重新算|再算|rerun/i.test(t)) {
      const parsed = parseParams(t);
      if (parsed.params.opening != null || /^\s*重算\s*$/.test(t)) {
        if (parsed.params.opening != null) startRerun(job, { ...(job.params || {}), ...parsed.params });
        else postRerunForm(job);
      } else {
        startRerun(job, { ...(job.params || {}), ...parsed.params });
      }
      return;
    }

    if (/(案例|上次|以前|类似|历史|做过|同类|经验)/.test(t)) {
      answerCases(job, t);
      return;
    }
    if (/(条款|依据|规范|标准.*(要求|规定|怎么|多少|为什么|依据)|GB\/?T?\s*\d|JB\/?T?|API\s*\d|ASME|ISO\s*\d|热处理.*(要求|规定|依据)|NDT.*(要求|比例|依据)|粗糙度.*(要求|依据)|试验压力.*(标准|规定)|压力试验.*(标准|规定|依据))/i.test(t)) {
      answerKnowledge(job, t);
      return;
    }

    const parsed = parseParams(t);

    if (/能做什么|你会什么|能干嘛|帮助|怎么用/.test(t)) {
      addAssistant(job, capabilities(), [
        quickBlock([
          { label: '这张图有什么问题？', q: '这张图有什么问题？' },
          { label: '算一下水力性能', q: '算一下水力性能。' },
          { label: '生成工艺路线', q: '生成工艺路线。' }
        ])
      ]);
      renderChat();
      return;
    }
    if (/边界|假设|局限|可信|适用/.test(t)) { answerBoundaries(job); return; }
    if (/mock|模型|抽取|gpu|qwen|识别/i.test(t)) { answerMock(job); return; }
    if (/安全|上传|隐私|数据|本地/.test(t)) { answerSecurity(job); return; }
    if (/最大流速|峰值|vmax|速度最大/i.test(t)) { answerVmax(job); return; }
    if (/kv|流量系数/i.test(t)) { answerKv(job); return; }
    if (/为什么.*(可行|不可行)|判定/.test(t)) {
      if (cfd?.status !== 'ok') { postCfdProposal(job); return; }
      whyAnswer(job, cfd);
      return;
    }
    if (/(水力|cfd).*(多少|怎么样|如何|结果|性能)/i.test(t) && !/算|校核|重算/.test(t)) {
      if (cfd?.status === 'ok') postCfdAnswer(job); else postCfdProposal(job);
      return;
    }

    // analysis intent
    const asksAnalysis = /(算|校核|分析|跑|试算|开始|cfd|水力)/i.test(t) || parsed.any;
    if (asksAnalysis && !/为什么|在哪|是否|多少|能不能|吗|怎样|如何|哪些|什么/.test(t)) {
      if (anyRunningRun()) {
        addAssistant(job, `分析正在运行，完成后我会把结果贴在这里。你也可以在运行卡里停止。`, []);
        renderChat();
        return;
      }
      if (job.awaitingCfd || parsed.any) {
        startAnalysis(job, { ...baseParams(job), ...parsed.params });
        return;
      }
      if (/推荐|默认|常规/.test(t)) {
        startAnalysis(job, baseParams(job));
        return;
      }
      if (cfd?.status === 'ok') { postCfdAnswer(job); return; }
      postCfdProposal(job);
      return;
    }

    // what-if
    if (/开度/.test(t) && parsed.params.opening != null) {
      const op = parsed.params.opening;
      if (/重算|再算|重新/.test(t)) startRerun(job, { ...(job.params || {}), opening: op });
      else whatIfAnswer(job, op);
      return;
    }

    // drawing Q&A
    if (/材料|材质|什么钢|wcb|13cr|2cr13/i.test(t)) { answerMaterials(job); return; }
    if (/尺寸|长度|高度|外径|螺栓孔|中心圆|结构长度|法兰尺寸/.test(t)) { answerDims(job); return; }
    if (/法兰/.test(t)) { answerDims(job); return; }
    if (/标准|规范|gb\/t|gb\s*\d/i.test(t)) { answerStandards(job); return; }
    if (/零件|明细|bom|清单|几个零件/i.test(t)) { answerBom(job); return; }
    if (/问题|校验|错误|缺什么|待确认|不完整/.test(t)) { answerChecks(job); return; }
    if (/工艺|工序|加工|热处理|ndt|粗糙度/.test(t)) { answerProcess(job); return; }
    if (/制造|生产|下发|放行/.test(t)) { answerManufacture(job); return; }
    if (/压力|pn|温度|设计温度/.test(t)) { answerPressure(job); return; }
    if (/试验|试压|密封试验/.test(t)) { answerTest(job); return; }
    if (/表面|涂层|涂装/.test(t)) { answerSurface(job); return; }
    if (/重量|多重|质量/.test(t)) { answerWeight(job); return; }
    if (/介质|输送什么/.test(t)) { answerMedium(job); return; }
    if (/什么阀|型号|介绍|总结|摘要|这张图/.test(t)) { answerSummary(job); return; }

    addAssistant(job, `这张图纸的数据里没有直接答案。我目前能回答：图纸字段（材料、尺寸、标准、明细、校验问题、工艺建议），以及水力校核与重算。你也可以换个问法，或直接说“算一下水力性能”。`, [
      quickBlock([
        { label: '这张图有什么问题？', q: '这张图有什么问题？' },
        { label: '材料是什么？', q: '材料是什么？' },
        { label: '算一下水力性能', q: '算一下水力性能。' },
        { label: '生成工艺路线', q: '生成工艺路线。' }
      ])
    ]);
    renderChat();
  }

  function respond(job, text) {
    const typing = addAssistant(job, '', [{ type: 'typing' }]);
    renderChat();
    setTimeout(async () => {
      if (!job.messages.includes(typing)) return;
      const remote = job.report ? await fetchRemoteIntent(job, text) : null;
      if (!job.messages.includes(typing)) return;
      job.messages = job.messages.filter(m => m !== typing);
      if (remote && applyRemoteIntent(job, text, remote)) {
        renderChat();
        return;
      }
      routeLocal(job, text);
      renderChat();
    }, 420);
  }

  /* --------------------------------- report --------------------------------- */

  function statusStripHTML(job) {
    const cc = checksCounts(job);
    const pc = processCounts(job);
    const cfd = job.report.cfd;
    const running = job.status === 'running';
    const checkTone = cc.warn ? 'warn' : 'good';
    const procTone = pc.review.status === 'confirmed' ? 'good' : 'warn';
    let hydTone = 'muted';
    let hydValue = '未运行';
    let hydDetail = '在对话里开始';
    if (running) {
      hydTone = 'muted';
      hydValue = '计算中…';
      hydDetail = '在对话里查看进度';
    } else if (cfd?.status === 'ok') {
      hydTone = cfd.verdict.feasible ? 'good' : 'bad';
      hydValue = cfd.verdict.label;
      hydDetail = `ΔP ${num(cfd.metrics.deltaP, 1)} / ${num(cfd.params.dpAllow, 1)} kPa`;
    }
    const status = (tab, tone, icon, k, v, d) => `<button type="button" class="status status--${tone}" data-tab="${tab}">
      <span class="status__icon">${svg(icon)}</span>
      <span class="status__text"><span class="status__k">${k}</span><span class="status__v">${v}</span><span class="status__d">${d}</span></span>
      ${svg('chevron', 'status__arrow')}
    </button>`;
    return `<div class="statusstrip">
      ${status('checks', checkTone, cc.warn ? 'alert' : 'check-circle', '图纸校验', `${cc.pass} 通过 · ${cc.warn} 待确认`, `${cc.total} 项规则`)}
      ${status('process', procTone, pc.review.status === 'confirmed' ? 'check-circle' : 'route', '工艺路线', pc.review.status === 'confirmed' ? `${pc.total} 道 · 已确认` : `${pc.total} 道 · ${pc.missing} 项待补`, pc.review.status === 'confirmed' ? `${pc.review.reviewer || '已确认'}` : '人工确认后可冻结')}
      ${status('cfd', hydTone, hydTone === 'good' ? 'check-circle' : hydTone === 'bad' ? 'alert' : 'gauge', '水力判定', hydValue, hydDetail)}
    </div>`;
  }

  function tabsHTML(job) {
    const cc = checksCounts(job);
    const pc = processCounts(job);
    const tabs = [
      ['drawing', '图纸', ''],
      ['checks', '校验', cc.total],
      ['process', '工艺', pc.total],
      ['cfd', 'CFD', ''],
      ['trace', '过程', ''],
      ['json', 'JSON', '']
    ];
    return `<div class="tabs" role="tablist" aria-label="报告章节">
      ${tabs.map(([id, label, count]) => `<button type="button" class="tab" role="tab" id="tab-${id}" aria-controls="panel-${id}" aria-selected="${state.artifactTab === id}" tabindex="${state.artifactTab === id ? '0' : '-1'}" data-tab="${id}">${label}${count ? `<span class="tab__count">${count}</span>` : ''}</button>`).join('')}
    </div>`;
  }

  function reportHTML(job) {
    const ex = job.report.extraction;
    const meta = ex.meta;
    const panels = [
      ['drawing', panelDrawingHTML(job)],
      ['checks', panelChecksHTML(job)],
      ['process', panelProcessHTML(job)],
      ['cfd', panelCfdHTML(job)],
      ['trace', panelTraceHTML(job)],
      ['json', panelJsonHTML(job)]
    ];
    return `<div class="report">
      <div class="jobhead">
        <div class="jobhead__main">
          <div class="jobhead__eyebrow"><span class="mono">${esc(job.id)}</span><span class="chip chip--mock">Mock 抽取</span>${job.demo ? '<span class="chip chip--soft">示例</span>' : ''}${job.drawing?.kind === 'pdf' ? '<span class="chip chip--warn">示例字段</span>' : ''}</div>
          <h1>${esc(job.title)}</h1>
          <div class="jobhead__meta"><span>${job.drawing?.kind === 'pdf' ? `文件 ${esc(job.drawing.name)} · Mock 示例字段` : `图纸 ${esc(meta.drawingNo)} · ${esc(meta.format)} ${esc(meta.scale)} · Rev.${esc(meta.revision)}`}</span><span>创建 ${esc(dateTime(job.createdAt))}</span><span>模式：Mock</span></div>
        </div>
      </div>
      ${statusStripHTML(job)}
      <div class="statusnote">${svg('info')}<span><strong>单项水力结果 ≠ 制造放行</strong>。CFD 只覆盖二维中截面的水力性能；图纸校验与工艺确认仍需人工完成，不替代型式试验。</span></div>
      ${tabsHTML(job)}
      ${panels.map(([id, html]) => `<section class="panel" id="panel-${id}" role="tabpanel" aria-labelledby="tab-${id}" ${state.artifactTab === id ? '' : 'hidden'}>${html}</section>`).join('')}
    </div>`;
  }

  function panelDrawingHTML(job) {
    const ex = job.report.extraction;
    const meta = ex.meta;
    const isSample = job.drawing?.kind === 'sample';
    const imageSrc = isSample
      ? 'sample-drawing.svg'
      : job.apiId ? `/api/jobs/${job.apiId}/page.png` : null;
    const canSelect = !!(API() && job.apiId && job.report);
    const preview = imageSrc
      ? `<div class="paper-frame roi-stage" data-roi-stage><img src="${imageSrc}" alt="阀门图纸" data-img="drawing"><span class="zoomhint">${svg('expand')}点击放大</span><div class="roi-overlay" data-roi-overlay hidden><div class="roi-box" data-roi-box hidden></div></div></div>`
      : `<div class="pdfplaceholder"><div class="pdfplaceholder__inner">${svg('file')}<strong>${esc(job.drawing?.name || '上传图纸')}</strong><span>原始 PDF 仅本地保存 · Mock 抽取使用示例字段<br>已转换为 PNG 300 DPI（演示）</span></div></div>`;
    return `<div class="drawingbar">
        ${isSample
          ? `<span class="chip chip--soft">图号 ${esc(meta.drawingNo)}</span><span class="chip chip--soft">Rev.${esc(meta.revision)}</span><span class="chip chip--soft">${esc(meta.scale)}</span><span class="chip chip--soft">${esc(meta.format)}</span><span class="chip chip--mock">单页 · Mock 抽取</span>`
          : `<span class="chip chip--soft">${esc(job.drawing?.name || '上传文件')}</span><span class="chip chip--mock">Mock 使用示例字段</span>`}
        ${canSelect ? '<button type="button" class="quick" data-act="roi-select">框选流道</button>' : ''}
      </div>
      ${preview}
      <div class="viewerfoot"><span>${isSample ? `${esc(meta.title)} · ${esc(meta.date)} · ${esc(meta.sheet)}` : '原始文件仅本地保存，未上传外部服务'}</span><span>${isSample ? '点击图纸放大' : '抽取字段为示例'} · 仅内部使用</span></div>
      ${isSample ? '' : '<div class="mocknote">下方明细、尺寸、技术要求与校验结果均来自 GV-2026-0182 示例抽取，不代表该 PDF 的真实内容。</div>'}
      <div class="docgrid">
        <div class="panelcard">
          <div class="panelcard__head"><h3>明细栏</h3><span>${ex.bom.length} 项</span></div>
          <table class="table"><thead><tr><th>序号</th><th>零件</th><th>材料</th><th class="num">数量</th></tr></thead><tbody>
            ${ex.bom.map(b => `<tr><td class="mono">${b.no}</td><td>${esc(b.name)}</td><td>${esc(b.material)}</td><td class="num">${b.qty}</td></tr>`).join('')}
          </tbody></table>
        </div>
        <div class="sidestack">
          <div class="panelcard">
            <div class="panelcard__head"><h3>尺寸</h3><span>mm</span></div>
            <div class="panelcard__body"><ul class="dimlist">
              ${ex.dimensions.map(d => `<li class="dimrow ${d.status === 'warn' ? 'dimrow--warn' : ''}"><span class="dimrow__name"><span class="dimrow__code">${esc(d.code)}</span>${esc(d.name)}</span><span class="dimrow__val">${esc(d.value)}${d.note ? `<span class="dimrow__note">${esc(d.note)}</span>` : ''}</span></li>`).join('')}
            </ul></div>
          </div>
          <div class="panelcard">
            <div class="panelcard__head"><h3>技术要求</h3><span>${ex.notes.length} 条</span></div>
            <div class="panelcard__body"><ul class="noteslist">${ex.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul></div>
          </div>
        </div>
      </div>`;
  }

  function panelChecksHTML(job) {
    const checks = job.report.checks;
    const cc = checksCounts(job);
    const filtered = state.filter === 'pass' ? checks.filter(c => c.severity === 'pass') : state.filter === 'warn' ? checks.filter(c => c.severity === 'warn') : checks;
    const pc = processCounts(job);
    return `<div class="checkhead">
        <div class="filters" role="group" aria-label="筛选校验结果">
          <button type="button" class="filter" data-filter="all" aria-pressed="${state.filter === 'all'}">全部 ${cc.total}</button>
          <button type="button" class="filter" data-filter="pass" aria-pressed="${state.filter === 'pass'}">通过 ${cc.pass}</button>
          <button type="button" class="filter" data-filter="warn" aria-pressed="${state.filter === 'warn'}">待确认 ${cc.warn}</button>
        </div>
        <span class="section__hint">规则版本 v0.1 · 确定性校验</span>
      </div>
      <div class="checklist">
        ${filtered.map(c => `<div class="checkitem checkitem--${c.severity}">
          <span class="checkitem__icon">${svg(c.severity === 'pass' ? 'check' : 'alert')}</span>
          <div class="checkitem__body">
            <div class="checkitem__top"><strong>${esc(c.title)}</strong><span class="rulechip">${esc(c.rule)}</span></div>
            <p>${esc(c.detail)}</p>
            <div class="checkitem__meta"><span class="srchip srchip--info">${esc(c.source)}</span><span><b>期望</b> ${esc(c.expected)}</span><span><b>实际</b> ${esc(c.actual)}</span></div>
          </div>
        </div>`).join('')}
      </div>
      ${pc.review.status === 'confirmed'
        ? `<div class="missingcard is-done"><div class="missingcard__head"><span class="missingcard__title">${svg('check-circle')}工艺缺失信息已补充</span><span class="chip chip--good">已确认</span></div><div class="missingcard__body">${esc(pc.review.reviewer || '工艺工程师')} · ${esc(dateTime(pc.review.confirmedAt))}。图纸本身仍未标注，确认记录见工艺页。</div></div>`
        : `<div class="missingcard"><div class="missingcard__head"><span class="missingcard__title">${svg('alert')}${pc.missing} 项信息缺失</span><button type="button" class="btn btn--review" data-act="confirm-process">确认工艺</button></div><div class="missingcard__list">${job.report.process.missing.map(m => `<span class="missingpill"><b>P-${String(m.step).padStart(2, '0')}</b>${esc(m.label)}</span>`).join('')}</div><div class="missingcard__body">这些不阻断水力分析，但工艺冻结前必须补齐。</div></div>`}`;
  }

  function panelProcessHTML(job) {
    const rows = job.report.process.rows;
    const review = job.report.process.review;
    const pc = processCounts(job);
    const pending = review.status !== 'confirmed';
    const sourceChip = (s) => {
      const t = D.SOURCE_TYPES[s.type] || { label: s.type, tone: 'muted' };
      return `<span class="srchip srchip--${t.tone}">${esc(s.label)}</span>`;
    };
    const banner = pending
      ? `<div class="processbanner processbanner--pending"><span class="processbanner__icon">${svg('alert')}</span><div class="processbanner__body"><div class="processbanner__title">工艺路线待人工确认</div><p>${rows.length} 道工序 · ${pc.missing} 项缺失信息。确认前不冻结，也不会下发制造。</p></div><div class="processbanner__actions"><button type="button" class="btn btn--review" data-act="confirm-process">确认工艺</button></div></div>`
      : `<div class="processbanner processbanner--confirmed"><span class="processbanner__icon">${svg('check-circle')}</span><div class="processbanner__body"><div class="processbanner__title">工艺路线已确认 · ${esc(review.reviewer || '工艺工程师')}</div><p>${esc(dateTime(review.confirmedAt))}${review.note ? ` · ${esc(review.note)}` : ''}。缺失信息已补充，路线已冻结。</p></div></div>`;
    return `${banner}
      <div class="tablewrap" tabindex="0" aria-label="工艺路线表，可横向滚动">
        <table class="table ptable">
          <thead><tr><th>工序</th><th>工序名称</th><th>关键参数</th><th>来源</th><th>状态</th></tr></thead>
          <tbody>
            ${rows.map(r => `<tr class="${r.status === 'missing' ? 'is-missing' : ''}">
              <td class="stepcell">${r.step}</td>
              <td class="namecell">${esc(r.name)}</td>
              <td class="paramcell">${esc(r.param)}${r.status === 'filled' && r.filled ? `<span class="filledval">人工补充：${esc(r.filled)}</span>` : ''}</td>
              <td>${sourceChip(r.source)}</td>
              <td><span class="statuschip statuschip--${r.status}">${r.status === 'have' ? '已有' : r.status === 'missing' ? '待补充' : '已补充'}</span>${r.status === 'missing' && pending ? `<button type="button" class="fillbtn" data-act="confirm-process">补充</button>` : ''}</td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>
      <div class="sourcelist">
        <span class="sourcerow" style="color:var(--info-ink)"><i></i>图纸</span>
        <span class="sourcerow" style="color:var(--violet-ink)"><i></i>规则库</span>
        <span class="sourcerow" style="color:var(--good-ink)"><i></i>标准</span>
        <span class="sourcerow" style="color:var(--warn-ink)"><i></i>选项</span>
        <span class="sourcerow" style="color:var(--accent)"><i></i>人工</span>
      </div>
      <div class="boundarynote">${svg('info')}工艺路线是建议，必须由工艺工程师确认；确认前不下发制造。CFD 结果不改变工艺来源。</div>`;
  }

  function panelCfdHTML(job) {
    const cfd = job.report.cfd;
    const running = job.status === 'running';
    const runningNote = running ? `<div class="processbanner processbanner--pending is-inset"><span class="processbanner__icon">${svg('refresh')}</span><div class="processbanner__body"><div class="processbanner__title">${cfd?.status === 'ok' ? '正在重算 CFD' : '正在计算 CFD'}</div><p>结果完成后会自动更新。进度在对话的运行卡里。</p></div></div>` : '';
    if (!cfd || cfd.status !== 'ok') {
      return `${runningNote}<div class="emptycard"><span class="emptycard__icon">${svg('gauge')}</span><h3>还没有水力结果</h3><p>在对话里说“算一下水力性能”，我会先给一组推荐工况；也可以直接指定流量、出口压力和开度。</p><div class="cfdactions cfdactions--center"><button type="button" class="btn btn--primary" data-act="start-default">按推荐工况开始</button><button type="button" class="btn" data-act="custom-cfd">自定义工况</button></div></div>`;
    }
    const m = cfd.metrics || {};
    const p = cfd.params || baseParams(job);
    const v = cfd.verdict || {};
    const verdictState = v.state ||
      (v.feasible === true ? 'feasible' : v.feasible === false ? 'infeasible' : 'inconclusive');
    const feasible = verdictState === 'feasible';
    const inconclusive = verdictState === 'inconclusive';
    const verdictLabel = v.label ||
      (feasible ? '水力可行' : inconclusive ? '不确定/未收敛' : '水力超限');
    const failures = v.failures || v.reasons || [];
    const checks = cfd.checks || failures.map(text => ({ ok: false, text }));
    const images = cfd.images || {};
    const processConfirmed = processCounts(job).review.status === 'confirmed';
    return `${runningNote}
      <div class="verdict verdict--${feasible ? 'good' : inconclusive ? 'warn' : 'bad'}">
        <span class="verdict__icon">${svg(feasible ? 'check-circle' : inconclusive ? 'refresh' : 'alert')}</span>
        <div class="verdict__body">
          <div class="verdict__title">${esc(verdictLabel)}<span class="chip ${feasible ? 'chip--good' : inconclusive ? 'chip--warn' : 'chip--bad'}">${feasible ? '判据通过' : inconclusive ? '未收敛' : `${failures.length} 项超限`}</span></div>
          <p>${feasible ? '压降、流速与最低压力均在阈值内；σ 仅作参考。' : inconclusive ? '求解未收敛，本次结果不能判定可行；请检查网格/迭代或调整工况。' : esc(failures.join('；'))}</p>
          <div class="verdict__checks">${checks.map(c => `<span class="vcheck vcheck--${c.ok ? 'ok' : 'fail'}">${svg(c.ok ? 'check-circle' : 'xcircle')}${esc(c.text)}</span>`).join('')}</div>
          <div class="verdict__note"><strong>${feasible ? '水力可行 ≠ 制造可行。' : inconclusive ? '结论不确定，不能作为放行依据。' : '水力超限，需调整工况。'}</strong>${processConfirmed ? '工艺路线已人工确认' : '工艺路线仍需人工确认'}；CFD 不替代型式试验。</div>
        </div>
      </div>
      <div class="metrics">
        <div class="metric"><div class="metric__label">压降 ΔP</div><div class="metric__value">${num(m.deltaP, 1)}<small>kPa</small></div><div class="metric__meta"><span class="dot dot--ok"></span>≤ ${num(p.dpAllow, 1)} kPa</div></div>
        <div class="metric"><div class="metric__label">流量系数 Kv</div><div class="metric__value">${num(m.kv, 0)}<small>m³/h</small></div><div class="metric__meta">水 · 1 bar 压降</div></div>
        <div class="metric ${m.vmax > p.vmaxAllow ? 'metric--fail' : ''}"><div class="metric__label">最大流速</div><div class="metric__value">${num(m.vmax, 2)}<small>m/s</small></div><div class="metric__meta"><span class="dot ${m.vmax > p.vmaxAllow ? 'dot--bad' : 'dot--ok'}"></span>≤ ${num(p.vmaxAllow, 1)} m/s</div></div>
        <div class="metric ${m.pmin < cfd.limits.pmin ? 'metric--fail' : ''}"><div class="metric__label">最低压力</div><div class="metric__value">${num(m.pmin, 1)}<small>kPa</small></div><div class="metric__meta"><span class="dot ${m.pmin < cfd.limits.pmin ? 'dot--bad' : 'dot--ok'}"></span>≥ ${num(cfd.limits.pmin, 1)} kPa</div></div>
      </div>
      <div class="cfdfoot">
        <span class="chip chip--soft">σ ${num(m.sigma, 1)} · 无汽蚀风险</span>
        <span class="chip chip--soft">入口 ${num(m.inletV, 2)} m/s</span>
        <span class="chip chip--soft">开度 ${num(p.opening, 0)}%</span>
        <span class="chip chip--soft">${esc(D.MESH[p.mesh]?.label || '中')}网格</span>
        <span class="chip chip--mock">示例云图</span>
        <button type="button" class="btn" data-act="custom-plot">生成自定义图</button>
      </div>
      <div class="figs">
        <figure class="fig">
          <div class="fig__top"><strong>速度幅值 · 2D 中截面</strong><span class="fig__badge">示意 · 不随工况重绘</span></div>
          <button type="button" class="fig__btn" data-img="velocity" aria-label="放大速度云图"><img src="${images.velocity}" alt="闸阀中截面速度云图"></button>
          <figcaption class="fig__cap">峰值 ${num(m.vmax, 2)} m/s · 阀座下游 · 开度 ${num(p.opening, 0)}%</figcaption>
        </figure>
        <figure class="fig">
          <div class="fig__top"><strong>相对压力 · 2D 中截面</strong><span class="fig__badge">示意 · 不随工况重绘</span></div>
          <button type="button" class="fig__btn" data-img="pressure" aria-label="放大压力云图"><img src="${images.pressure}" alt="闸阀中截面相对压力云图"></button>
          <figcaption class="fig__cap">最低 -1.1 kPa · 阀座处 · 以出口为参考</figcaption>
        </figure>
        <figure class="fig fig--wide">
          <div class="fig__top"><strong>残差收敛 · simpleFoam</strong><span class="fig__badge">${num(cfd.solver.iterations, 0)} 步</span></div>
          <button type="button" class="fig__btn" data-img="residuals" aria-label="放大残差曲线"><img src="${images.residuals}" alt="simpleFoam 残差收敛曲线"></button>
          <figcaption class="fig__cap">各残差低于 1e-4 · 末次 8.4e-5 · kOmegaSST</figcaption>
        </figure>
      </div>
      <div class="solvegrid">
        <div class="panelcard"><div class="panelcard__head"><h3>求解设置</h3><span>OpenFOAM</span></div><table class="table solvetable"><tbody>
          <tr><td>求解器</td><td>${esc(cfd.solver.name)}</td></tr>
          <tr><td>湍流模型</td><td>${esc(cfd.solver.turbulence)}</td></tr>
          <tr><td>网格</td><td>${esc(cfd.solver.mesh)}</td></tr>
          <tr><td>迭代</td><td>${num(cfd.solver.iterations, 0)} 步 · 残差 ${esc(cfd.solver.residual)}</td></tr>
          <tr><td>介质</td><td>${esc(cfd.solver.fluid)}</td></tr>
          <tr><td>边界</td><td>入口 ${esc(cfd.solver.inlet)} · 出口 ${esc(cfd.solver.outlet)}</td></tr>
          <tr><td>运行</td><td>${esc(cfd.solver.time)}</td></tr>
        </tbody></table></div>
        <div class="panelcard"><div class="panelcard__head"><h3>假设与边界</h3><span>2D 中截面</span></div><div class="panelcard__body"><div class="assumptions">
          <div class="assumptioncol"><h4>计算假设</h4><ul>${(cfd.assumptions || []).map(a => `<li>${esc(a)}</li>`).join('')}</ul></div>
          <div class="assumptioncol"><h4>适用边界</h4><ul>${(cfd.boundaries || []).map(b => `<li>${esc(b)}</li>`).join('')}</ul></div>
        </div></div></div>
      </div>
      <div class="cfdactions">
        <button type="button" class="btn" data-act="rerun-form">${svg('refresh')}重算 CFD</button>
        <button type="button" class="btn btn--ghost" data-act="close-report">回到对话</button>
      </div>`;
  }

  function panelTraceHTML(job) {
    const trace = job.report.trace || [];
    const stageOrder = D.STAGES.map(s => s.id);
    const doneStages = new Set(trace.map(t => t.stage).filter(Boolean));
    const groups = stageOrder.map(id => ({ id, entries: trace.filter(t => t.stage === id) })).filter(g => g.entries.length);
    const total = job.report.duration || 0;
    return `<div class="runsummary">
        <div class="summaryitem"><span>任务</span><strong class="mono">${esc(job.id)}</strong></div>
        <div class="summaryitem"><span>模式</span><strong>Mock 抽取 · 示例</strong></div>
        <div class="summaryitem"><span>总用时</span><strong>${duration(total)}</strong></div>
        <div class="summaryitem"><span>输出目录</span><strong class="mono">outputs/jobs/${esc(job.id)}/</strong></div>
      </div>
      <div class="planflow">${PLAN_STEPS.map((s, i) => `<span>${doneStages.has(['convert','extract','checks','process','geometry','mesh','report'][i]) ? svg('check') : ''}${esc(s.label)}</span>`).join('')}</div>
      <div class="timeline">
        ${groups.map(g => {
          const label = STAGE_BY_ID(g.id);
          const first = g.entries[0];
          const last = g.entries[g.entries.length - 1];
          const dur = last.at - first.at;
          return `<section class="tstage">
            <span class="tstage__dot">${svg('check')}</span>
            <div class="tstage__head"><h3>${esc(label.label)}</h3><span class="tstage__time">${timeShort(first.at)} · ${dur > 20 ? duration(dur) : ''}</span></div>
            ${g.entries.map(e => {
              const tr = TTR[e.type] || ['记录', 'plan'];
              return `<div class="tentry"><span class="ttype ttype--${tr[1]}">${tr[0]}</span><div class="tentry__body"><strong>${esc(e.title)}</strong>${e.body ? `<p>${esc(e.body)}</p>` : ''}${e.raw && e.raw.length ? `<details class="rawout"><summary>工具输出 · ${e.raw.length} 行</summary><pre>${e.raw.map(esc).join('\n')}</pre></details>` : ''}</div></div>`;
            }).join('')}
          </section>`;
        }).join('')}
      </div>
      <details class="rawlog"><summary>完整运行日志 · ${job.report.log.length} 行</summary>
        <div class="console"><div class="console__head"><span class="dot"></span>outputs/jobs/${esc(job.id)}/</div><div class="console__body">${logHTML(job.report.log)}</div></div>
      </details>
      <div class="mocknote">当前 extract_drawing 为 Mock；接入 Qwen3-VL-4B-Instruct + LoRA 后保持同一工具签名与追溯字段。CFD 云图为示例资产。</div>`;
  }

  function panelJsonHTML(job) {
    const json = JSON.stringify(buildExport(job), null, 2);
    return `<div class="jsonbar"><div class="jsonbar__title">结果 JSON · 对接 /api/jobs/{id}/result</div><div class="jsonbar__actions"><button type="button" class="btn" data-act="copy-json">${svg('copy')}复制</button><button type="button" class="btn" data-act="download-json">${svg('download')}下载</button></div></div>
      <div class="codesurface"><pre>${highlightJson(json)}</pre></div>
      <div class="jsonfoot">${svg('lock')}仅包含示例数据，不含客户信息或访问令牌。完整字段见 report.json。</div>`;
  }

  function highlightJson(json) {
    return json.replace(/("(?:\\u[\da-fA-F]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, (match) => {
      let cls = 'j-num';
      if (/^"/.test(match)) cls = /:$/.test(match) ? 'j-key' : 'j-str';
      else if (/true|false/.test(match)) cls = 'j-bool';
      else if (/null/.test(match)) cls = 'j-null';
      return `<span class="${cls}">${esc(match)}</span>`;
    });
  }

  function buildExport(job) {
    const report = job.report;
    const cc = checksCounts(job);
    const pc = processCounts(job);
    return {
      schema_version: '0.1',
      mode: 'mock',
      job: {
        id: job.id,
        title: job.title,
        status: job.status,
        created_at: iso(job.createdAt),
        updated_at: iso(job.updatedAt),
        demo: !!job.demo
      },
      input: { drawing: job.drawing, params: job.params || report.params },
      extraction: report.extraction,
      checks: { summary: { total: cc.total, pass: cc.pass, warn: cc.warn, error: cc.error }, items: report.checks },
      process: { review: report.process.review, steps: report.process.rows, missing: report.process.missing },
      cfd: report.cfd?.status === 'ok' ? {
        status: 'ok',
        params: report.cfd.params,
        metrics: report.cfd.metrics,
        limits: report.cfd.limits,
        verdict: report.cfd.verdict,
        solver: report.cfd.solver,
        assumptions: report.cfd.assumptions,
        boundaries: report.cfd.boundaries,
        artifacts: { velocity: report.cfd.images.velocity, pressure: report.cfd.images.pressure, residuals: report.cfd.images.residuals }
      } : { status: report.cfd?.status || 'none' },
      trace: report.trace,
      artifacts: {
        output_dir: `outputs/jobs/${job.id}/`,
        drawing_png: `outputs/jobs/${job.id}/drawing/page-1.png`,
        report_json: `outputs/jobs/${job.id}/report.json`
      }
    };
  }

  function downloadJson(job) {
    if (!job?.report) { toast('还没有可导出的报告'); return; }
    downloadText(`${job.id}.json`, JSON.stringify(buildExport(job), null, 2));
    toast('已导出 JSON');
  }

  /* --------------------------------- artifact -------------------------------- */

  function renderArtifact(preserve = false) {
    const job = activeJob();
    if (!state.artifactOpen || !job?.report) {
      el.artifact.hidden = true;
      el.workspace.classList.remove('has-artifact');
      refreshReportBtn();
      return;
    }
    const top = el.artifactScroll.scrollTop;
    el.artifact.hidden = false;
    el.workspace.classList.add('has-artifact');
    el.artifactTitle.textContent = '分析报告';
    el.artifactJob.textContent = job.id;
    el.artifactBody.innerHTML = reportHTML(job);
    syncArtifactTabs();
    if (preserve) el.artifactScroll.scrollTop = top;
    refreshReportBtn();
  }

  function syncArtifactTabs() {
    $$('.tab', el.artifactBody).forEach(tab => {
      const active = tab.dataset.tab === state.artifactTab;
      tab.setAttribute('aria-selected', active ? 'true' : 'false');
      tab.tabIndex = active ? 0 : -1;
    });
    $$('.panel', el.artifactBody).forEach(panel => { panel.hidden = panel.id !== `panel-${state.artifactTab}`; });
  }

  function setArtifactTab(tab, focus = false) {
    state.artifactTab = tab;
    syncArtifactTabs();
    if (focus) {
      const btn = el.artifactBody.querySelector(`.tab[data-tab="${tab}"]`);
      if (btn) btn.focus();
    }
    el.artifactScroll.scrollTop = 0;
  }

  function openArtifact(job = activeJob(), tab = state.artifactTab) {
    if (!job?.report) { toast('先上传一张图纸'); return; }
    if (job.id !== state.activeId) {
      state.activeId = job.id;
      renderChat();
      renderSidebar();
    }
    state.artifactOpen = true;
    state.artifactTab = tab || 'drawing';
    renderArtifact();
    renderChat();
    refreshTopbar();
    el.artifactClose.focus({ preventScroll: true });
  }

  function openArtifactTab(job, tab) {
    if (!job?.report) { toast('还没有可打开的报告'); return; }
    if (job.id !== state.activeId) {
      state.activeId = job.id;
      state.artifactTab = tab;
      state.artifactOpen = true;
      renderChat();
      renderSidebar();
      renderArtifact();
    } else {
      if (!state.artifactOpen) {
        state.artifactOpen = true;
        state.artifactTab = tab;
        renderArtifact();
        renderChat();
      } else {
        setArtifactTab(tab);
      }
    }
    refreshTopbar();
    el.artifactClose.focus({ preventScroll: true });
  }

  function closeArtifact({ restoreFocus = true } = {}) {
    state.artifactOpen = false;
    el.artifact.hidden = true;
    el.workspace.classList.remove('has-artifact');
    refreshTopbar();
    if (restoreFocus) focusComposer();
  }

  function refreshReportBtn() {
    const job = activeJob();
    el.reportBtn.hidden = state.view !== 'chat' || !(job?.report) || state.artifactOpen;
  }

  function refreshTopbar() {
    const view = state.view;
    const job = activeJob();
    el.crumbCurrent.textContent = view === 'knowledge' ? '知识库' : view === 'users' ? '用户管理' : job ? job.title : '新对话';
    el.knowledgeBtn.classList.toggle('is-active', view === 'knowledge');
    if (view === 'knowledge') el.knowledgeBtn.setAttribute('aria-current', 'page');
    else el.knowledgeBtn.removeAttribute('aria-current');
    el.usersBtn.classList.toggle('is-active', view === 'users');
    if (view === 'users') el.usersBtn.setAttribute('aria-current', 'page');
    else el.usersBtn.removeAttribute('aria-current');
    refreshReportBtn();
  }

  /* ------------------------------ auth & users ------------------------------ */

  const ROLE_LABELS = { admin: '管理员', engineer: '工程师', viewer: '只读' };

  function roleLabel(role) {
    return ROLE_LABELS[role] || role || '未知';
  }

  function isAuthError(err) {
    return /login required|not authenticated/i.test(String(err?.message || ''));
  }

  function fmtDate(value) {
    if (!value) return '—';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '—';
    return date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
  }

  function updateUserUI() {
    const me = state.me;
    if (!me) return;
    el.userName.textContent = me.username;
    el.userRole.textContent = roleLabel(me.role);
    el.userAvatar.textContent = (me.username || '?').slice(0, 1);
    const isAdmin = me.role === 'admin';
    el.usersBtn.hidden = !isAdmin;
    el.kbIngest.hidden = !isAdmin;
    if (!isAdmin && state.view === 'users') showChatView();
  }

  function showLogin() {
    el.appRoot.hidden = true;
    el.authScreen.hidden = false;
    el.loginError.textContent = '';
    el.loginPass.value = '';
    requestAnimationFrame(() => el.loginUser.focus());
  }

  function enterApp(user) {
    state.me = user;
    el.authScreen.hidden = true;
    el.appRoot.hidden = false;
    updateUserUI();
    if (!state.booted) {
      state.booted = true;
      createDemo();
      restoreConversations();
      renderKnowledge();
      loadKnowledge({ quiet: true });
      renderSidebar();
      renderChat();
      refreshComposer();
      refreshTopbar();
      el.artifact.hidden = true;
      autoGrow();
    }
    focusComposer();
  }

  async function bootAuth() {
    const api = API();
    if (!api) {
      enterApp({ id: 0, username: '本地演示', role: 'admin', active: true });
      return;
    }
    try {
      const { user } = await api.me();
      enterApp(user);
    } catch {
      showLogin();
    }
  }

  async function submitLogin(e) {
    e.preventDefault();
    const api = API();
    if (!api) {
      el.loginError.textContent = '接口不可用：请通过 uvicorn 启动服务后再登录。';
      return;
    }
    const username = el.loginUser.value.trim();
    const password = el.loginPass.value;
    if (!username || !password) {
      el.loginError.textContent = '请输入用户名和密码。';
      return;
    }
    el.loginError.textContent = '';
    el.loginSubmit.disabled = true;
    el.loginSubmit.textContent = '登录中…';
    try {
      const { user } = await api.login(username, password);
      el.loginForm.reset();
      enterApp(user);
      toast(`欢迎，${user.username}`);
    } catch (err) {
      el.loginError.textContent = err.message || '登录失败';
    } finally {
      el.loginSubmit.disabled = false;
      el.loginSubmit.textContent = '登录';
    }
  }

  async function doLogout() {
    if (API()) {
      try { await API().logout(); } catch { /* session may already be gone */ }
    }
    state.me = null;
    state.users = [];
    state.jobs = [];
    state.activeId = null;
    state.attachment = null;
    state.artifactOpen = false;
    state.view = 'chat';
    state.booted = false;
    state.kbDocs = [];
    state.kbChunks = [];
    state.kbSources = {};
    state.kbCases = [];
    state.kbCasesRemote = false;
    state.kbRemote = false;
    state.kbIncludeInternal = false;
    state.kbQuery = '';
    state.kbKind = 'all';
    state.kbTab = 'standards';
    el.kbInternal.checked = false;
    el.kbCount.textContent = '8 条';
    el.artifact.hidden = true;
    el.knowledgePane.hidden = true;
    el.userPane.hidden = true;
    el.chatpane.hidden = false;
    showLogin();
  }

  function showChatView() {
    if (state.view === 'chat') return;
    state.view = 'chat';
    el.knowledgePane.hidden = true;
    el.userPane.hidden = true;
    el.chatpane.hidden = false;
    refreshTopbar();
  }

  function openKnowledge() {
    state.view = 'knowledge';
    if (state.artifactOpen) closeArtifact({ restoreFocus: false });
    el.chatpane.hidden = true;
    el.artifact.hidden = true;
    el.userPane.hidden = true;
    el.workspace.classList.remove('has-artifact');
    el.knowledgePane.hidden = false;
    renderKnowledge();
    loadKnowledge({ quiet: true });
    refreshTopbar();
    closeSidebar();
    requestAnimationFrame(() => {
      if (window.innerWidth > 900) el.kbSearch.focus({ preventScroll: true });
      else el.kbBack.focus({ preventScroll: true });
    });
  }

  function closeKnowledge() {
    showChatView();
    renderChat();
    refreshComposer();
    focusComposer();
  }

  async function loadUsers() {
    const api = API();
    if (!api) return;
    state.userLoading = true;
    renderUsers();
    try {
      const { users } = await api.listUsers();
      state.users = users || [];
    } catch (err) {
      if (isAuthError(err)) {
        doLogout();
        return;
      }
      toast(`用户列表加载失败：${err.message}`);
    } finally {
      state.userLoading = false;
      renderUsers();
    }
  }

  function renderUsers() {
    if (!el.userBody) return;
    const users = state.users;
    const admins = users.filter(user => user.role === 'admin' && user.active).length;
    const active = users.filter(user => user.active).length;
    el.userCount.textContent = `${users.length} 人`;
    el.userStats.innerHTML = `
      <div class="kbstat"><span>账号总数</span><strong>${state.userLoading ? '—' : users.length}</strong><small>含已禁用账号</small></div>
      <div class="kbstat"><span>启用账号</span><strong>${active}</strong><small>可登录工作台</small></div>
      <div class="kbstat"><span>管理员</span><strong>${admins}</strong><small>至少保留 1 个</small></div>
      <div class="kbstat"><span>会话</span><strong>Cookie</strong><small>HttpOnly · 12 小时</small></div>`;
    if (state.userLoading && !users.length) {
      el.userBody.innerHTML = `<tr><td colspan="6"><div class="kbempty">${svg('users')}<strong>正在读取账号…</strong><p>从 /api/users 加载用户列表。</p></div></td></tr>`;
      return;
    }
    if (!users.length) {
      el.userBody.innerHTML = `<tr><td colspan="6"><div class="kbempty">${svg('users')}<strong>还没有账号</strong><p>新建一个账号开始使用。</p></div></td></tr>`;
      return;
    }
    el.userBody.innerHTML = users.map(user => {
      const self = user.id === state.me?.id;
      const roleOptions = ['admin', 'engineer', 'viewer'].map(role =>
        `<option value="${role}"${role === user.role ? ' selected' : ''}>${roleLabel(role)}</option>`
      ).join('');
      return `<tr>
        <td><span class="kbdoc"><strong>${esc(user.username)}${self ? ' · 当前账号' : ''}</strong><small>${esc(roleLabel(user.role))}</small></span></td>
        <td><select class="userrole" data-user-role="${user.id}" ${self ? 'disabled' : ''} aria-label="修改 ${esc(user.username)} 的角色">${roleOptions}</select></td>
        <td><span class="chip ${user.active ? 'chip--good' : 'chip--warn'}">${user.active ? '启用' : '已禁用'}</span></td>
        <td>${esc(fmtDate(user.last_login_at))}</td>
        <td>${esc(fmtDate(user.created_at))}</td>
        <td><span class="userrowactions">
          <button type="button" class="linkbtn" data-user-reset="${user.id}">重置密码</button>
          ${self ? '' : `<button type="button" class="linkbtn" data-user-toggle="${user.id}">${user.active ? '禁用' : '启用'}</button>`}
        </span></td>
      </tr>`;
    }).join('');
  }

  function openUsers() {
    if (state.me?.role !== 'admin') {
      toast('只有管理员可以管理用户');
      return;
    }
    state.view = 'users';
    if (state.artifactOpen) closeArtifact({ restoreFocus: false });
    el.chatpane.hidden = true;
    el.artifact.hidden = true;
    el.workspace.classList.remove('has-artifact');
    el.knowledgePane.hidden = true;
    el.userPane.hidden = false;
    renderUsers();
    loadUsers();
    refreshTopbar();
    closeSidebar();
    requestAnimationFrame(() => {
      if (window.innerWidth > 900) el.userCreateBtn.focus({ preventScroll: true });
      else el.usersBack.focus({ preventScroll: true });
    });
  }

  function closeUsers() {
    showChatView();
    renderChat();
    refreshComposer();
    focusComposer();
  }

  function openUserDialog(mode, user = null) {
    state.userMode = mode;
    state.userTarget = user;
    el.userFormError.textContent = '';
    el.userForm.reset();
    if (mode === 'reset') {
      el.userDialogKicker.textContent = 'RESET PASSWORD';
      el.userDialogTitle.textContent = '重置密码';
      el.userDialogLead.textContent = `为 ${user?.username || '该用户'} 设置新密码。保存后该用户的现有会话会立即失效。`;
      el.userNameField.hidden = true;
      el.userRoleField.hidden = true;
      el.userUsername.required = false;
    } else {
      el.userDialogKicker.textContent = 'NEW ACCOUNT';
      el.userDialogTitle.textContent = '新建用户';
      el.userDialogLead.textContent = '创建一个可以登录工作台的账号。';
      el.userNameField.hidden = false;
      el.userRoleField.hidden = false;
      el.userUsername.required = true;
      el.userRoleSelect.value = 'viewer';
    }
    el.userPassword.value = '';
    if (typeof el.userDialog.showModal === 'function') {
      if (!el.userDialog.open) el.userDialog.showModal();
    } else {
      el.userDialog.setAttribute('open', '');
    }
    requestAnimationFrame(() => (mode === 'reset' ? el.userPassword : el.userUsername).focus({ preventScroll: true }));
  }

  function closeUserDialog() {
    if (el.userDialog.open) el.userDialog.close();
    else el.userDialog.removeAttribute('open');
  }

  async function submitUserForm(e) {
    e.preventDefault();
    const api = API();
    if (!api) {
      el.userFormError.textContent = '接口不可用：请通过 uvicorn 启动服务。';
      return;
    }
    const password = el.userPassword.value;
    if (!password) {
      el.userFormError.textContent = '请输入密码。';
      return;
    }
    el.userFormError.textContent = '';
    el.userSubmit.disabled = true;
    el.userSubmit.textContent = '保存中…';
    try {
      if (state.userMode === 'reset') {
        const target = state.userTarget;
        const { user } = await api.updateUser(target.id, { password });
        closeUserDialog();
        toast(`已重置 ${user.username} 的密码`);
        if (target.id === state.me?.id) {
          await doLogout();
          toast('密码已更新，请重新登录');
          return;
        }
      } else {
        const { user } = await api.createUser({
          username: el.userUsername.value.trim(),
          password,
          role: el.userRoleSelect.value
        });
        closeUserDialog();
        toast(`已创建用户 ${user.username}`);
      }
      await loadUsers();
    } catch (err) {
      el.userFormError.textContent = err.message;
    } finally {
      el.userSubmit.disabled = false;
      el.userSubmit.textContent = '保存';
    }
  }

  async function toggleUser(user) {
    const api = API();
    if (!api) return;
    try {
      await api.updateUser(user.id, { active: !user.active });
      toast(user.active ? `已禁用 ${user.username}` : `已启用 ${user.username}`);
      await loadUsers();
    } catch (err) {
      toast(err.message);
      await loadUsers();
    }
  }

  async function changeUserRole(user, role) {
    const api = API();
    if (!api) return;
    try {
      await api.updateUser(user.id, { role });
      toast(`已更新 ${user.username} 的角色`);
      await loadUsers();
    } catch (err) {
      toast(err.message);
      await loadUsers();
    }
  }

  /* ------------------------------- knowledge -------------------------------- */

  function kbMatchesDoc(k, q, kind) {
    if (kind === 'case') return false;
    if (kind === 'standard' && k.kind !== 'standard') return false;
    if (kind === 'rule' && k.kind !== 'rule') return false;
    if (!q) return true;
    return [k.docId, k.title, k.standard, k.clause, k.version, ...(k.tags || [])].join(' ').toLowerCase().includes(q);
  }

  function kbMatchesCase(c, q, kind) {
    if (kind === 'standard' || kind === 'rule') return false;
    if (!q) return true;
    return [c.caseId, c.title, c.material, c.valve, c.verdict].join(' ').toLowerCase().includes(q);
  }

  function kbEmptyHTML(text, other = null) {
    const link = other ? `<button type="button" class="linkbtn" data-kbtab="${other.tab}">查看 ${other.count} 条${esc(other.label)}</button>` : '';
    return `<div class="kbempty">${svg('search')}<strong>当前分类没有匹配</strong><p>${esc(text)}</p>${link}</div>`;
  }

  function kbDocsHTML(docs, other = null) {
    if (!docs.length) return kbEmptyHTML('换个关键词，或把类型切回“全部”。', other);
    return `<div class="kbtablewrap"><table class="kbtable">
      <thead><tr><th>文档 / 条款</th><th>类型</th><th>版本</th><th>生效</th><th>范围</th><th>状态</th><th><span class="sr-only">操作</span></th></tr></thead>
      <tbody>${docs.map(k => {
        const kindLabel = k.kind === 'rule' ? '工艺规则' : '规范';
        const kindClass = k.kind === 'rule' ? 'srchip--violet' : 'srchip--info';
        const clause = k.kind === 'rule' ? k.docId : `§${k.clause}`;
        return `<tr>
          <td><span class="kbdoc"><strong>${esc(k.docId)}</strong><small>${esc(k.title)}</small></span></td>
          <td><span class="srchip ${kindClass}">${kindLabel}</span><span class="kbclause">${esc(clause)}</span></td>
          <td>${esc(k.version)}</td>
          <td>${esc(k.effective)}</td>
          <td>${k.sensitivity === 'internal' ? '内部' : '公开'}</td>
          <td><span class="chip ${k.status === 'current' ? 'chip--good' : 'chip--warn'}">${k.status === 'current' ? '现行' : '已替代'}</span></td>
          <td><button type="button" class="linkbtn" data-cite="${esc(k.id)}">查看依据</button></td>
        </tr>`;
      }).join('')}</tbody>
    </table></div>`;
  }

  function kbCasesHTML(cases, other = null) {
    if (!cases.length) return kbEmptyHTML('换个关键词，或把类型切回“全部”。', other);
    return `<div class="kbtablewrap"><table class="kbtable kbcase-table">
      <thead><tr><th>案例</th><th>历史工况</th><th>结果</th><th>复核</th><th>日期</th><th><span class="sr-only">操作</span></th></tr></thead>
      <tbody>${cases.map(c => `<tr>
        <td><span class="kbdoc"><strong>${esc(c.caseId)}</strong><small>${esc(c.title)}</small></span><span class="kbmeta">${esc(c.material)} · ${c.similarity != null ? `相似度 ${Math.round(c.similarity * 100)}%` : '历史运行'}</span></td>
        <td>${c.conditions.inletVelocity != null
          ? `${num(c.conditions.inletVelocity, 2)} m/s · ${num(c.conditions.outletPressureKpa, 1)} kPa(abs) · 开度 ${num(c.conditions.opening, 0)}%`
          : `${num(c.conditions.flow, 0)} m³/h · ${num(c.conditions.outletPressure, 2)} MPa · 开度 ${num(c.conditions.opening, 0)}%`}</td>
        <td><span class="chip ${c.feasible ? 'chip--good' : 'chip--bad'}">${esc(c.verdict)}</span></td>
        <td>${c.review === 'confirmed' ? '已确认' : '待确认'}</td>
        <td>${esc(c.date)}</td>
        <td><span class="kbrowactions"><button type="button" class="linkbtn" data-act="case-open" data-case="${esc(c.id)}">查看</button><button type="button" class="linkbtn" data-act="case-prefill" data-case="${esc(c.id)}">预填</button></span></td>
      </tr>`).join('')}</tbody>
    </table></div>`;
  }

  function renderKnowledge() {
    const q = state.kbQuery.trim().toLowerCase();
    const kind = state.kbKind;
    const source = state.kbRemote ? state.kbChunks : D.KNOWLEDGE;
    const docs = source.filter(k => kbMatchesDoc(k, q, kind));
    const allCases = currentCases();
    const cases = allCases.filter(c => kbMatchesCase(c, q, kind));
    const standards = source.filter(k => k.kind === 'standard');
    const rules = source.filter(k => k.kind === 'rule');
    const modeLabel = state.kbLoading ? '加载中…' : state.kbRemote ? '接口数据' : '本地演示';
    el.kbMode.textContent = modeLabel;
    el.kbStats.innerHTML = `
      <div class="kbstat"><span>知识条目</span><strong>${state.kbLoading ? '—' : source.length}</strong><small>规范 ${standards.length} · 规则 ${rules.length}</small></div>
      <div class="kbstat"><span>案例记忆</span><strong>${allCases.length}</strong><small>${state.kbCasesRemote ? '来自 /api/cases' : '本地演示 · 合成'}</small></div>
      <div class="kbstat"><span>现行版本</span><strong>${source.filter(k => k.status === 'current').length}</strong><small>${state.kbRemote ? '来自 /api/knowledge' : '全部为演示条目'}</small></div>
      <div class="kbstat"><span>检索方式</span><strong>条款检索</strong><small>${state.kbRemote ? 'FTS5 · 元数据过滤' : '演示匹配'}</small></div>`;
    el.kbStandardCount.textContent = state.kbLoading ? '—' : String(source.length);
    el.kbCaseCount.textContent = String(allCases.length);
    el.kbCount.textContent = state.kbLoading ? '加载中' : `${source.length} 条`;
    $$('.kbseg__btn', el.knowledgePane).forEach(btn => {
      btn.classList.toggle('is-active', btn.dataset.kbkind === state.kbKind);
    });
    const isCases = state.kbTab === 'cases';
    el.kbTabStandards.classList.toggle('is-active', !isCases);
    el.kbTabCases.classList.toggle('is-active', isCases);
    el.kbTabStandards.setAttribute('aria-selected', String(!isCases));
    el.kbTabCases.setAttribute('aria-selected', String(isCases));
    el.kbBody.setAttribute('aria-labelledby', isCases ? 'kbTabCases' : 'kbTabStandards');
    if (state.kbLoading && !source.length) {
      el.kbBody.innerHTML = `<div class="kbempty">${svg('search')}<strong>正在读取知识库…</strong><p>从 /api/knowledge/docs 加载文档与条款。</p></div>`;
      return;
    }
    el.kbBody.innerHTML = isCases
      ? kbCasesHTML(cases, docs.length ? { tab: 'standards', count: docs.length, label: '规范匹配' } : null)
      : kbDocsHTML(docs, cases.length ? { tab: 'cases', count: cases.length, label: '案例匹配' } : null);
  }

  function setKbTab(tab) {
    state.kbTab = tab;
    if (tab === 'cases' && (state.kbKind === 'standard' || state.kbKind === 'rule')) state.kbKind = 'all';
    if (tab === 'standards' && state.kbKind === 'case') state.kbKind = 'all';
    renderKnowledge();
  }

  function requestKbIngest() {
    if (state.me?.role !== 'admin') {
      toast('只有管理员可以上传规范');
      return;
    }
    openKbIngest();
  }

  function openKbIngest() {
    el.kbFormError.textContent = '';
    if (!el.kbEffective.value) el.kbEffective.value = new Date().toISOString().slice(0, 10);
    if (typeof el.kbIngestDialog.showModal === 'function') {
      if (!el.kbIngestDialog.open) el.kbIngestDialog.showModal();
    } else {
      el.kbIngestDialog.setAttribute('open', '');
    }
    requestAnimationFrame(() => el.kbFile.focus({ preventScroll: true }));
  }

  function closeKbIngest() {
    if (el.kbIngestDialog.open) el.kbIngestDialog.close();
    else el.kbIngestDialog.removeAttribute('open');
  }

  async function submitKbIngest(e) {
    e.preventDefault();
    const api = API();
    if (!api) {
      el.kbFormError.textContent = '接口不可用：请通过 uvicorn 启动服务后再入库。';
      return;
    }
    const file = el.kbFile.files?.[0];
    if (!file) {
      el.kbFormError.textContent = '请先选择 PDF / TXT / MD 文件。';
      return;
    }
    const meta = {
      doc_id: el.kbDocId.value.trim(),
      title: el.kbTitle.value.trim(),
      standard: el.kbStandard.value.trim(),
      version: el.kbVersion.value.trim(),
      effective_date: el.kbEffective.value,
      source: el.kbSource.value.trim(),
      sensitivity: el.kbSensitivity.value,
      language: el.kbLanguage.value,
      kind: el.kbKind.value,
      tags: el.kbTags.value.trim()
    };
    el.kbFormError.textContent = '';
    el.kbSubmit.disabled = true;
    el.kbSubmit.textContent = '入库中…';
    try {
      const result = await api.ingestKnowledge(file, meta);
      el.kbIngestForm.reset();
      closeKbIngest();
      const chunks = result?.doc?.chunk_count ?? result?.doc?.chunks?.length ?? 0;
      toast(`已入库 ${meta.doc_id} · ${chunks} 个条款`);
      state.kbTab = 'standards';
      state.kbKind = 'all';
      await loadKnowledge({ quiet: true });
    } catch (err) {
      if (isAuthError(err)) {
        closeKbIngest();
        doLogout();
        return;
      }
      el.kbFormError.textContent = err.message;
    } finally {
      el.kbSubmit.disabled = false;
      el.kbSubmit.textContent = '入库';
    }
  }

  function openLightbox(src, caption) {
    el.lightboxImg.src = src;
    el.lightboxImg.alt = caption || '预览图';
    el.lightboxCap.textContent = caption || '';
    if (typeof el.lightbox.showModal === 'function') el.lightbox.showModal();
    else el.lightbox.setAttribute('open', '');
    el.lightboxClose.focus();
  }

  /* ------------------------------- evidence -------------------------------- */

  function sourceEvidenceHTML(src) {
    const kindLabel = src.kind === 'rule' ? '工艺规则' : '规范依据';
    const kindClass = src.kind === 'rule' ? 'srchip--violet' : 'srchip--good';
    const scope = src.sensitivity === 'internal' ? '内部' : '公开';
    const pageText = src.page ? `第 ${src.page} 页` : (src.demo ? '演示规则' : '内部规则');
    const clauseLabel = src.kind === 'rule' ? src.docId : `§${src.clause}`;
    const sourceLine = src.kind === 'rule'
      ? (src.demo ? '演示规则 · 合成数据' : '工艺规则 · 已入库')
      : `${src.standard} · ${pageText}`;
    const notice = src.demo
      ? '演示知识条目，不是标准原文；只引用条款号与短摘录，不展示全文，也不替代工艺工程师确认。'
      : '知识库条目；只引用条款号与短摘录，不展示全文，也不替代工艺工程师确认。';
    const context = src.context || `来自已入库文档 ${src.docId}`;
    return `<div class="evidence__hero">
        <div class="evidence__kicker"><span class="srchip ${kindClass}">${kindLabel}</span><span class="chip ${src.status === 'current' ? 'chip--good' : 'chip--warn'}">${src.status === 'current' ? '现行' : '已替代'}</span><span class="chip chip--soft">${src.demo ? '演示条目' : '已入库'}</span></div>
        <h2 id="evidenceTitle">${esc(src.docId)}</h2>
        <p class="evidence__doc">${esc(src.title)}</p>
        <p class="evidence__source">${esc(sourceLine)}</p>
      </div>
      <div class="evidence__metagrid">
        <span><small>条款</small><b>${esc(clauseLabel)}</b></span>
        <span><small>版本</small><b>${esc(src.version)}</b></span>
        <span><small>生效日期</small><b>${esc(src.effective)}</b></span>
        <span><small>范围</small><b>${scope}</b></span>
      </div>
      <blockquote class="evidence__quote">“${esc(src.excerpt)}”</blockquote>
      <div class="evidence__context"><span>与当前图纸的关系</span><p>${esc(context)}</p></div>
      <div class="evidence__tags">${(src.tags || []).map(t => `<span class="chip chip--soft">${esc(t)}</span>`).join('')}</div>
      <div class="evidence__notice">${svg('info')}<span>${esc(notice)}</span></div>`;
  }

  function sourceEvidenceFootHTML(src) {
    const citeText = src.kind === 'rule' ? src.docId : `${src.standard} §${src.clause}`;
    return `<span class="evidence__footnote">${esc(citeText)}</span>
      <button type="button" class="btn" data-act="copy-cite" data-copy="${esc(citeText)}">${svg('copy')}复制引用</button>
      ${src.processField ? `<button type="button" class="btn btn--primary" data-act="use-source" data-cite="${esc(src.id)}">用于本次工艺</button>` : ''}`;
  }

  function caseEvidenceHTML(c) {
    const scope = c.sensitivity === 'internal' ? '内部' : '公开';
    return `<div class="evidence__hero">
        <div class="evidence__kicker"><span class="srchip srchip--violet">历史案例</span><span class="chip chip--soft">合成数据</span><span class="chip chip--soft">${scope}</span></div>
        <h2 id="evidenceTitle">${esc(c.caseId)}</h2>
        <p class="evidence__doc">${esc(c.title)}</p>
        <p class="evidence__source">${esc(c.material)} · ${esc(c.valve)}</p>
      </div>
      <div class="evidence__metagrid">
        <span><small>日期</small><b>${esc(c.date)}</b></span>
        <span><small>相似度</small><b>${Math.round(c.similarity * 100)}%</b></span>
        <span><small>复核</small><b>${c.review === 'confirmed' ? '已确认' : '待确认'}</b></span>
        <span><small>复核人</small><b>${esc(c.reviewer || '—')}</b></span>
      </div>
      <div class="evidence__context"><span>历史工况</span><p>水 ${num(c.conditions.temp, 0)}°C · ${num(c.conditions.flow, 0)} m³/h · 出口 ${num(c.conditions.outletPressure, 2)} MPa · 开度 ${num(c.conditions.opening, 0)}%</p></div>
      <div class="evidence__metrics">
        <span><small>ΔP</small><b>${num(c.metrics.deltaP, 1)}</b><em>kPa</em></span>
        <span><small>vmax</small><b>${num(c.metrics.vmax, 2)}</b><em>m/s</em></span>
        <span><small>Kv</small><b>${num(c.metrics.kv, 0)}</b><em>m³/h</em></span>
        <span><small>σ</small><b>${num(c.metrics.sigma, 1)}</b></span>
      </div>
      <div class="evidence__caseverdict"><span class="chip ${c.feasible ? 'chip--good' : 'chip--bad'}">${esc(c.verdict)}</span><p>${esc(c.summary)}</p></div>
      <div class="evidence__notice">${svg('info')}<span>${esc(c.note)} 案例只提供工况和结果作参考，当前图纸仍要重新计算。</span></div>`;
  }

  function caseEvidenceFootHTML(c) {
    return `<span class="evidence__footnote">${esc(c.caseId)} · 合成数据</span>
      <button type="button" class="btn" data-act="copy-case" data-copy="${esc(c.caseId)}">${svg('copy')}复制案例号</button>
      <button type="button" class="btn btn--primary" data-act="use-case" data-case="${esc(c.id)}">用此工况预填</button>`;
  }

  function openEvidence(id) {
    const src = findKnowledge(id);
    const c = findCase(id);
    if (!src && !c) return;
    state.evidenceTrigger = document.activeElement;
    if (c) {
      el.evidenceKicker.textContent = '历史案例';
      el.evidenceMarkIcon.setAttribute('href', '#i-chat');
      el.evidenceBody.innerHTML = caseEvidenceHTML(c);
      el.evidenceFoot.innerHTML = caseEvidenceFootHTML(c);
    } else {
      el.evidenceKicker.textContent = src.kind === 'rule' ? '工艺规则' : '规范依据';
      el.evidenceMarkIcon.setAttribute('href', src.kind === 'rule' ? '#i-route' : '#i-doc');
      el.evidenceBody.innerHTML = sourceEvidenceHTML(src);
      el.evidenceFoot.innerHTML = sourceEvidenceFootHTML(src);
    }
    if (typeof el.evidence.showModal === 'function') {
      if (!el.evidence.open) el.evidence.showModal();
    } else {
      el.evidence.setAttribute('open', '');
    }
    el.evidenceBody.scrollTop = 0;
    requestAnimationFrame(() => el.evidenceClose.focus({ preventScroll: true }));
    announce(c
      ? `已打开案例 ${c.caseId}`
      : src.kind === 'rule'
        ? `已打开依据 ${src.docId}`
        : `已打开依据 ${src.docId} §${src.clause}`);
  }

  function closeEvidence({ restoreFocus = true } = {}) {
    const trigger = state.evidenceTrigger;
    state.evidenceTrigger = null;
    if (el.evidence.open) el.evidence.close();
    else el.evidence.removeAttribute('open');
    if (restoreFocus && trigger && trigger.isConnected) trigger.focus({ preventScroll: true });
  }

  const LIGHTBOX = {
    drawing: ['sample-drawing.svg', 'GV-2026-0182 · 闸阀装配图（示例）'],
    velocity: ['cfd-velocity.svg', '速度幅值 · 2D 中截面 · 示例云图'],
    pressure: ['cfd-pressure.svg', '相对压力 · 2D 中截面 · 示例云图'],
    residuals: ['cfd-residuals.svg', 'simpleFoam 残差收敛 · 示例']
  };

  /* -------------------------------- composer -------------------------------- */

  function focusComposer() {
    requestAnimationFrame(() => {
      el.input.focus();
      autoGrow();
    });
  }

  function autoGrow() {
    el.input.style.height = 'auto';
    el.input.style.height = `${Math.min(el.input.scrollHeight, 180)}px`;
  }

  function updateAttachTray() {
    const att = state.attachment;
    el.attachTray.hidden = !att;
    if (att) {
      el.attachName.textContent = att.name;
      const job = activeJob();
      el.attachTag.textContent = att.demo ? '示例' : job?.report ? '新图纸' : 'PDF';
    }
  }

  function setAttachment(att) {
    state.attachment = att;
    updateAttachTray();
    refreshComposer();
  }

  function acceptFile(file) {
    if (!file) return;
    if (!/\.pdf$/i.test(file.name)) { toast('只支持单页 PDF'); return; }
    if (file.size > 20 * 1024 * 1024) { toast('文件超过 20 MB'); return; }
    setAttachment({ kind: 'pdf', name: file.name, size: file.size, pages: 1, dpi: 300, preview: null, file });
    focusComposer();
  }

  function refreshComposer() {
    const run = activeRunningRun();
    const stop = !!run;
    el.sendBtn.classList.toggle('is-stop', stop);
    el.sendBtn.innerHTML = svg(stop ? 'stop' : 'up');
    el.sendBtn.setAttribute('aria-label', stop ? '停止当前分析' : '发送');
    const job = activeJob();
    if (!job) el.input.placeholder = '上传图纸，或直接问图纸问题…';
    else if (job.report?.cfd?.status === 'ok') el.input.placeholder = '继续问图纸，或让我按新开度重算…';
    else if (job.report) el.input.placeholder = '问图纸细节，或让我做水力校核…';
    else el.input.placeholder = '上传图纸，或直接问图纸问题…';
    updateAttachTray();
  }

  function handleSend() {
    const text = el.input.value.trim();
    const att = state.attachment;
    if (!text && !att) return;
    if (activeRunningRun()) { toast('当前分析运行中，先停止或等待完成'); return; }
    let job = activeJob();

    if (att) {
      if (anyRunningRun()) { toast('先停止当前分析，再上传新图纸'); return; }
      if (job?.report || job?.drawing) {
        job = createJob({});
        state.activeId = job.id;
        toast('已新建对话');
      } else if (!job) {
        job = createJob({});
        state.activeId = job.id;
      }
      el.input.value = '';
      autoGrow();
      setAttachment(null);
      startDrawingFlow(job, att, text || '分析这张图纸。');
      renderSidebar();
      return;
    }

    if (!job) {
      job = createJob({});
      state.activeId = job.id;
    }
    addUser(job, text);
    job.updatedAt = Date.now();
    el.input.value = '';
    autoGrow();
    renderChat({ force: true });
    renderSidebar();
    respond(job, text);
  }

  function startSampleFlow() {
    if (anyRunningRun()) { toast('有一个分析正在运行，先停止它'); return; }
    showChatView();
    const job = createJob({});
    state.activeId = job.id;
    renderSidebar();
    startDrawingFlow(job, sampleDrawing(), '分析这张图纸的水力性能。');
  }

  function startSampleInJob(job) {
    if (anyRunningRun()) { toast('有一个分析正在运行，先停止它'); return; }
    showChatView();
    if (job.report || job.drawing) {
      const newJob = createJob({});
      state.activeId = newJob.id;
      renderSidebar();
      startDrawingFlow(newJob, sampleDrawing(), '用示例图纸开始分析。');
      return;
    }
    startDrawingFlow(job, sampleDrawing(), '用示例图纸开始分析。');
  }

  function openJob(job) {
    showChatView();
    state.activeId = job.id;
    state.attachment = null;
    state.filter = 'all';
    if (state.artifactOpen && !job.report) state.artifactOpen = false;
    if (state.artifactOpen && job.report) state.artifactTab = state.artifactTab || 'drawing';
    renderChat({ force: true });
    renderSidebar();
    refreshComposer();
    refreshTopbar();
    if (state.artifactOpen) renderArtifact();
    closeSidebar();
    requestAnimationFrame(() => { el.chatScroll.scrollTop = el.chatScroll.scrollHeight; });
  }

  function newChat() {
    showChatView();
    state.activeId = null;
    state.attachment = null;
    state.artifactOpen = false;
    state.artifactTab = 'drawing';
    el.artifact.hidden = true;
    el.workspace.classList.remove('has-artifact');
    renderChat();
    renderSidebar();
    refreshComposer();
    refreshTopbar();
    closeSidebar();
    focusComposer();
  }

  function addUser(job, text, attachment = null) {
    const msg = { id: `m-${uid()}`, role: 'user', at: Date.now(), text, attachment };
    job.messages.push(msg);
    job.updatedAt = Date.now();
    persistMessage(job, msg);
  }

  function addAssistant(job, text, blocks = []) {
    const msg = { id: `m-${uid()}`, role: 'assistant', at: Date.now(), text, blocks };
    job.messages.push(msg);
    job.updatedAt = Date.now();
    persistMessage(job, msg);
    return msg;
  }

  /* ----------------------------- conversation sync ----------------------------- */

  function plainText(html) {
    return String(html || '')
      .replace(/<[^>]+>/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function parseTime(value) {
    const parsed = Date.parse(value || '');
    return Number.isFinite(parsed) ? parsed : Date.now();
  }

  function ensureConversation(job, titleHint = '') {
    const api = API();
    if (!api || job.demo) return Promise.resolve(null);
    if (job.convId) return Promise.resolve(job.convId);
    if (job._convPromise) return job._convPromise;
    const title = (job.title && job.title !== '新对话' ? job.title : titleHint || '新对话').slice(0, 120);
    job._convPromise = api.createConversation(title)
      .then(conv => { job.convId = conv.id; return conv.id; })
      .catch(err => { job._convPromise = null; throw err; });
    return job._convPromise;
  }

  function persistMessage(job, msg) {
    if (!API() || job.demo) return;
    const text = plainText(msg.text);
    if (!text) return;
    ensureConversation(job, msg.role === 'user' ? text.slice(0, 40) : '')
      .then(id => id && API().appendConversationMessage(id, msg.role, text, { at: msg.at }))
      .catch(() => { /* local thread stays usable without the API */ });
  }

  function conversationToJob(conv) {
    return {
      id: conv.id,
      convId: conv.id,
      restored: true,
      title: conv.title || '新对话',
      createdAt: parseTime(conv.created_at),
      updatedAt: parseTime(conv.updated_at),
      status: 'draft',
      demo: false,
      drawing: null,
      messages: (conv.messages || []).map(m => ({
        id: `srv-${m.id}`,
        role: m.role,
        at: parseTime(m.at),
        text: m.role === 'user' ? m.text : esc(plainText(m.text))
      })),
      report: null,
      params: null,
      runs: [],
      awaitingCfd: false,
      apiId: null,
      apiError: null
    };
  }

  async function restoreConversations() {
    const api = API();
    if (!api || !state.me || state.me.id === 0) return;
    try {
      const { conversations } = await api.listConversations();
      let added = 0;
      for (const summary of conversations) {
        if (state.jobs.some(j => j.convId === summary.id)) continue;
        const conv = await api.getConversation(summary.id);
        state.jobs.push(conversationToJob(conv));
        added += 1;
      }
      if (added) {
        renderSidebar();
        renderChat();
      }
    } catch {
      /* keep the local demo when the API is unavailable */
    }
  }

  /* -------------------------------- actions --------------------------------- */

  function handleAct(job, act, node) {
    if (act === 'open-knowledge') {
      openKnowledge();
      return;
    }
    if (!job) return;
    const source = el.artifact.contains(node) ? 'artifact' : 'chat';
    const closeFirst = ['confirm-process', 'rerun-form', 'rerun-cfd', 'start-default', 'start-opening', 'custom-cfd', 'retry-run'];
    if (source === 'artifact' && closeFirst.includes(act)) closeArtifact({ restoreFocus: false });

    switch (act) {
      case 'open-report':
        openArtifact(job, job.report?.cfd?.status === 'ok' ? 'cfd' : 'drawing');
        break;
      case 'open-drawing': openArtifact(job, 'drawing'); break;
      case 'open-checks': openArtifact(job, 'checks'); break;
      case 'open-process': openArtifact(job, 'process'); break;
      case 'open-cfd': openArtifact(job, 'cfd'); break;
      case 'open-trace': openArtifact(job, 'trace'); break;
      case 'case-open': openEvidence(node.dataset.case); break;
      case 'case-prefill': prefillCase(job, node.dataset.case); break;
      case 'close-report': closeArtifact(); break;
      case 'start-default': startAnalysis(job, baseParams(job)); break;
      case 'start-opening': startAnalysis(job, { ...baseParams(job), opening: clamp(Number(node.dataset.opening) || 100, 10, 100) }); break;
      case 'custom-cfd': {
        const msg = addAssistant(job, '可以，按你的工况来。', [{ type: 'toolform', kind: 'conditions', values: baseParams(job), submitted: false }]);
        renderChat({ force: true });
        focusComposer();
        break;
      }
      case 'rerun-form':
      case 'rerun-cfd': {
        const msg = addAssistant(job, '调整开度、流量或网格后重算。其它工况保持不变。', [{ type: 'toolform', kind: 'rerun', values: job.params || baseParams(job), submitted: false }]);
        renderChat({ force: true });
        focusComposer();
        break;
      }
      case 'rerun-opening':
        startRerun(job, { ...(job.params || {}), opening: clamp(Number(node.dataset.opening) || 100, 10, 100) });
        break;
      case 'confirm-process': postApproval(job); break;
      case 'dismiss-approval': {
        const msg = findMessage(job, node.dataset.msg);
        const block = msg?.blocks.find(b => b.type === 'approval');
        if (block) { block.status = 'dismissed'; renderChat(); }
        break;
      }
      case 'reopen-approval': {
        const msg = findMessage(job, node.dataset.msg);
        const block = msg?.blocks.find(b => b.type === 'approval');
        if (block) { block.status = 'open'; renderChat(); }
        break;
      }
      case 'retry-run': {
        const run = findRun(job, node.dataset.run);
        if (!run) break;
        if (run.kind === 'intake') { startIntake(job); break; }
        if (run.kind === 'rerun') startRerun(job, run.ctx.params);
        else startAnalysis(job, run.ctx.params);
        break;
      }
      case 'retry-intake': startIntake(job); break;
      case 'pick-file': el.fileInput.click(); break;
      case 'start-sample': startSampleInJob(job); break;
      case 'open-demo': {
        const demo = state.jobs.find(j => j.demo);
        if (demo) openJob(demo);
        break;
      }
      case 'stop': {
        const run = findRun(job, node.dataset.run) || activeRunningRun();
        if (run) { cancelRun(run); toast('正在停止…'); }
        break;
      }
      case 'copy-log': {
        const run = findRun(job, node.dataset.run);
        if (run) copyText(run.log.map(l => `[${timeShort(l.at)}] ${l.text}`).join('\n'), '日志已复制');
        break;
      }
      case 'export': downloadJson(job); break;
      case 'custom-plot': requestCustomPlot(job); break;
      case 'roi-select': startRoiSelection(job); break;
      case 'zoom-drawing': {
        const src = job.drawing?.kind === 'sample'
          ? 'sample-drawing.svg'
          : job.apiId ? `/api/jobs/${job.apiId}/page.png` : null;
        if (src) openLightbox(src, drawingLabel(job));
        else toast('图纸预览不可用');
        break;
      }
      case 'copy-json': copyText(JSON.stringify(buildExport(job), null, 2), 'JSON 已复制'); break;
      case 'download-json': downloadJson(job); break;
      default: break;
    }
  }

  /* -------------------------------- approval -------------------------------- */

  function applyRoi(job, roi) {
    job.roi = roi;
    toast('已框选流道，按该区域重算');
    startRerun(job, { roi });
  }

  function startRoiSelection(job) {
    const stage = el.artifact.querySelector('[data-roi-stage]');
    const overlay = stage?.querySelector('[data-roi-overlay]');
    const box = stage?.querySelector('[data-roi-box]');
    if (!stage || !overlay || !box) { toast('当前图纸不支持框选'); return; }
    if (anyRunningRun()) { toast('当前分析运行中，先停止或等待完成'); return; }
    const point = e => {
      const rect = overlay.getBoundingClientRect();
      return {
        x: clamp((e.clientX - rect.left) / rect.width, 0, 1),
        y: clamp((e.clientY - rect.top) / rect.height, 0, 1)
      };
    };
    let start = null;
    const draw = (a, b) => {
      box.hidden = false;
      box.style.left = `${Math.min(a.x, b.x) * 100}%`;
      box.style.top = `${Math.min(a.y, b.y) * 100}%`;
      box.style.width = `${Math.abs(a.x - b.x) * 100}%`;
      box.style.height = `${Math.abs(a.y - b.y) * 100}%`;
    };
    const cleanup = () => {
      overlay.hidden = true;
      box.hidden = true;
      overlay.removeEventListener('pointerdown', onDown);
      overlay.removeEventListener('pointermove', onMove);
      overlay.removeEventListener('pointerup', onUp);
    };
    const onDown = e => {
      e.preventDefault();
      start = point(e);
      overlay.setPointerCapture?.(e.pointerId);
      draw(start, start);
    };
    const onMove = e => { if (start) draw(start, point(e)); };
    const onUp = e => {
      if (!start) return;
      const end = point(e);
      cleanup();
      const roi = {
        x0: Math.min(start.x, end.x),
        y0: Math.min(start.y, end.y),
        x1: Math.max(start.x, end.x),
        y1: Math.max(start.y, end.y),
        page: 0
      };
      start = null;
      if (roi.x1 - roi.x0 < 0.01 || roi.y1 - roi.y0 < 0.01) {
        toast('框选区域太小，请重新框选');
        return;
      }
      applyRoi(job, roi);
    };
    overlay.hidden = false;
    overlay.addEventListener('pointerdown', onDown);
    overlay.addEventListener('pointermove', onMove);
    overlay.addEventListener('pointerup', onUp);
    toast('在图纸上拖出一个矩形，框住流道剖面');
  }

  function requestCustomPlot(job) {
    if (!API() || !job.apiId) {
      toast('自定义图需要后端 API；当前是本地演示');
      return;
    }
    const requestText = window.prompt('想画什么图？', '画一条压力沿中心线的曲线');
    if (!requestText) return;
    API().requestPlot(job.apiId, requestText)
      .then(() => toast('已提交自定义图任务'))
      .catch(err => toast(`提交失败：${err.message}`));
  }

  function postApproval(job, overrides = {}) {
    if (!job?.report) { toast('先上传图纸'); return; }
    const review = job.report.process.review;
    const defaults = {
      heat: '正火 + 回火，硬度 ≤ 197 HB',
      ndt: 'RT 20%（对接焊缝）',
      ra: 'Ra 0.8 μm',
      reviewer: '张工',
      note: '',
      ack: false
    };
    if (review.status === 'confirmed') {
      let prior = null;
      for (const m of job.messages) {
        const b = (m.blocks || []).find(x => x.type === 'approval' && x.status === 'confirmed');
        if (b) prior = b;
      }
      const values = {
        ...defaults,
        ...(prior?.values || {}),
        reviewer: prior?.values?.reviewer || review.reviewer || defaults.reviewer,
        note: prior?.values?.note || review.note || '',
        ack: false,
        ...overrides
      };
      addAssistant(job, `当前工艺路线已在 ${esc(dateTime(review.confirmedAt))} 由 <strong>${esc(review.reviewer || '工艺工程师')}</strong> 确认。可以修改下面 3 项后重新冻结，process.review 会更新为新的确认记录。`, [
        { type: 'approval', status: 'open', values }
      ]);
      renderChat({ force: true });
      focusComposer();
      return;
    }
    addAssistant(job, '工艺路线有 3 项信息缺失。补充并确认后，我会冻结路线；确认记录写入报告的 process.review。', [
      { type: 'approval', status: 'open', values: { ...defaults, ...overrides } }
    ]);
    renderChat({ force: true });
    focusComposer();
  }

  function applySourceToProcess(job, id) {
    const src = findKnowledge(id);
    if (!src?.processField) { toast('这条依据不对应可填写的工艺项'); return; }
    if (!job?.report) { toast('先读取图纸'); return; }
    closeEvidence({ restoreFocus: false });
    showChatView();
    const ref = src.kind === 'rule' ? src.docId : `${src.standard} §${src.clause}`;
    postApproval(job, {
      [src.processField]: src.processValue,
      note: `依据 ${ref}（演示条目）`
    });
    announce(`已将 ${src.docId} 的依据带入工艺确认`);
  }

  function prefillCase(job, id) {
    const c = findCase(id);
    if (!c) return;
    if (!job?.report) { toast('先读取图纸，再用案例工况'); return; }
    closeEvidence({ restoreFocus: false });
    showChatView();
    const p = normalizeParams(job, { ...baseParams(job), ...c.conditions });
    addAssistant(job, `已把 <strong>${esc(c.caseId)}</strong> 的工况填入表单。它只是起点，点击“开始分析”后会按当前图纸重新计算，不复用案例数值。`, [
      { type: 'note', text: '历史参考，不是当前结论；案例数值不参与本次判定。' },
      { type: 'toolform', kind: 'conditions', values: p, submitted: false }
    ]);
    job.updatedAt = Date.now();
    renderChat({ force: true });
    renderSidebar();
    focusComposer();
    announce('已用案例工况预填');
  }

  function submitApproval(job, msg, form) {
    const block = msg?.blocks.find(b => b.type === 'approval');
    if (!block || block.status !== 'open') return;
    const values = readApprovalForm(form);
    if (!values.heat.trim() || !values.ra.trim() || !values.reviewer.trim()) { toast('请补充完整的热处理、粗糙度与确认人'); return; }
    if (!values.ack) { toast('请先勾选确认'); return; }
    if (API() && job.apiId) {
      API().confirmProcess(job.apiId, {
        reviewer: values.reviewer,
        values: { heat: values.heat, ndt: values.ndt, ra: values.ra },
        note: values.note,
        ack: values.ack
      }).catch(err => toast(`API 确认失败：${err.message}`));
    }
    const now = Date.now();
    const review = job.report.process.review;
    review.status = 'confirmed';
    review.reviewer = values.reviewer;
    review.confirmedAt = now;
    review.note = values.note;
    job.report.process.rows.forEach(r => {
      if (r.status !== 'missing') return;
      if (r.missingKey === 'heat') r.filled = values.heat;
      if (r.missingKey === 'ndt') r.filled = values.ndt;
      if (r.missingKey === 'ra') r.filled = values.ra;
      r.status = 'filled';
    });
    block.status = 'confirmed';
    block.reviewer = values.reviewer;
    block.confirmedAtText = dateTime(now);
    block.note = values.note;
    block.values = values;
    const text = `已确认。工艺路线由 <strong>${esc(values.reviewer)}</strong> 冻结，3 项缺失信息已补充；确认记录已写入报告。`;
    addAssistant(job, text, [
      quickBlock([
        { label: '打开工艺路线', act: 'open-process' },
        { label: '还能改吗？', q: '工艺路线确认后还能改吗？' }
      ])
    ]);
    job.updatedAt = now;
    renderChat();
    renderSidebar();
    if (state.artifactOpen) renderArtifact(true);
    toast('工艺路线已确认并冻结');
    announce('工艺路线已确认');
    focusComposer();
  }

  function readApprovalForm(form) {
    const get = (key) => form.querySelector(`[data-ap="${key}"]`);
    return {
      heat: (get('heat')?.value || '').trim(),
      ndt: get('ndt')?.value || 'RT 20%（对接焊缝）',
      ra: (get('ra')?.value || '').trim(),
      reviewer: (get('reviewer')?.value || '').trim(),
      note: (get('note')?.value || '').trim(),
      ack: !!get('ack')?.checked
    };
  }

  /* ------------------------------- form submit ------------------------------ */

  function submitConditions(job, msg, form) {
    const fd = new FormData(form);
    const p = normalizeParams(job, {
      fluid: fd.get('fluid'),
      temp: Number(fd.get('temp')),
      flow: Number(fd.get('flow')),
      outletPressure: Number(fd.get('outlet')),
      dpAllow: Number(fd.get('dp')),
      vmaxAllow: Number(fd.get('vmax')),
      pMargin: Number(fd.get('margin')),
      opening: Number(fd.get('opening')),
      mesh: fd.get('mesh')
    });
    const block = msg.blocks.find(b => b.type === 'toolform');
    block.submitted = true;
    block.values = p;
    addUser(job, `按这组工况开始：${paramSentence(p)}。`);
    job.updatedAt = Date.now();
    renderChat({ force: true });
    startAnalysis(job, p);
  }

  function submitRerun(job, msg, form) {
    const fd = new FormData(form);
    const p = normalizeParams(job, {
      ...(job.params || baseParams(job)),
      opening: Number(fd.get('opening')),
      flow: Number(fd.get('flow')),
      mesh: fd.get('mesh')
    });
    const block = msg.blocks.find(b => b.type === 'toolform');
    block.submitted = true;
    block.values = p;
    addUser(job, `重算 CFD：开度 ${num(p.opening, 0)}%，入口 ${num(p.flow, 1)} m³/h，${D.MESH[p.mesh]?.label || '中'}网格。`);
    job.updatedAt = Date.now();
    renderChat({ force: true });
    startRerun(job, p);
  }

  /* ------------------------------- sidebar UI ------------------------------- */

  function openSidebar() {
    el.sidebar.classList.add('is-open');
    el.scrim.hidden = false;
    el.menuBtn.setAttribute('aria-expanded', 'true');
    el.sidebarClose.focus();
  }

  function closeSidebar() {
    if (!el.sidebar.classList.contains('is-open')) return;
    el.sidebar.classList.remove('is-open');
    el.scrim.hidden = true;
    el.menuBtn.setAttribute('aria-expanded', 'false');
  }

  function focusNextTab(direction) {
    const tabs = $$('.tab', el.artifactBody);
    const idx = tabs.findIndex(t => t.getAttribute('aria-selected') === 'true');
    if (idx < 0) return;
    const next = (idx + direction + tabs.length) % tabs.length;
    setArtifactTab(tabs[next].dataset.tab, true);
  }

  /* ---------------------------------- demo ---------------------------------- */

  function buildStaticRun(job, kind, stages, params, cfd, startAt, scale = 1) {
    const run = {
      id: `run-${uid()}`,
      jobId: job.id,
      kind,
      stages,
      state: 'done',
      progress: 100,
      stageStates: Object.fromEntries(stages.map(s => [s.id, 'done'])),
      startedAt: startAt,
      finishedAt: startAt,
      log: [],
      trace: [],
      cancelled: false,
      pending: [],
      solved: stages.some(s => s.id === 'solve'),
      ctx: { params, cfd }
    };
    let t = startAt;
    for (const stage of stages) {
      const raw = stage.logs.map(x => fmtTemplate(x, job, run));
      run.trace.push({ at: t, type: 'tool', stage: stage.id, title: stage.tool, body: `${stage.label} · ${stage.sub}`, raw });
      const span = (stage.ms * scale) / (raw.length + 1);
      raw.forEach((line, i) => {
        t += span;
        run.log.push({ at: t, text: line, level: logLevel(line) });
      });
      t += 120 * scale;
      run.trace.push({ at: t, type: 'observation', stage: stage.id, title: fmtTemplate(stage.obs, job, run), body: fmtTemplate(stage.obsDetail, job, run) });
      if (stage.decision) {
        run.trace.push({ at: t, type: 'decision', stage: stage.id, title: fmtTemplate(stage.decision.title, job, run), body: fmtTemplate(stage.decision.body, job, run) });
      }
    }
    run.finishedAt = t;
    job.runs.push(run);
    return run;
  }

  function createDemo() {
    const now = new Date(2026, 11, 10, 14, 2, 0).getTime();
    const job = createJob({ demo: true, title: `${D.SAMPLE.meta.drawingNo} · ${D.SAMPLE.meta.valve}` });
    job.id = 'vm-20261210-1402';
    job.createdAt = now - 9 * 60 * 1000;
    job.updatedAt = now - 4 * 60 * 1000;
    job.drawing = sampleDrawing();
    job.status = 'done';

    const params = baseParams(job);
    const cfd = mockCfd(params);
    job.params = params;

    const intakeStages = D.STAGES.filter(s => ['convert', 'extract', 'checks', 'process'].includes(s.id));
    const intakeRun = buildStaticRun(job, 'intake', intakeStages, null, null, now - 8 * 60 * 1000, 0.55);
    const fullStages = D.STAGES.filter(s => ['geometry', 'mesh', 'solve', 'post', 'report'].includes(s.id));
    const fullRun = buildStaticRun(job, 'full', fullStages, params, cfd, now - 7 * 60 * 1000, 1);

    job.report = buildSkeleton(job, intakeRun);
    job.report.cfd = { ...cfd, status: 'ok' };
    job.report.params = params;
    job.report.trace.push(...fullRun.trace);
    job.report.log.push(...fullRun.log);
    job.report.duration = (intakeRun.finishedAt - intakeRun.startedAt) + (fullRun.finishedAt - fullRun.startedAt);

    const t0 = now - 8.5 * 60 * 1000;
    job.messages.push({ id: `m-${uid()}`, role: 'user', at: t0, text: '帮我看看这张图纸，然后算一下水力性能。', attachment: sampleDrawing() });
    job.messages.push({
      id: `m-${uid()}`, role: 'assistant', at: t0 + 2500,
      text: `读完了。这是一张 <strong>${esc(D.SAMPLE.meta.valve)}</strong> 装配图。你可以直接问我图纸里的事，也可以让我做水力校核。`,
      blocks: [
        { type: 'extract' },
        { type: 'plan' },
        quickBlock([
          { label: '这张图有什么问题？', q: '这张图有什么问题？' },
          { label: '材料与明细', q: '材料是什么？' },
          { label: '算一下水力性能', q: '算一下水力性能。' },
          { label: '生成工艺路线', q: '生成工艺路线。' },
          { label: '规范依据', q: '热处理和 NDT 的规范依据是什么？' },
          { label: '相似案例', q: '有没有类似的 DN150 案例？' }
        ])
      ]
    });
    job.messages.push({ id: `m-${uid()}`, role: 'user', at: now - 6.6 * 60 * 1000, text: '用推荐工况开始。' });
    job.messages.push({
      id: `m-${uid()}`, role: 'assistant', at: now - 6.5 * 60 * 1000,
      text: `开始水力校核。工况：${paramSentence(params)}。`,
      blocks: [{ type: 'run', runId: fullRun.id }]
    });
    job.messages.push({
      id: `m-${uid()}`, role: 'assistant', at: now - 5.9 * 60 * 1000,
      text: `分析完成。<strong>${cfd.verdict.label}</strong>：ΔP ${num(cfd.metrics.deltaP, 1)} kPa、vmax ${num(cfd.metrics.vmax, 2)} m/s、pmin ${num(cfd.metrics.pmin, 1)} kPa、σ ${num(cfd.metrics.sigma, 1)}。`,
      blocks: [
        { type: 'result', runId: fullRun.id },
        quickBlock([
          { label: '为什么水力可行？', q: '为什么判定水力可行？' },
          { label: '最大流速在哪里？', q: '最大流速出现在哪里？' },
          { label: '开度 50% 会怎样？', q: '开度降到 50% 会怎样？' },
          { label: '能直接制造吗？', q: '这个结果能直接用于制造吗？' }
        ])
      ]
    });
    job.messages.push({ id: `m-${uid()}`, role: 'user', at: now - 4.5 * 60 * 1000, text: '为什么判定水力可行？' });
    const checks = cfd.checks.map(c => `<span class="vcheck vcheck--${c.ok ? 'ok' : 'fail'}">${svg(c.ok ? 'check-circle' : 'xcircle')}${esc(c.text)}</span>`).join('');
    job.messages.push({
      id: `m-${uid()}`, role: 'assistant', at: now - 4.4 * 60 * 1000,
      text: `判定看四项：压降、最大流速、最低压力和汽蚀指数。这版全部通过。<div class="verdict__checks">${checks}</div>另外，工艺路线还有 3 项信息待确认，确认前不能冻结。`,
      blocks: [
        quickBlock([
          { label: '打开 CFD 指标', act: 'open-cfd' },
          { label: '确认工艺', act: 'confirm-process' },
          { label: '开度 50% 会怎样？', q: '开度降到 50% 会怎样？' }
        ])
      ]
    });
    job.messages.push({ id: `m-${uid()}`, role: 'user', at: now - 3.4 * 60 * 1000, text: '热处理和 NDT 有什么规范依据？' });
    job.messages.push({
      id: `m-${uid()}`, role: 'assistant', at: now - 3.3 * 60 * 1000,
      text: `热处理看演示工艺规则 <strong>R-07</strong>：WCB 粗加工后正火 + 回火，硬度 ≤ 197 HB。NDT 看 <strong>R-09</strong>：对接焊缝按合同比例做 RT，演示默认 20%。标准侧只要求材料、密封面与介质和压力等级相适应。${sourceBar(['rule-r07', 'rule-r09', 'kb-12234-4-2'])}`,
      blocks: [
        { type: 'note', text: '演示知识条目，不是标准原文；确认时仍由工艺工程师拍板。' },
        quickBlock([
          { label: '确认工艺', act: 'confirm-process', primary: true, icon: 'check' },
          { label: '找相似案例', q: '有没有类似的 DN150 案例？' },
          { label: '打开工艺路线', act: 'open-process' }
        ])
      ]
    });
    job.messages.push({ id: `m-${uid()}`, role: 'user', at: now - 2.3 * 60 * 1000, text: '有没有类似的 DN150 案例？' });
    job.messages.push({
      id: `m-${uid()}`, role: 'assistant', at: now - 2.2 * 60 * 1000,
      text: '我找到 2 个结构化的历史案例（合成数据）。50% 开度那版水力不可行，全开那版通过。它们只作参考，不会改写当前结论。',
      blocks: [
        { type: 'cases', ids: ['case-2026-0117', 'case-2026-0092'] },
        { type: 'note', text: '历史参考，不是当前结论；案例数值不参与本次判定。' },
        quickBlock([
          { label: '按当前图纸重算', act: 'rerun-form', primary: true, icon: 'refresh' },
          { label: '看规范依据', q: '热处理和 NDT 的规范依据是什么？' }
        ])
      ]
    });
    job.updatedAt = now - 2 * 60 * 1000;

    return job;
  }

  /* --------------------------------- events --------------------------------- */

  function bindEvents() {
    // theme & sidebar shell
    $$('.js-theme').forEach(btn => btn.addEventListener('click', toggleTheme));
    el.menuBtn.addEventListener('click', openSidebar);
    el.sidebarClose.addEventListener('click', closeSidebar);
    el.scrim.addEventListener('click', closeSidebar);
    el.newChatBtn.addEventListener('click', newChat);
    el.crumbHome.addEventListener('click', newChat);
    el.knowledgeBtn.addEventListener('click', openKnowledge);
    el.kbBack.addEventListener('click', closeKnowledge);
    el.kbIngest.addEventListener('click', requestKbIngest);
    el.kbIngestForm.addEventListener('submit', submitKbIngest);
    el.kbCancel.addEventListener('click', closeKbIngest);
    el.kbCancelBtn.addEventListener('click', closeKbIngest);
    el.kbIngestDialog.addEventListener('click', (e) => {
      if (e.target === el.kbIngestDialog) closeKbIngest();
    });
    el.loginForm.addEventListener('submit', submitLogin);
    el.logoutBtn.addEventListener('click', doLogout);
    el.usersBtn.addEventListener('click', openUsers);
    el.usersBack.addEventListener('click', closeUsers);
    el.userCreateBtn.addEventListener('click', () => openUserDialog('create'));
    el.userForm.addEventListener('submit', submitUserForm);
    el.userClose.addEventListener('click', closeUserDialog);
    el.userCancelBtn.addEventListener('click', closeUserDialog);
    el.userDialog.addEventListener('click', (e) => {
      if (e.target === el.userDialog) closeUserDialog();
    });
    el.userBody.addEventListener('change', (e) => {
      const select = e.target.closest('[data-user-role]');
      if (!select) return;
      const user = state.users.find(item => item.id === Number(select.dataset.userRole));
      if (user) changeUserRole(user, select.value);
    });
    el.userBody.addEventListener('click', (e) => {
      const reset = e.target.closest('[data-user-reset]');
      if (reset) {
        const user = state.users.find(item => item.id === Number(reset.dataset.userReset));
        if (user) openUserDialog('reset', user);
        return;
      }
      const toggle = e.target.closest('[data-user-toggle]');
      if (toggle) {
        const user = state.users.find(item => item.id === Number(toggle.dataset.userToggle));
        if (user) toggleUser(user);
      }
    });
    el.kbInternal.addEventListener('change', () => {
      state.kbIncludeInternal = el.kbInternal.checked;
      loadKnowledge({ quiet: true });
    });
    el.kbSearch.addEventListener('input', () => {
      state.kbQuery = el.kbSearch.value;
      renderKnowledge();
    });
    el.kbTabStandards.addEventListener('click', () => setKbTab('standards'));
    el.kbTabCases.addEventListener('click', () => setKbTab('cases'));
    el.knowledgePane.addEventListener('click', (e) => {
      const tabBtn = e.target.closest('[data-kbtab]');
      if (tabBtn) { setKbTab(tabBtn.dataset.kbtab); return; }
      const seg = e.target.closest('[data-kbkind]');
      if (seg) {
        state.kbKind = seg.dataset.kbkind;
        if (state.kbKind === 'case') state.kbTab = 'cases';
        else if (state.kbKind === 'standard' || state.kbKind === 'rule') state.kbTab = 'standards';
        renderKnowledge();
        return;
      }
      const citeEl = e.target.closest('[data-cite]');
      if (citeEl) { openEvidence(citeEl.dataset.cite); return; }
      const act = e.target.closest('[data-act]');
      if (!act) return;
      if (act.dataset.act === 'case-open') openEvidence(act.dataset.case);
      else if (act.dataset.act === 'case-prefill') prefillCase(activeJob(), act.dataset.case);
    });
    el.modeInfo.addEventListener('click', () => toast('开发期使用 Mock 抽取；最后接入 Qwen3-VL-4B + GPU'));
    el.reportBtn.addEventListener('click', () => openArtifact(activeJob(), state.artifactTab || 'drawing'));

    el.jobSearch.addEventListener('input', () => {
      state.search = el.jobSearch.value;
      renderSidebar();
    });

    el.jobLists.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-job-id]');
      if (!btn) return;
      const job = state.jobs.find(j => j.id === btn.dataset.jobId);
      if (job) openJob(job);
    });

    // empty state
    el.startSample.addEventListener('click', startSampleFlow);
    el.openDemo.addEventListener('click', () => {
      const demo = state.jobs.find(j => j.demo);
      if (demo) openJob(demo);
    });
    el.askBoundary.addEventListener('click', () => {
      let job = activeJob();
      if (!job) { job = createJob({}); state.activeId = job.id; }
      addUser(job, '这个结果能直接用于制造吗？');
      job.updatedAt = Date.now();
      renderChat({ force: true });
      renderSidebar();
      respond(job, '这个结果能直接用于制造吗？');
    });

    // composer
    el.composer.addEventListener('submit', (e) => {
      e.preventDefault();
      const running = activeRunningRun();
      if (running) { cancelRun(running); toast('正在停止…'); return; }
      handleSend();
    });
    el.input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        el.composer.requestSubmit();
      }
    });
    el.input.addEventListener('input', autoGrow);
    el.attachBtn.addEventListener('click', () => el.fileInput.click());
    el.fileInput.addEventListener('change', () => {
      const file = el.fileInput.files && el.fileInput.files[0];
      acceptFile(file);
      el.fileInput.value = '';
    });
    el.attachRemove.addEventListener('click', () => setAttachment(null));

    // drag & drop on chat pane
    const hasFiles = (e) => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files');
    const pane = $('#chatpane');
    pane.addEventListener('dragenter', (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      state.dragDepth++;
      el.dropOverlay.hidden = false;
    });
    pane.addEventListener('dragover', (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = 'copy';
    });
    pane.addEventListener('dragleave', (e) => {
      if (!hasFiles(e)) return;
      state.dragDepth = Math.max(0, state.dragDepth - 1);
      if (state.dragDepth === 0) el.dropOverlay.hidden = true;
    });
    pane.addEventListener('drop', (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      state.dragDepth = 0;
      el.dropOverlay.hidden = true;
      const files = e.dataTransfer.files;
      if (files.length > 1) toast('一次只处理一张单页 PDF');
      acceptFile(files[0]);
    });

    // thread delegation
    el.thread.addEventListener('click', (e) => {
      const job = activeJob();
      if (!job) return;
      const citeEl = e.target.closest('[data-cite]');
      if (citeEl) { openEvidence(citeEl.dataset.cite); return; }
      const q = e.target.closest('[data-q]');
      if (q) {
        addUser(job, q.dataset.q);
        job.updatedAt = Date.now();
        renderChat({ force: true });
        renderSidebar();
        respond(job, q.dataset.q);
        return;
      }
      const act = e.target.closest('[data-act]');
      if (act) { handleAct(job, act.dataset.act, act); return; }
      const tab = e.target.closest('[data-tab]');
      if (tab) { openArtifactTab(job, tab.dataset.tab); return; }
      const img = e.target.closest('[data-img]');
      if (img) {
        const item = LIGHTBOX[img.dataset.img];
        if (item) openLightbox(item[0], item[1]);
      }
    });

    el.thread.addEventListener('submit', (e) => {
      const form = e.target.closest('form[data-form]');
      if (!form) return;
      e.preventDefault();
      const job = activeJob();
      if (!job) return;
      const msg = findMessage(job, form.dataset.msg);
      if (!msg) return;
      if (form.dataset.form === 'conditions') submitConditions(job, msg, form);
      else if (form.dataset.form === 'rerun') submitRerun(job, msg, form);
      else if (form.dataset.form === 'approval') submitApproval(job, msg, form);
    });

    el.thread.addEventListener('input', (e) => {
      const range = e.target.closest('input[type="range"]');
      if (range) {
        const out = range.parentElement.querySelector('output');
        if (out) out.value = `${range.value}%`;
      }
      const job = activeJob();
      const form = e.target.closest('form[data-form="approval"]');
      if (job && form) {
        const msg = findMessage(job, form.dataset.msg);
        const block = msg?.blocks.find(b => b.type === 'approval');
        if (block) block.values = readApprovalForm(form);
      }
    });

    el.thread.addEventListener('change', (e) => {
      const job = activeJob();
      const approval = e.target.closest('.approvalcard');
      if (job && approval) {
        const form = approval.matches('form[data-form="approval"]') ? approval : approval.querySelector('form[data-form="approval"]');
        const msg = form ? findMessage(job, form.dataset.msg) : null;
        const block = msg?.blocks.find(b => b.type === 'approval');
        if (block) {
          block.values = readApprovalForm(approval);
          const submit = approval.querySelector('button[type="submit"]');
          if (submit) submit.disabled = !block.values.ack;
        }
      }
    });

    // artifact
    el.artifactClose.addEventListener('click', () => closeArtifact());
    el.artifactExport.addEventListener('click', () => downloadJson(activeJob()));
    el.artifactBody.addEventListener('click', (e) => {
      const job = activeJob();
      if (!job) return;
      const citeEl = e.target.closest('[data-cite]');
      if (citeEl) { openEvidence(citeEl.dataset.cite); return; }
      const tab = e.target.closest('[data-tab]');
      if (tab) { setArtifactTab(tab.dataset.tab, true); return; }
      const filter = e.target.closest('[data-filter]');
      if (filter) {
        state.filter = filter.dataset.filter;
        renderArtifact(true);
        return;
      }
      const act = e.target.closest('[data-act]');
      if (act) { handleAct(job, act.dataset.act, act); return; }
      const img = e.target.closest('[data-img]');
      if (img) {
        const src = img.tagName === 'IMG' ? img.getAttribute('src') : img.querySelector('img')?.getAttribute('src');
        const cap = img.closest('.fig')?.querySelector('.fig__cap')?.textContent?.trim();
        openLightbox(src || LIGHTBOX[img.dataset.img]?.[0] || '', cap || LIGHTBOX[img.dataset.img]?.[1] || '预览图');
      }
    });
    el.artifactBody.addEventListener('keydown', (e) => {
      const tab = e.target.closest('[role="tab"]');
      if (!tab) return;
      if (e.key === 'ArrowRight') { e.preventDefault(); focusNextTab(1); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); focusNextTab(-1); }
      else if (e.key === 'Home') { e.preventDefault(); setArtifactTab('drawing', true); }
      else if (e.key === 'End') { e.preventDefault(); setArtifactTab('json', true); }
    });

    // evidence drawer
    el.evidenceClose.addEventListener('click', () => closeEvidence());
    el.evidence.addEventListener('click', (e) => {
      if (e.target === el.evidence) closeEvidence();
    });
    el.evidence.addEventListener('close', () => {
      const trigger = state.evidenceTrigger;
      state.evidenceTrigger = null;
      if (trigger && trigger.isConnected) trigger.focus({ preventScroll: true });
    });
    el.evidenceFoot.addEventListener('click', (e) => {
      const act = e.target.closest('[data-act]');
      if (!act) return;
      if (act.dataset.act === 'copy-cite' || act.dataset.act === 'copy-case') {
        copyText(act.dataset.copy || '', '已复制');
      } else if (act.dataset.act === 'use-source') {
        applySourceToProcess(activeJob(), act.dataset.cite);
      } else if (act.dataset.act === 'use-case') {
        prefillCase(activeJob(), act.dataset.case);
      }
    });

    // lightbox
    el.lightboxClose.addEventListener('click', () => el.lightbox.close());
    el.lightbox.addEventListener('click', (e) => {
      if (e.target === el.lightbox) el.lightbox.close();
    });

    // keyboard
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        if (el.evidence.open) return;
        if (el.lightbox.open) return;
        if (el.kbIngestDialog.open || el.userDialog.open) return;
        if (state.artifactOpen) { closeArtifact(); return; }
        if (state.view === 'knowledge') { closeKnowledge(); return; }
        if (state.view === 'users') { closeUsers(); return; }
        closeSidebar();
      }
    });

    window.addEventListener('resize', () => {
      if (window.innerWidth > 900) closeSidebar();
    });
  }

  /* ---------------------------------- init ---------------------------------- */

  function init() {
    initTheme();
    bindEvents();
    bootAuth();
  }

  init();
})();
