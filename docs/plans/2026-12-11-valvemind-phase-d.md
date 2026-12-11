# ValveMind 阶段 D（P2）实施计划

> 本计划承接 `docs/plans/2026-12-11-valvemind-gap-remediation.md` 的阶段 D 条目。阶段 A–C 已完成；本阶段按子系统拆分为 D1–D6，每一项独立可交付、可测试，不阻塞已有功能。

**目标：** 提升知识库检索质量与可运维性，并补齐任务生命周期与持久化短板。

**约束：**
- 不引入新的外部服务依赖；embedding 未配置时自动回退 FTS/LIKE。
- 标准全文仍不入库、不展示；`internal` 内容继续隔离。
- 所有新增外部调用（embedding、OCR）失败时降级并保留明确提示。
- 新增管理能力沿用现有会话/令牌鉴权，不另建权限体系。

---

## D1 混合检索（向量 + FTS，RRF 融合）

**状态：已完成（2026-12-11）**

**Files:**
- Create: `app/knowledge/embed.py`
- Modify: `app/knowledge/store.py`、`app/knowledge/ingest.py`
- Test: `tests/test_knowledge_hybrid.py`

**Interfaces:**
- `class Embedder: def embed(self, texts: list[str]) -> list[list[float]]`
- `OpenAICompatibleEmbedder(base_url, api_key, model, http_client=None)`
- `build_embedder_from_env() -> Embedder | None`（读 `VALVEMIND_EMBED_BASE_URL/API_KEY/MODEL`）
- `KnowledgeStore.upsert_doc(..., vectors: list[list[float]] | None = None)`
- `KnowledgeStore.vector_search(vector, filters, k, public_only) -> list[dict]`
- `KnowledgeStore.rebuild_vectors(embedder) -> int`
- `KnowledgeService(store, files_dir, embedder=None)`；`ingest` 时写入向量；`search` 用 RRF 融合 FTS 与向量结果，向量不可用/为空时回退现有检索。

**测试要点：**
- FakeEmbedder 让一个 FTS 命不中的近义查询经向量命中，RRF 结果包含该条款。
- FTS 结果与向量结果重复时只保留一条，分数累加。
- `internal` 文档不出现在公开混合检索。
- 未配置 embedder 时行为与现有 `test_knowledge.py` 完全一致。

---

## D2 检索评估基线

**状态：已完成（2026-12-11）**

**Files:**
- Create: `tests/test_knowledge_retrieval_eval.py`

**内容：**
- 固定若干 golden query → 期望条款（现行演示库 + 测试入库文档）。
- 断言 top-3 命中包含期望条款；排序基线用于防切分/排序回归。
- 不引入在线评测服务。

---

## D3 入库增强

**状态：已完成（2026-12-11）**

**Files:**
- Modify: `app/knowledge/store.py`、`app/knowledge/ingest.py`、`app/server.py`
- Test: `tests/test_knowledge_ingest_enhanced.py`

**Interfaces:**
- 文档表增加 `content_hash`；`KnowledgeService.ingest(..., force=False)` 对同 hash 内容抛 `KnowledgeError`，`force=True` 覆盖。
- `KnowledgeStore.list_docs(include_internal=False, offset=0, limit=None, query=None)` 支持分页与服务端过滤。
- `POST /api/knowledge/rebuild`（admin）调用 `store._rebuild_fts()` 并返回条目数。
- `GET /api/knowledge/docs` 支持 `offset/limit/q` 参数（默认保持现状）。
- 补充：`extract_pages` 对无文本 PDF 尝试 OCR（可选依赖 pytesseract + Pillow）；未安装或识别失败时给出明确错误。

---

## D4 权限与审计（建议与登录/用户管理对齐后实施）

**状态：已完成（2026-12-11）**

**Files:** `app/server.py`、`app/auth.py`、`app/jobs/store.py`、`scripts/backup_db.py`

**内容：**
- Job API（创建/查询/事件/结果/启动 run）要求登录会话；管理员可跨用户查看。
- 审计表 `audit_log(actor, action, target, at, detail_json)`；记录登录、入库、删除、启动 run、用户变更。
- `GET /api/audit`（admin，分页）。
- 登录与写接口基础限流（进程内令牌桶）。
- `scripts/backup_db.py`：对 jobs/knowledge/cases/auth SQLite 执行 `VACUUM INTO` 备份。

---

## D5 对话持久化

**状态：已完成（2026-12-11）**

**Files:** `app/conversations/store.py`、`app/server.py`、`app/web/api.js`、`app/web/app.js`

**内容：**
- 服务端保存 conversation 与 messages，刷新后可恢复；会话列表来自服务端。
- 与现有本地 `state.jobs` 演示结构兼容；无接口时保持本地演示。

---

## D6 取消与 plots

**状态：已完成（2026-12-11）**

**Files:** `app/server.py`、`app/engine/cfd/solver.py`、`app/agent/service.py`

**内容：**
- `/api/jobs/{id}/plots` 在自定义绘图完成前返回 501，不再假 accepted。
- `RunService.cancel` 设置取消标记；求解器轮询 Popen 并在标记出现时终止子进程，run 标记 cancelled。
