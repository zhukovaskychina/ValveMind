from __future__ import annotations

from app.knowledge.store import KnowledgeStore

DEMO_DOCS = [
    {
        "doc_id": "kb-12234-5-3",
        "title": "石油、石化及相关工业用钢制闸阀",
        "standard": "GB/T 12234-2019",
        "version": "2019",
        "effective_date": "2020-07-01",
        "source": "demo",
        "sensitivity": "public",
        "language": "zh",
        "kind": "standard",
        "tags": ["结构长度", "DN150", "闸阀"],
        "context": "本次图纸标注 L280，规则 D-02 按短系列校核通过。",
        "chunks": [
            {
                "clause": "5.3",
                "section": "结构长度",
                "page": 7,
                "text": "DN150 闸阀的结构长度按短系列选用；结构长度应在图纸中标明，并与法兰型式、压力等级匹配。",
            }
        ],
    },
    {
        "doc_id": "kb-12234-4-2",
        "title": "石油、石化及相关工业用钢制闸阀",
        "standard": "GB/T 12234-2019",
        "version": "2019",
        "effective_date": "2020-07-01",
        "source": "demo",
        "sensitivity": "public",
        "language": "zh",
        "kind": "standard",
        "tags": ["材料", "WCB", "13Cr"],
        "context": "图纸阀体为 WCB，密封面为 13Cr，规则 M-01 判定材料与压力等级匹配。",
        "chunks": [
            {
                "clause": "4.2",
                "section": "材料",
                "page": 5,
                "text": "阀体材料应与介质、温度和压力等级相适应；碳钢阀体常用 WCB，密封面可采用 13Cr 堆焊。",
            }
        ],
    },
    {
        "doc_id": "kb-13927-6-1",
        "title": "工业阀门 压力试验",
        "standard": "GB/T 13927-2022",
        "version": "2022",
        "effective_date": "2023-07-01",
        "source": "demo",
        "sensitivity": "public",
        "language": "zh",
        "kind": "standard",
        "tags": ["压力试验", "壳体", "密封"],
        "context": "工艺路线第 80 步压力试验按此执行；数值为演示用条款摘要。",
        "chunks": [
            {
                "clause": "6.1",
                "section": "压力试验",
                "page": 9,
                "text": "壳体强度试验压力为 1.5 倍公称压力；密封试验压力为 1.1 倍公称压力，保压时间不少于 5 min。",
            }
        ],
    },
    {
        "doc_id": "kb-12220-7-1",
        "title": "工业阀门 标志",
        "standard": "GB/T 12220-2015",
        "version": "2015",
        "effective_date": "2016-07-01",
        "source": "demo",
        "sensitivity": "public",
        "language": "zh",
        "kind": "standard",
        "tags": ["铭牌", "标识"],
        "context": "工艺路线第 100 步铭牌与标识按此执行。",
        "chunks": [
            {
                "clause": "7.1",
                "section": "标志",
                "page": 4,
                "text": "阀门铭牌应标注公称尺寸、公称压力、材料、流向和制造厂信息。",
            }
        ],
    },
    {
        "doc_id": "rule-r07",
        "title": "碳钢阀体热处理规则",
        "standard": "演示工艺规则 R-07",
        "version": "v1",
        "effective_date": "2026-01-01",
        "source": "demo",
        "sensitivity": "public",
        "language": "zh",
        "kind": "rule",
        "tags": ["热处理", "WCB"],
        "context": "工艺路线第 30 步当前标记为缺失项，需要工艺工程师确认。",
        "chunks": [
            {
                "clause": "R-07",
                "section": "热处理",
                "page": None,
                "text": "WCB 阀体在粗加工后安排正火 + 回火；硬度不大于 197 HB，具体制度按材料与壁厚复核。",
            }
        ],
    },
    {
        "doc_id": "rule-r09",
        "title": "焊缝与铸件无损检测规则",
        "standard": "演示工艺规则 R-09",
        "version": "v1",
        "effective_date": "2026-01-01",
        "source": "demo",
        "sensitivity": "public",
        "language": "zh",
        "kind": "rule",
        "tags": ["NDT", "RT"],
        "context": "工艺路线第 60 步当前标记为缺失项，需要人工确认抽检比例。",
        "chunks": [
            {
                "clause": "R-09",
                "section": "无损检测",
                "page": None,
                "text": "对接焊缝按合同比例做 RT；无合同要求时，演示默认 20% 抽检，发现超标缺陷时加倍复检。",
            }
        ],
    },
    {
        "doc_id": "rule-r11",
        "title": "密封面精加工与研磨规则",
        "standard": "演示工艺规则 R-11",
        "version": "v1",
        "effective_date": "2026-01-01",
        "source": "demo",
        "sensitivity": "public",
        "language": "zh",
        "kind": "rule",
        "tags": ["粗糙度", "研磨"],
        "context": "工艺路线第 50 / 55 步引用此规则。",
        "chunks": [
            {
                "clause": "R-11",
                "section": "密封面",
                "page": None,
                "text": "阀座与阀杆配合面精车后保留研磨余量；密封面最终 Ra 0.4–0.8 μm，着色检查覆盖不少于 80%。",
            }
        ],
    },
    {
        "doc_id": "kb-12234-6-2",
        "title": "石油、石化及相关工业用钢制闸阀",
        "standard": "GB/T 12234-2019",
        "version": "2019",
        "effective_date": "2020-07-01",
        "source": "demo",
        "sensitivity": "public",
        "language": "zh",
        "kind": "standard",
        "tags": ["密封面", "堆焊"],
        "context": "图纸技术要求 #2 要求 13Cr 堆焊，厚度 ≥ 3 mm。",
        "chunks": [
            {
                "clause": "6.2",
                "section": "密封面",
                "page": 10,
                "text": "密封面应平整、无裂纹和气孔；密封副材料应与介质相容，必要时进行堆焊或表面硬化处理。",
            }
        ],
    },
]


def seed_demo(store: KnowledgeStore) -> bool:
    if store.count_docs():
        return False
    for item in DEMO_DOCS:
        meta = {key: value for key, value in item.items() if key != "chunks"}
        store.upsert_doc(meta, item["chunks"])
    return True
