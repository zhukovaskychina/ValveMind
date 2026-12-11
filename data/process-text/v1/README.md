# 阀门工艺文本语料 v1.1

- 生成脚本：`scripts/fetch_patent_corpus.py`
- 生成时间：2026-12-11
- 规模：50 篇中文专利，416 条工序步骤，369 项权利要求，约 31.5 万字说明书
- 来源：Google Patents 公开的中文专利全文（正式引用以 CNIPA 公告为准）
- 抓取方式：直连 Google Patents；本机被 503 限流时经 Jina Reader 回退取原始 HTML

## 覆盖范围

| 阀类 | 篇数 |
|---|---|
| 球阀 | 17 |
| 蝶阀 | 9 |
| 通用阀门 | 9 |
| 闸阀 | 7 |
| 截止阀 | 3 |
| 刀闸阀 | 1 |
| 电磁阀 | 1 |
| 气阀 | 1 |
| 调节阀 | 1 |
| 真空阀 | 1 |

工艺路线覆盖：机加工（车、铣、钻、镗、磨、研磨、抛光、夹具、生产线）、
砂型/消失模/离心/3D 打印砂型铸造、整体锻造/多向模锻/轧环、焊接与全焊接结构、
密封面堆焊与喷涂涂层、热处理、装配、衬里与硫化、塑性成形。

语料检索时带有具体参数（温度、时间、粗糙度、硬度、余量、压力等），
`parameter_mentions` 共 581 条片段。

## 文件

- `patents.jsonl`：一行一篇专利，含全文、权利要求、摘要和抽取的工序步骤。
- `process-steps.md`：人工可读的工序步骤汇总。
- `standards.md`：阀门制造/检验相关标准索引（仅索引，不含标准正文）。
- `manifest.json`：记录数、失败列表、文件 SHA256、阀类与工艺路线统计、抓取方式统计。

## 字段

| 字段 | 说明 |
|---|---|
| `id` | 公开号，如 `CN111037236A` |
| `title` / `assignee` / `inventors` | 标题、申请人、发明人 |
| `application_number` / `application_date` / `publication_date` | 申请号、申请日、公开日 |
| `legal_status` | 法律状态（抓取时页面值） |
| `classifications` | CPC/IPC 分类号 |
| `abstract` | 摘要 |
| `claims` | 权利要求书，按权项拆分 |
| `description` | 说明书全文，保留段落 |
| `process_steps` | 启发式抽取的工序步骤；以 `description` / `claims` 为准 |
| `parameter_mentions` | 正文中的数值+单位片段，便于检索工艺参数 |
| `valve_type` / `process_family` | 阀类和工艺路线，手工标注或按标题/摘要关键词推断 |
| `fetched_via` | `google_patents` 或 `google_patents_via_jina` |

## 重新生成

完整抓取或续抓：

```powershell
python scripts/fetch_patent_corpus.py --out data/process-text/v1 --via auto --resume --sleep 1.0
```

只重抓指定专利：

```powershell
python scripts/fetch_patent_corpus.py --out data/process-text/v1 --ids CN111037236A CN110052793B --via jina --resume
```

只按新规则重解析已有全文（不联网）：

```powershell
python scripts/fetch_patent_corpus.py --out data/process-text/v1 --reparse
```

脚本无第三方依赖，使用标准库解析页面。直连返回 503 时自动走 `https://r.jina.ai/`
取原始 HTML；页面结构变化或网络受限时会记录到 `manifest.json` 的 `failures`。

## 质量与使用边界

- `process_steps` 是规则抽取结果，适合检索和概览，不应替代全文；引用工艺参数时
  回到 `claims` / `description` 核对。
- 50 篇中 2 篇未抽到显式步骤（1 篇机床结构、1 篇铸造方法以整段文字描述），
  全文仍完整保留。
- 专利文献为公开出版物，但 Google Patents 页面抓取受其服务条款约束；本语料仅用于
  内部研究、评测和检索，不对外转售或再分发。
- 标准正文有版权，`standards.md` 只列编号、名称和官方阅读入口。
- 与 `data/v1` 的合成图纸数据相互独立：本语料是文本，不参与 LoRA 图纸 SFT；
  可作为工艺知识库、RAG 或后续文本指令数据的原料。
