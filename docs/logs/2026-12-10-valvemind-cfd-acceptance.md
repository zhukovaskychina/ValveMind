# ValveMind CFD 验收记录（2026-12-10）

## 样例

| 项 | 值 |
|---|---|
| 样例 PDF | `app/demo/sample.pdf`（合成图纸，无厂商数据） |
| SHA-256 | `78330cb469a6867fd38eac0c31987a0d3772df89b08e2a2c6fccede405678527` |
| 参数 | `app/demo/sample_params.json` |
| 工况 | DN150 / PN16 / WCB / 13Cr / RF，水 20°C，入口 2 m/s，出口 101.325 kPa(abs)，允许 ΔP 10 kPa，开度 100%，coarse |

## fake 模式（UI/离线演示）

命令：

```bash
VALVEMIND_FAKE_PIPELINE=1 python -m scripts.run_demo_job
```

结果（2026-12-10，本机）：

| 项 | 值 |
|---|---|
| 报告 | `outputs/jobs/demo/report.json` |
| UI 报告 | `outputs/jobs/demo/ui_report.json` |
| 结论 | hydraulic_feasible = true |
| ΔP | 4.2 kPa（合成指标，不是 CFD） |
| Kv | 640.3 m³/h @ 1 bar（2D 等效，合成） |
| vmax | 3.40 m/s（合成） |
| pmin | 98.7 kPa(abs)（合成） |
| 标准图 | `outputs/jobs/demo/cfd/plots/{velocity,pressure,residuals}.png` |
| provenance | `pipeline=fake`，`openfoam=synthetic` |

fake 结果只验证链路与 UI，不用于任何工程判断。

## 真实 CFD（Docker / OpenFOAM 2312）

命令：

```bash
docker compose run --rm --entrypoint python valvemind -m scripts.run_demo_job
```

镜像：`opencfd/openfoam-run:2312`
镜像 digest：`sha256:8d411a033af4a841c98ccaab7a49407812a6d78ba22e501fa1c92b2038d39a76`

### 图纸轮廓 → CFD 几何

`build_geometry(..., drawing_path=...)` 先尝试从图纸剖面提取真实 2D 流道：

- 读取 PDF 矢量路径，按路径断点拆分子路径，取 even-odd 填充的内孔；
- 用“宽度 ≥ 1.5×左右端面长度、左右端面等长同高”识别流道，避免把阀体外轮廓或表格当成流道；
- 以 `face_to_face_mm` 标定比例（样例：280 pt ↔ 280 mm，1.000 mm/pt）；
- 沿左右端面接上 upstream/downstream 直管段，输出闭合多边形；
- 提取失败时回退参数化模板，并在 assumptions 写明原因。

样例提取结果：1 页、12 个顶点、流道高 90 mm，含上下阀腔（非对称）。图纸流道高与阀座通径表值 135 mm 偏差 33%，报告写入 assumption，Kv 特征深度改取图纸流道高。报告 `geometry.source = drawing`。

### 真实 CFD 结果（图纸轮廓）

结果（2026-12-11，Docker 29.8.0，OpenFOAM 2312）：

| 项 | 值 |
|---|---|
| 求解器 | simpleFoam + kOmegaSST |
| 网格 | 从图纸轮廓生成 gmsh 2D 中截面，挤出单层棱柱（wedge），coarse（按流道高度加密到 9 mm） |
| 网格单元数 | 7,084 |
| 迭代/收敛 | 411 次迭代，SIMPLE 收敛（残差控制 1e-4） |
| 结论 | hydraulic_feasible = true |
| ΔP | 0.4311 kPa |
| Kv | 888.2 m³/h @ 1 bar（2D 等效，特征深度 = 图纸流道高 90 mm） |
| vmax | 2.23 m/s |
| pmin | 101.16 kPa(abs) |
| 总耗时 | 约 11 s（含网格、求解、后处理、绘图） |
| 标准图 | `outputs/jobs/demo/cfd/plots/{velocity,pressure,residuals}.png` |

同一脚本使用模板几何时也验证通过（4,202 单元、438 迭代、ΔP 0.3785 kPa），说明提取与回退两条路径都可用。

### 复现过程中修正的问题

1. 几何坐标为 mm，直接写入 CFD 网格导致 Re 放大 1000 倍、求解发散 → `generate_mesh` 统一换算为 m。
2. gmsh 体网格默认剖分为四面体，斜向内部面破坏 `empty` 二维假设，Uz 分量爆炸 → 挤出时 `recombine=True` 生成棱柱。
3. 复用 case 目录时旧时间步（不同网格）残留，`foamToVTK -latestTime` 读取到旧场 → `write_case` 清理旧数值时间目录与 VTK 输出。
4. 出口压力按运动学压力写入（`p/ρ`）；湍流字典改用 `constant/turbulenceProperties`（`RASModel kOmegaSST`）。
5. 图纸轮廓为逆时针、重复点与闭合边让简化器丢顶点，inlet 面消失 → 简化器改为环状去重/去共线，闭合边单独补齐。
6. 图纸流道高 90 mm 时 coarse 网格仅 6 层，求解发散 → 图纸几何按 `contour_bore_mm/10` 加密（9 mm，10 层）后收敛。

## 已知限制

- 2D 中截面、无实验验证；结论只用于趋势/初步判断。
- 几何优先取自图纸剖面轮廓；图纸无闭合流道时回退参数化模板，两者都在报告中标注 `geometry.source`。
- Kv 为 2D 等效：模板几何取阀座通径，图纸轮廓取图纸流道高，不能直接对比厂商 3D Kv。
- 开度 < 100% 时，模板几何会跑用户工况 + 100% 参考 case；参考 case 失败不阻断用户结论，100% Kv 标 unavailable。图纸轮廓不随开度变化，因此不跑参考 case，100% Kv 标 unavailable。
- 空化指数只作诊断参考，不是判据。
- v1 图纸抽取为 mock/manual；v1.1 再接 VL。
- 自定义图、案例检索、知识库 RAG 不在 v1。
