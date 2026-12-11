/* ValveMind prototype data — all values are demo-only and contain no customer data. */
window.VM_DATA = (() => {
  'use strict';

  const VALVE_TYPES = {
    gate: '闸阀',
    globe: '截止阀',
    ball: '球阀',
    check: '止回阀',
    butterfly: '蝶阀'
  };

  const FLUIDS = {
    water: { label: '水', rho: 998, mu: 0.001002, pv: 2.34, temp: 20 },
    air: { label: '空气', rho: 1.204, mu: 0.00001825, pv: 0, temp: 20 },
    steam: { label: '饱和蒸汽', rho: 0.598, mu: 0.000013, pv: 101.3, temp: 100 },
    oil: { label: '油', rho: 850, mu: 0.05, pv: 0.1, temp: 20 }
  };

  const MESH = {
    coarse: { label: '粗', cells: 92100, iterations: 480, yplus: '28–70' },
    medium: { label: '中', cells: 186420, iterations: 620, yplus: '35–85' },
    fine: { label: '细', cells: 372840, iterations: 840, yplus: '18–45' }
  };

  const DEFAULTS = {
    valveType: 'gate',
    dn: 150,
    pn: 16,
    opening: 100,
    fluid: 'water',
    temp: 20,
    inletMode: 'flow',
    inletValue: 180,
    outletPressure: 0.30,
    dpAllow: 50,
    vmaxAllow: 4.0,
    pMargin: 10,
    mesh: 'medium',
    batch: 50,
    surface: 'epoxy'
  };

  const BASE = {
    flow: 180,
    dp: 4.2,
    kv: 878,
    vmax: 3.1,
    pmin: 298.9,
    pminRel: -1.1,
    sigma: 61.8,
    inletV: 2.83,
    solverTime: 42
  };

  const SAMPLE = {
    meta: {
      drawingNo: 'GV-2026-0182',
      title: '闸阀装配图',
      valve: 'PN16 DN150 闸阀',
      revision: 'B',
      date: '2026-12-10',
      scale: '1:5',
      sheet: '1/1',
      format: 'A3'
    },
    valve: {
      type: '闸阀',
      typeCode: 'gate',
      dn: 'DN150',
      pn: 'PN16',
      bodyMaterial: 'WCB',
      trimMaterial: '13Cr',
      packing: '柔性石墨',
      flange: 'RF 法兰',
      operation: '手轮',
      faceToFace: '280 mm',
      height: '620 mm',
      standards: ['GB/T 12234', 'GB/T 13927']
    },
    bom: [
      { no: 1, name: '阀体', material: 'WCB', qty: 1, code: 'GV-001' },
      { no: 2, name: '阀盖', material: 'WCB', qty: 1, code: 'GV-002' },
      { no: 3, name: '闸板', material: '13Cr', qty: 1, code: 'GV-003' },
      { no: 4, name: '阀杆', material: '2Cr13', qty: 1, code: 'GV-004' },
      { no: 5, name: '填料', material: '柔性石墨', qty: 2, code: 'GV-005' },
      { no: 6, name: '垫片', material: '石墨 + 不锈钢', qty: 1, code: 'GV-006' },
      { no: 7, name: '螺栓', material: '35CrMo', qty: 8, code: 'GV-007' },
      { no: 8, name: '螺母', material: '35CrMo', qty: 8, code: 'GV-008' },
      { no: 9, name: '手轮', material: '铸铁', qty: 1, code: 'GV-009' }
    ],
    dimensions: [
      { code: 'L', name: '结构长度', value: '280 ±2', status: 'ok' },
      { code: 'H', name: '总高', value: '620 ±3', status: 'ok' },
      { code: 'D', name: '法兰外径', value: 'Ø285 ±1.5', status: 'ok' },
      { code: 'D1', name: '螺栓孔中心圆', value: 'Ø240', status: 'warn', note: '缺少公差标注' }
    ],
    notes: [
      '未注公差按 GB/T 1804-m。',
      '阀体材料 WCB，阀座密封面堆焊 13Cr，厚度 ≥ 3 mm。',
      '装配后进行壳体强度与密封试验，按 GB/T 13927。'
    ]
  };

  const CHECKS = [
    {
      id: 'C-01',
      title: '标题栏与图号完整',
      detail: '图号、版本、比例、日期与幅面均已标注，图纸可追溯。',
      severity: 'pass',
      source: '图纸 · 标题栏',
      rule: 'D-01',
      expected: '完整',
      actual: 'GV-2026-0182 · Rev.B · 1:5 · A3'
    },
    {
      id: 'C-02',
      title: '压力等级与材料匹配',
      detail: 'WCB 阀体适用于 PN16 / DN150 的常规水工况，材料与压力等级匹配。',
      severity: 'pass',
      source: '图纸 · 标题栏 / 明细栏',
      rule: 'M-01',
      expected: 'WCB + PN16',
      actual: 'WCB + PN16'
    },
    {
      id: 'C-03',
      title: '法兰型式与标准一致',
      detail: 'RF 法兰尺寸与 DN150 / PN16 标准法兰一致，密封面型式正确。',
      severity: 'pass',
      source: '图纸 · 法兰视图',
      rule: 'F-02',
      expected: 'RF · DN150 · PN16',
      actual: 'RF · DN150 · PN16'
    },
    {
      id: 'C-04',
      title: '结构长度在标准范围',
      detail: '结构长度 L280 ±2 与 GB/T 12221 中 DN150 闸阀的短系列一致。',
      severity: 'pass',
      source: '图纸 · 尺寸 L',
      rule: 'D-02',
      expected: '280 ±2 mm',
      actual: '280 ±2 mm'
    },
    {
      id: 'C-05',
      title: '明细栏数量与标注一致',
      detail: '明细栏 9 项零件与图中 1–9 号标注一一对应，无缺项。',
      severity: 'pass',
      source: '图纸 · 明细栏',
      rule: 'M-03',
      expected: '9 项',
      actual: '9 项 / 9 个标注'
    },
    {
      id: 'C-06',
      title: '公称压力覆盖工况',
      detail: 'PN16 的额定压力高于当前 0.3 MPa 工况，满足压力等级要求。',
      severity: 'pass',
      source: '图纸 + 工况输入',
      rule: 'P-02',
      expected: '≥ 0.30 MPa',
      actual: 'PN16 (1.6 MPa)'
    },
    {
      id: 'C-07',
      title: 'D1 尺寸缺少公差',
      detail: 'Ø240 螺栓孔中心圆未标注公差，法兰装配存在累计偏差风险。',
      severity: 'warn',
      source: '图纸 · 尺寸 D1',
      rule: 'D-04',
      expected: 'Ø240 ±1.0',
      actual: 'Ø240（无公差）'
    },
    {
      id: 'C-08',
      title: '填料规格未注明',
      detail: '明细栏填料仅写“柔性石墨”，未注明截面尺寸与圈数，采购与装配存在歧义。',
      severity: 'warn',
      source: '明细栏 · 序号 5',
      rule: 'M-02',
      expected: '截面 / 圈数',
      actual: '柔性石墨（仅材料）'
    },
    {
      id: 'C-09',
      title: '工艺信息不完整',
      detail: '缺少热处理制度、NDT 抽检比例与密封面粗糙度，需在工艺确认时补充。',
      severity: 'warn',
      source: '图纸 · 技术要求',
      rule: 'P-01',
      expected: '热处理 / NDT / 粗糙度',
      actual: '未标注'
    }
  ];

  const PROCESS = [
    {
      step: 10,
      name: '下料',
      param: 'WCB 毛坯；按 L280 留 3 mm 加工余量',
      source: { type: 'drawing', label: '图纸 · L280' },
      status: 'have'
    },
    {
      step: 20,
      name: '粗加工',
      param: '车法兰密封面、阀座孔与阀杆孔',
      source: { type: 'drawing', label: '图纸 · 阀体' },
      status: 'have'
    },
    {
      step: 30,
      name: '热处理',
      param: '正火 + 回火；硬度 ≤ 197 HB',
      source: { type: 'rule', label: '规则 R-07' },
      status: 'missing',
      missingKey: 'heat',
      missingLabel: '热处理制度'
    },
    {
      step: 40,
      name: '阀座堆焊',
      param: '13Cr 堆焊，厚度 ≥ 3 mm，结合面无裂纹',
      source: { type: 'drawing', label: '技术要求 · 2' },
      status: 'have'
    },
    {
      step: 50,
      name: '精加工',
      param: '阀座与阀杆配合面精车，保留研磨余量',
      source: { type: 'rule', label: '规则 R-11' },
      status: 'missing',
      missingKey: 'ra',
      missingLabel: '密封面粗糙度'
    },
    {
      step: 55,
      name: '密封面研磨',
      param: '阀座密封面 Ra 0.4–0.8 μm，着色检查 ≥ 80%',
      source: { type: 'standard', label: 'GB/T 12234' },
      status: 'have'
    },
    {
      step: 60,
      name: '无损检测',
      param: '焊缝 / 铸件抽检，按合同比例执行',
      source: { type: 'rule', label: '规则 R-09' },
      status: 'missing',
      missingKey: 'ndt',
      missingLabel: 'NDT 抽检比例'
    },
    {
      step: 70,
      name: '装配',
      param: '填料 2 圈；螺栓 120 N·m 对角预紧',
      source: { type: 'drawing', label: '明细栏 · 5/7' },
      status: 'have'
    },
    {
      step: 80,
      name: '压力试验',
      param: '壳体 1.5×PN；密封 1.1×PN；保压 5 min',
      source: { type: 'standard', label: 'GB/T 13927' },
      status: 'have'
    },
    {
      step: 90,
      name: '表面处理',
      param: '环氧涂层 80–120 μm（外表面）',
      source: { type: 'option', label: '选项 · 环氧' },
      status: 'have'
    },
    {
      step: 100,
      name: '铭牌与标识',
      param: '按 GB/T 12220 标注 DN / PN / 材质 / 流向',
      source: { type: 'standard', label: 'GB/T 12220' },
      status: 'have'
    },
    {
      step: 110,
      name: '包装',
      param: '法兰面保护；干燥剂；木箱',
      source: { type: 'rule', label: '规则 P-14' },
      status: 'have'
    }
  ];

  const MISSING = [
    {
      key: 'heat',
      step: 30,
      label: '热处理制度',
      hint: '正火 + 回火，硬度 ≤ 197 HB',
      field: 'pHeat'
    },
    {
      key: 'ndt',
      step: 60,
      label: 'NDT 抽检比例',
      hint: '对接焊缝 RT 20%',
      field: 'pNdt'
    },
    {
      key: 'ra',
      step: 50,
      label: '密封面粗糙度',
      hint: 'Ra 0.8 μm',
      field: 'pRa'
    }
  ];

  const PROCESS_REVIEW = {
    status: 'pending',
    reviewer: null,
    confirmedAt: null,
    note: ''
  };

  const STAGES = [
    {
      id: 'convert',
      label: '图纸转换',
      sub: 'PDF 首页 → PNG 300 DPI',
      ms: 700,
      tool: 'convert_pdf',
      logs: [
        '[convert] input GV-2026-0182.pdf · 1 page',
        '[convert] render 300 DPI · 4961 × 3508 px',
        '[convert] saved outputs/jobs/{id}/drawing/page-1.png'
      ],
      obs: '1 页 · 300 DPI · 4961 × 3508 px',
      obsDetail: '首页已转为 RGB PNG，原始 PDF 保留在任务目录。'
    },
    {
      id: 'extract',
      label: '图纸抽取',
      sub: 'Mock 字段与明细抽取',
      ms: 1400,
      tool: 'extract_drawing',
      logs: [
        '[extract] mode=mock · model=qwen3-vl-4b-instruct (placeholder)',
        '[extract] fields=12 · parts=9 · dimensions=4',
        '[extract] confidence valve.type=0.98 dn=0.97 pn=0.96',
        '[extract] warn D1 公差缺失 · 填料规格不完整'
      ],
      obs: '闸阀 · DN150 · PN16 · 9 个零件',
      obsDetail: '抽取 12 个字段、9 项明细、4 个尺寸；D1 公差与填料规格被标记为待确认。Mock 模式使用示例值。'
    },
    {
      id: 'checks',
      label: '规则校验',
      sub: '尺寸 / 材料 / 标准',
      ms: 900,
      tool: 'check_drawing',
      logs: [
        '[checks] 9 deterministic rules',
        '[checks] pass=6 · warn=3 · error=0',
        '[checks] C-07 Ø240 tolerance missing',
        '[checks] C-09 process info incomplete'
      ],
      obs: '6 通过 · 3 待确认 · 0 错误',
      obsDetail: 'C-07 螺栓孔中心圆缺公差；C-08 填料规格未注明；C-09 缺少热处理 / NDT / 粗糙度。',
      decision: {
        title: '继续，但标记人工确认',
        body: '图纸缺省不阻断 CFD；工艺信息在冻结前必须补齐。'
      }
    },
    {
      id: 'process',
      label: '工艺建议',
      sub: '工序 · 来源 · 缺失信息',
      ms: 1100,
      tool: 'suggest_process',
      logs: [
        '[process] ruleset valve-process-v0.3 · 12 steps',
        '[process] sources drawing=4 rule=4 standard=3 option=1',
        '[process] missing heat_treatment · ndt_ratio · seat_roughness',
        '[process] human confirmation required before freeze'
      ],
      obs: '12 道工序 · 3 项缺失信息',
      obsDetail: '工艺路线按图纸、规则库、标准与选项生成；3 项缺失信息需工艺工程师确认。',
      decision: {
        title: '工艺待人工确认，CFD 先行',
        body: 'CFD 只依赖几何与工况，可以先运行；制造放行必须等待工艺确认。'
      }
    },
    {
      id: 'geometry',
      label: '参数化几何',
      sub: '2D 中截面 · 边界条件',
      ms: 900,
      tool: 'build_geometry',
      logs: [
        '[geom] gate valve DN150 PN16 · 2D mid-plane',
        '[geom] opening {opening}% · seat passage {gap} mm',
        '[geom] boundaries inlet / outlet / wall / symmetry',
        '[geom] saved outputs/jobs/{id}/cfd/geometry.step'
      ],
      obs: '二维中截面 · 6 个边界',
      obsDetail: '按图纸 L280 / DN150 参数化；入口 4D、出口 6D 延长段，阀座间隙 {gap} mm。'
    },
    {
      id: 'mesh',
      label: '网格划分',
      sub: 'gmsh · 边界层加密',
      ms: 1200,
      tool: 'build_mesh',
      logs: [
        '[mesh] gmsh 4.13.1 · size 3.2 mm',
        '[mesh] cells={cells} · y+ {yplus}',
        '[mesh] min orthogonality 0.71 · max skewness 0.62',
        '[mesh] saved outputs/jobs/{id}/cfd/case/constant/polyMesh'
      ],
      obs: '{cells} 单元 · y+ {yplus}',
      obsDetail: '中等级网格；阀座与下游射流区局部加密，壁面使用 k-ω SST 壁面函数。'
    },
    {
      id: 'solve',
      label: 'OpenFOAM 求解',
      sub: 'simpleFoam · kOmegaSST',
      ms: 2600,
      tool: 'run_openfoam',
      logs: [
        '[openfoam] simpleFoam · kOmegaSST · steady incompressible',
        '[openfoam] Time = 100 · Ux 1.2e-02 · p 4.1e-03',
        '[openfoam] Time = 300 · Ux 1.1e-03 · p 8.7e-04',
        '[openfoam] Time = 500 · Ux 2.3e-04 · p 1.4e-04',
        '[openfoam] Time = 620 · Ux 4.1e-05 · p 8.4e-05',
        '[openfoam] converged · 620 iterations'
      ],
      obs: '620 步收敛 · 末次残差 8.4e-5',
      obsDetail: '压力与速度残差均低于 1e-4；监测点压降在最后 80 步波动 < 0.5%。',
      decision: {
        title: '收敛，进入后处理',
        body: '残差与监测量均稳定；继续提取 ΔP、Kv、vmax、pmin 与 σ。'
      }
    },
    {
      id: 'post',
      label: '后处理',
      sub: '指标 · 云图 · 汽蚀',
      ms: 1000,
      tool: 'postprocess',
      logs: [
        '[post] ΔP={dp} kPa · Kv={kv} m³/h',
        '[post] vmax={vmax} m/s @ seat downstream',
        '[post] pmin={pmin} kPa · σ={sigma}',
        '[post] contours velocity.png pressure.png'
      ],
      obs: 'ΔP {dp} kPa · Kv {kv} · vmax {vmax} m/s',
      obsDetail: '最低压力 {pmin} kPa（相对出口 {pminRel} kPa）；汽蚀指数 σ={sigma}。',
      decision: {
        title: '水力判定完成',
        body: 'ΔP {dp} ≤ {dpAllow} kPa；vmax {vmax} ≤ {vmaxAllow} m/s；pmin {pmin} ≥ {pminLimit} kPa；σ {sigma} ≥ 1.5。'
      }
    },
    {
      id: 'report',
      label: '报告汇总',
      sub: '三张卡片 · 追溯链',
      ms: 800,
      tool: 'assemble_report',
      logs: [
        '[report] checks=6 pass / 3 warn',
        '[report] process=12 steps / 3 missing',
        '[report] hydraulic verdict={verdict}',
        '[report] artifacts report.json · summary.md · contours',
        '[report] job finished in {duration}'
      ],
      obs: '报告已生成 · 3 张卡片',
      obsDetail: '图纸校验、工艺路线、CFD 结果与追溯链写入 outputs/jobs/{id}/report.json。'
    }
  ];

  const RERUN_STAGE_IDS = ['geometry', 'mesh', 'solve', 'post'];

  const ASSUMPTIONS = [
    '二维中截面，稳态、不可压、单相流动',
    'k-ω SST 湍流模型，壁面函数处理近壁区',
    '闸板全开，忽略阀杆、填料腔与法兰螺栓',
    '入口均匀速度，出口定压，壁面无滑移',
    '等温 20°C 水，忽略空化与流固耦合'
  ];

  const BOUNDARIES = [
    '仅闸阀；球阀 / 截止阀 / 蝶阀未覆盖',
    '不含结构强度、磨损、振动与噪声',
    '工艺可行性由工艺工程师确认',
    '不替代型式试验或第三方认证'
  ];

  const QA_STARTERS = [
    '为什么判定水力可行？',
    '哪些工艺参数还缺失？',
    '最大流速出现在哪里？',
    '开度降到 50% 会怎样？',
    '这个结果能直接用于制造吗？'
  ];

  const KNOWLEDGE = [
    {
      id: 'kb-12234-5-3',
      kind: 'standard',
      docId: 'GB/T 12234-2019',
      title: '石油、石化及相关工业用钢制闸阀',
      standard: 'GB/T 12234-2019',
      version: '2019',
      effective: '2020-07-01',
      status: 'current',
      clause: '5.3',
      page: 7,
      sensitivity: 'public',
      excerpt: 'DN150 闸阀的结构长度按短系列选用；结构长度应在图纸中标明，并与法兰型式、压力等级匹配。',
      context: '本次图纸标注 L280，规则 D-02 按短系列校核通过。',
      tags: ['结构长度', 'DN150', '闸阀'],
      demo: true
    },
    {
      id: 'kb-12234-4-2',
      kind: 'standard',
      docId: 'GB/T 12234-2019',
      title: '石油、石化及相关工业用钢制闸阀',
      standard: 'GB/T 12234-2019',
      version: '2019',
      effective: '2020-07-01',
      status: 'current',
      clause: '4.2',
      page: 5,
      sensitivity: 'public',
      excerpt: '阀体材料应与介质、温度和压力等级相适应；碳钢阀体常用 WCB，密封面可采用 13Cr 堆焊。',
      context: '图纸阀体为 WCB，密封面为 13Cr，规则 M-01 判定材料与压力等级匹配。',
      tags: ['材料', 'WCB', '13Cr'],
      demo: true
    },
    {
      id: 'kb-13927-6-1',
      kind: 'standard',
      docId: 'GB/T 13927-2022',
      title: '工业阀门 压力试验',
      standard: 'GB/T 13927-2022',
      version: '2022',
      effective: '2023-07-01',
      status: 'current',
      clause: '6.1',
      page: 9,
      sensitivity: 'public',
      excerpt: '壳体强度试验压力为 1.5 倍公称压力；密封试验压力为 1.1 倍公称压力，保压时间不少于 5 min。',
      context: '工艺路线第 80 步压力试验按此执行；数值为演示用条款摘要。',
      tags: ['压力试验', '壳体', '密封'],
      demo: true
    },
    {
      id: 'kb-12220-7-1',
      kind: 'standard',
      docId: 'GB/T 12220-2015',
      title: '工业阀门 标志',
      standard: 'GB/T 12220-2015',
      version: '2015',
      effective: '2016-07-01',
      status: 'current',
      clause: '7.1',
      page: 4,
      sensitivity: 'public',
      excerpt: '阀门铭牌应标注公称尺寸、公称压力、材料、流向和制造厂信息。',
      context: '工艺路线第 100 步铭牌与标识按此执行。',
      tags: ['铭牌', '标识'],
      demo: true
    },
    {
      id: 'rule-r07',
      kind: 'rule',
      docId: 'R-07',
      title: '碳钢阀体热处理规则',
      standard: '演示工艺规则 R-07',
      version: 'v1',
      effective: '2026-01-01',
      status: 'current',
      clause: 'R-07',
      page: null,
      sensitivity: 'public',
      excerpt: 'WCB 阀体在粗加工后安排正火 + 回火；硬度不大于 197 HB，具体制度按材料与壁厚复核。',
      context: '工艺路线第 30 步当前标记为缺失项，需要工艺工程师确认。',
      tags: ['热处理', 'WCB'],
      processField: 'heat',
      processValue: '正火 + 回火，硬度 ≤ 197 HB',
      demo: true
    },
    {
      id: 'rule-r09',
      kind: 'rule',
      docId: 'R-09',
      title: '焊缝与铸件无损检测规则',
      standard: '演示工艺规则 R-09',
      version: 'v1',
      effective: '2026-01-01',
      status: 'current',
      clause: 'R-09',
      page: null,
      sensitivity: 'public',
      excerpt: '对接焊缝按合同比例做 RT；无合同要求时，演示默认 20% 抽检，发现超标缺陷时加倍复检。',
      context: '工艺路线第 60 步当前标记为缺失项，需要人工确认抽检比例。',
      tags: ['NDT', 'RT'],
      processField: 'ndt',
      processValue: 'RT 20%（对接焊缝）',
      demo: true
    },
    {
      id: 'rule-r11',
      kind: 'rule',
      docId: 'R-11',
      title: '密封面精加工与研磨规则',
      standard: '演示工艺规则 R-11',
      version: 'v1',
      effective: '2026-01-01',
      status: 'current',
      clause: 'R-11',
      page: null,
      sensitivity: 'public',
      excerpt: '阀座与阀杆配合面精车后保留研磨余量；密封面最终 Ra 0.4–0.8 μm，着色检查覆盖不少于 80%。',
      context: '工艺路线第 50 / 55 步引用此规则。',
      tags: ['粗糙度', '研磨'],
      processField: 'ra',
      processValue: 'Ra 0.8 μm',
      demo: true
    },
    {
      id: 'kb-12234-6-2',
      kind: 'standard',
      docId: 'GB/T 12234-2019',
      title: '石油、石化及相关工业用钢制闸阀',
      standard: 'GB/T 12234-2019',
      version: '2019',
      effective: '2020-07-01',
      status: 'current',
      clause: '6.2',
      page: 10,
      sensitivity: 'public',
      excerpt: '密封面应平整、无裂纹和气孔；密封副材料应与介质相容，必要时进行堆焊或表面硬化处理。',
      context: '图纸技术要求 #2 要求 13Cr 堆焊，厚度 ≥ 3 mm。',
      tags: ['密封面', '堆焊'],
      demo: true
    }
  ];

  const CASES = [
    {
      id: 'case-2026-0117',
      kind: 'case',
      caseId: 'CASE-2026-0117',
      title: 'DN150 PN16 闸阀 · 50% 开度',
      valve: 'PN16 DN150 闸阀',
      material: 'WCB / 13Cr',
      date: '2026-11-17',
      similarity: 0.86,
      source: 'synthetic',
      sensitivity: 'public',
      review: 'confirmed',
      reviewer: '工艺组',
      conditions: { fluid: 'water', temp: 20, flow: 180, outletPressure: 0.30, opening: 50 },
      metrics: { deltaP: 23.1, kv: 375, vmax: 5.51, pmin: 296.5, sigma: 19.4 },
      verdict: '水力不可行',
      feasible: false,
      summary: '50% 开度下 vmax 5.51 m/s，超过 4.0 m/s 限值；建议开度 ≥ 75% 或扩大阀座喉部。',
      note: '历史参考，不是当前结论；数值不参与本次判定。'
    },
    {
      id: 'case-2026-0092',
      kind: 'case',
      caseId: 'CASE-2026-0092',
      title: 'DN150 PN16 闸阀 · 全开',
      valve: 'PN16 DN150 闸阀',
      material: 'WCB / 13Cr',
      date: '2026-10-28',
      similarity: 0.74,
      source: 'synthetic',
      sensitivity: 'public',
      review: 'confirmed',
      reviewer: '工艺组',
      conditions: { fluid: 'water', temp: 20, flow: 180, outletPressure: 0.30, opening: 100 },
      metrics: { deltaP: 4.2, kv: 878, vmax: 3.1, pmin: 298.9, sigma: 61.8 },
      verdict: '水力可行',
      feasible: true,
      summary: '全开工况通过；ΔP 4.2 kPa，vmax 3.1 m/s。可作为同口径闸阀的参考，但仍需按当前图纸重算。',
      note: '历史参考，不是当前结论；数值不参与本次判定。'
    }
  ];

  const SOURCE_TYPES = {
    drawing: { label: '图纸', tone: 'info' },
    rule: { label: '规则库', tone: 'violet' },
    standard: { label: '标准', tone: 'good' },
    option: { label: '选项', tone: 'warn' },
    manual: { label: '人工', tone: 'accent' }
  };

  return {
    VALVE_TYPES,
    FLUIDS,
    MESH,
    DEFAULTS,
    BASE,
    SAMPLE,
    CHECKS,
    PROCESS,
    MISSING,
    PROCESS_REVIEW,
    STAGES,
    RERUN_STAGE_IDS,
    ASSUMPTIONS,
    BOUNDARIES,
    QA_STARTERS,
    KNOWLEDGE,
    CASES,
    SOURCE_TYPES
  };
})();
