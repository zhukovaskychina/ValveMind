# ValveMind 真实图纸评测集 v1

- 规模：78 份 PDF / 78 页，约 47.7 MiB。
  - YINKE / Flowvalve：10 份 A3 GA 图，`https://flowvalvetech.com/resources/`
  - Valvulas Fevisa：68 份图纸，`https://valvulasfevisa.com/resources.html`
- 许可：两家页面都只标版权，没有复用/再分发/训练许可。
  - YINKE：`Website sample · Not for fabrication`，© 2026 YINKE VALVE。
  - Fevisa：© 2026 Valvulas Fevisa S.A.U.，页面未列许可条款。
- 用途：只做内部真实图纸评测/domain gap 对照；**不进入训练、不上传 HuggingFace、不再分发**。
- 目录：
  - `raw/yinke/`、`raw/fevisa/`：原始 PDF（gitignored）
  - `pages/yinke/`、`pages/fevisa/`：150 DPI PNG（gitignored）
  - `manifest.csv`：来源 URL、SHA256、大小、页数、页面声明、实际打开确认、许可备注
  - `labels.jsonl`：78 份人工标注（10 YINKE + 68 Fevisa），每份含字段、BOM 前 3 行和完整 BOM 行数（7–42 行）
    - Fevisa 68 份：闸阀 14、截止阀 12、止回阀 11、球阀 31；覆盖 Class 150/300/600/800/900/1500/2500，记录 `dn_range`（如 `2-24 in`、`1/2-2 in (DN15-DN50)`）
    - Fevisa 图纸无图号，`drawing_no` 留空并标 `drawing_no_visible=false`；78 页已全部标注，无待标页面
  - `fevisa_annotations.jsonl`：后 48 份 Fevisa 的标注记录，由 `scripts/make_real_eval_labels.py` 读取并合并进 `labels.jsonl`
  - `eval.jsonl`：78 行评测输入（`id`/`image`/`gt`/`bom_scope`），由 `scripts/build_real_eval_dataset.py` 从 `labels.jsonl` 生成，供 `scripts/eval.py` 直接读取

重新生成清单：

```powershell
python scripts/build_real_eval_manifest.py
```

