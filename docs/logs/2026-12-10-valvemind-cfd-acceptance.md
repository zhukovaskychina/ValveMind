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

结果（2026-12-11，Docker 29.8.0，OpenFOAM 2312）：

| 项 | 值 |
|---|---|
| 求解器 | simpleFoam + kOmegaSST |
| 网格 | gmsh 2D 中截面挤出为单层棱柱（wedge），coarse |
| 网格单元数 | 4,202 |
| 迭代/收敛 | 438 次迭代，SIMPLE 收敛（残差控制 1e-4） |
| 结论 | hydraulic_feasible = true |
| ΔP | 0.3785 kPa |
| Kv | 2132.9 m³/h @ 1 bar（2D 等效，特征深度 = 阀座通径 135 mm） |
| vmax | 2.25 m/s |
| pmin | 100.67 kPa(abs) |
| 总耗时 | 约 37 s（含网格、求解、后处理、绘图） |
| 标准图 | `outputs/jobs/demo/cfd/plots/{velocity,pressure,residuals}.png` |

复现性：相同参数重复运行得到一致结果（438 迭代、ΔP 0.3785 kPa）。

### 复现过程中修正的问题

1. 几何坐标为 mm，直接写入 CFD 网格导致 Re 放大 1000 倍、求解发散 → `generate_mesh` 统一换算为 m。
2. gmsh 体网格默认剖分为四面体，斜向内部面破坏 `empty` 二维假设，Uz 分量爆炸 → 挤出时 `recombine=True` 生成棱柱。
3. 复用 case 目录时旧时间步（不同网格）残留，`foamToVTK -latestTime` 读取到旧场 → `write_case` 清理旧数值时间目录与 VTK 输出。
4. 出口压力按运动学压力写入（`p/ρ`）；湍流字典改用 `constant/turbulenceProperties`（`RASModel kOmegaSST`）。

## 已知限制

- 2D 中截面、模板几何、无实验验证；结论只用于趋势/初步判断。
- Kv 为 2D 等效，特征深度取阀座通径，不能直接对比厂商 3D Kv。
- 开度 < 100% 时跑用户工况 + 100% 参考 case；参考 case 失败不阻断用户结论，100% Kv 标 partial/unavailable。
- 空化指数只作诊断参考，不是判据。
- v1 图纸抽取为 mock/manual；v1.1 再接 VL。
- 自定义图、案例检索、知识库 RAG 不在 v1。
