#!/usr/bin/env python3
"""Build a small Chinese valve process-text corpus from public patent pages.

Source pages: https://patents.google.com/patent/<publication>/zh
The corpus keeps the full description and claims, plus a heuristic list of
process-step paragraphs (S1/S2/步骤一/第一步 markers).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PATENTS = [
    {"id": "CN111037236A", "valve_type": "球阀", "process_family": "机加工"},
    {"id": "CN111318858B", "valve_type": "球阀", "process_family": "机加工"},
    {"id": "CN112475815B", "valve_type": "球阀", "process_family": "机加工"},
    {"id": "CN101113791A", "valve_type": "球阀", "process_family": "机加工"},
    {"id": "CN1398333A", "valve_type": "球阀", "process_family": "塑性成形"},
    {"id": "CN1931511A", "valve_type": "球阀", "process_family": "焊接与机加工"},
    {"id": "CN112392975B", "valve_type": "刀闸阀", "process_family": "衬里与硫化"},
    {"id": "CN102151871A", "valve_type": "闸阀", "process_family": "机加工"},
    {"id": "CN111570692B", "valve_type": "闸阀", "process_family": "锻造"},
    {"id": "CN121339863A", "valve_type": "闸阀", "process_family": "机加工"},
    {"id": "CN121928314A", "valve_type": "闸阀", "process_family": "铸造与表面强化"},
    {"id": "CN110052793B", "valve_type": "蝶阀", "process_family": "机加工"},
    {"id": "CN119260324A", "valve_type": "蝶阀", "process_family": "机加工"},
    {"id": "CN113202933B", "valve_type": "蝶阀", "process_family": "堆焊与装配"},
    {"id": "CN118492298B", "valve_type": "蝶阀", "process_family": "离心铸造"},
    {"id": "CN120991093A", "valve_type": "截止阀", "process_family": "堆焊与装配"},
    {"id": "CN112921235B", "valve_type": "通用阀门", "process_family": "铸造与装配"},
    # v1.1: 扩到 50 篇，以下标注由脚本按标题/摘要关键词推断
    {"id": "CN102528538B"},
    {"id": "CN103612072B"},
    {"id": "CN118123418B"},
    {"id": "CN116140934A"},
    {"id": "CN118875733B"},
    {"id": "CN113084646A"},
    {"id": "CN111872329B"},
    {"id": "CN105563046B"},
    {"id": "CN103240567B"},
    {"id": "CN102441690B"},
    {"id": "CN106862535A"},
    {"id": "CN102357802B"},
    {"id": "CN101869993B"},
    {"id": "CN106112559B"},
    {"id": "CN113290395B"},
    {"id": "CN104226868B"},
    {"id": "CN103433434B"},
    {"id": "CN102873239B"},
    {"id": "CN102717031B"},
    {"id": "CN103506580B"},
    {"id": "CN105385802B"},
    {"id": "CN104907475B"},
    {"id": "CN106077389A"},
    {"id": "CN105397416A"},
    {"id": "CN111468678B"},
    {"id": "CN107243704B"},
    {"id": "CN118237702B"},
    {"id": "CN111455306A"},
    {"id": "CN103447938B"},
    {"id": "CN109944957B"},
    {"id": "CN104006198B"},
    {"id": "CN107760989B"},
    {"id": "CN108317262B"},
]

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

STEP_MARKER = re.compile(
    r"(?:步骤\s*[A-Za-z]?\d{1,3}|步骤\s*[一二三四五六七八九十]{1,3}"
    r"|S\d{1,2}(?![0-9A-Za-z])|第[一二三四五六七八九十]{1,3}(?:步|[、.．:：])"
    r"|(?<![^\n])\s*[A-H][、.．:：]"
    r"|(?<![^\n])\s*[一二三四五六七八九十]{1,3}[、.．:：]"
    r"|(?<![\d(（])\d{1,2}[)）]"
    r"|[⑴⑵⑶⑷⑸⑹⑺⑻⑼⑽]|[①②③④⑤⑥⑦⑧⑨⑩])"
)
PAREN_MARKER = re.compile(r"[（(]\s*(\d{1,2})\s*[)）]")
LINE_PAREN = re.compile(r"^\s*[（(]\s*(\d{1,2})\s*[)）]")
LINE_LETTER = re.compile(r"^\s*([A-H])[、.．:：]")
LINE_CN = re.compile(r"^\s*([一二三四五六七八九十]{1,3})[、.．:：]")
LINE_CIRCLED = re.compile(r"^\s*([⑴⑵⑶⑷⑸⑹⑺⑻⑼⑽])")
LINE_NUMBER = re.compile(r"^\s*(\d{1,2})[.．、)）]")
STEP_START = re.compile(r"^\s*" + STEP_MARKER.pattern)
NUMBERED_STEP = re.compile(r"(?<![\d.])(\d{1,2})[.．、]")
HIER_NUMBER = re.compile(r"^\s*\d{1,2}[.．]\d{1,2}")
PROCESS_VERB = re.compile(
    r"(切|车|铣|钻|磨|焊|热处理|装|压|堆焊|铸造|锻造|清洗|试验|加工|成形|"
    r"冲|拉深|去毛刺|抛光|研磨|夹|喷涂|淬火|回火|退火|渗氮|硫化|熔炼|浇注|"
    r"冷却|保温|烘干|干燥|预热|镀|浸|调质)"
)
SEQUENCE_WORD = re.compile(r"(首先|其次|然后|而后|接着|最后|先|再)")
UNIT_RE = re.compile(
    r"(?:Ra|HRC|HV|HB)\s*\d+(?:\.\d+)?"
    r"|\d+(?:\.\d+)?(?:\s*[~～\-]\s*\d+(?:\.\d+)?)?\s*"
    r"(?:℃|°C|MPa|mm|μm|%|r/min|rpm|min|h|HRC|HV|HB)"
)


def fetch_direct(url: str, retries: int = 2) -> str:
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8", "ignore")
        except (urllib.error.URLError, TimeoutError) as exc:
            last = exc
            time.sleep(2 + attempt * 3)
    raise RuntimeError(f"fetch failed: {url}: {last}")


def fetch_jina(url: str, retries: int = 3) -> str:
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(
            "https://r.jina.ai/" + url,
            headers={"User-Agent": UA, "X-Return-Format": "html"},
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                page = resp.read().decode("utf-8", "ignore")
            if 'itemprop="description"' not in page:
                raise RuntimeError("jina response has no patent description")
            return page
        except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            last = exc
            time.sleep(3 + attempt * 4)
    raise RuntimeError(f"jina fetch failed: {url}: {last}")


def fetch(url: str, via: str = "auto") -> tuple[str, str]:
    if via == "jina":
        return fetch_jina(url), "google_patents_via_jina"
    try:
        return fetch_direct(url), "google_patents"
    except RuntimeError:
        if via == "direct":
            raise
    return fetch_jina(url), "google_patents_via_jina"


def section(page: str, name: str) -> str:
    match = re.search(
        rf'<section itemprop="{name}".*?</section>', page, re.DOTALL
    )
    return match.group(0) if match else ""


def unescape_all(text: str) -> str:
    for _ in range(2):
        decoded = html.unescape(text)
        if decoded == text:
            break
        text = decoded
    return text


def clean(fragment: str) -> str:
    fragment = re.sub(r"<(script|style).*?</\1>", " ", fragment, flags=re.S)
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"</(?:div|p|li|tr)>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    fragment = unescape_all(fragment)
    fragment = fragment.replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in fragment.splitlines()]
    return "\n".join(line for line in lines if line)


def paragraphs(block: str, marker: str) -> list[str]:
    chunks = re.split(rf"(?=<{marker})", block)
    out = []
    for chunk in chunks[1:]:
        text = clean(chunk)
        if text:
            out.append(text)
    return out


def meta(page: str, name: str) -> list[str]:
    return [
        html.unescape(value).strip()
        for value in re.findall(rf'<meta name="{name}" content="([^"]*)"', page)
    ]


def itemprop(page: str, name: str) -> list[str]:
    values = []
    for match in re.finditer(
        rf'<dd itemprop="{name}"[^>]*>(.*?)</dd>', page, re.DOTALL
    ):
        text = clean(match.group(1))
        if text:
            values.append(text)
    return values


def split_paren_list(line: str) -> list[str]:
    matches = list(PAREN_MARKER.finditer(line))
    if len(matches) < 2:
        return []
    numbers = [int(m.group(1)) for m in matches]
    if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
        return []
    prefix = line[: matches[0].start()]
    if matches[0].start() > 12 and not re.search(
        r"(如下|以下|工艺|工序|方法)[^。；]{0,15}[：:]", prefix
    ):
        return []
    steps = []
    for start, end in zip(matches, matches[1:] + [None]):
        segment = line[start.start() : end.start() if end else len(line)]
        segment = segment.strip(" ；;")
        if len(segment) > 12:
            steps.append(segment)
    return steps


def line_marker(line: str):
    match = LINE_PAREN.match(line) or re.match(r"^\s*(\d{1,2})[)）]", line)
    if match:
        return int(match.group(1)), True
    match = LINE_LETTER.match(line)
    if match:
        return ord(match.group(1)) - ord("A") + 1, True
    match = LINE_CN.match(line)
    if match:
        return cn_number(match.group(1)), True
    match = LINE_CIRCLED.match(line)
    if match:
        return "⑴⑵⑶⑷⑸⑹⑺⑻⑼⑽".index(match.group(1)) + 1, True
    match = LINE_NUMBER.match(line)
    if match:
        return int(match.group(1)), False
    return None, False


def valid_step(text: str) -> bool:
    text = text.strip()
    if len(text) < 5:
        return False
    if text.endswith(("：", ":")) and len(text) < 60:
        return False
    if re.match(
        r"(?:第[一二三四五六七八九十]{1,3}步|步骤\s*(?:\d+|[一二三四五六七八九十]{1,3}))"
        r"[)）]?(?:中|的)",
        text,
    ):
        return False
    if re.search(
        r"(有益效果|通过设置|技术效果|成本|技术问题|本发明的目的|缺点|很难|无法|只能|难以)",
        text,
    ):
        return False
    if re.match(r"S\d", text) and ("信号" in text or not PROCESS_VERB.search(text)):
        return False
    return True


def split_steps(text: str, is_claim: bool = False) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    steps: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        number, paren = line_marker(line)
        expect_next = number is not None and number in (0, 1)
        if expect_next and not (is_claim and not paren):
            run = [line]
            cursor = index + 1
            number += 1
            while cursor < len(lines):
                next_number, next_paren = line_marker(lines[cursor])
                if next_number != number or (is_claim and not next_paren):
                    break
                run.append(lines[cursor])
                number += 1
                cursor += 1
            if len(run) >= 2:
                steps.extend(step for step in run if valid_step(step))
                index = cursor
                continue

        positions = [m.start() for m in STEP_MARKER.finditer(line)]
        if len(positions) >= 2:
            for start, end in zip(positions, positions[1:] + [len(line)]):
                segment = line[start:end].strip(" ；;")
                if len(segment) > 12 and valid_step(segment):
                    steps.append(segment)
        elif positions and positions[0] <= 8 and len(line) > 4:
            if valid_step(line):
                steps.append(line)
        elif HIER_NUMBER.match(line) and PROCESS_VERB.search(line):
            if valid_step(line):
                steps.append(line)
        else:
            paren_steps = split_paren_list(line)
            if paren_steps:
                steps.extend(step for step in paren_steps if valid_step(step))
            else:
                numbers = list(NUMBERED_STEP.finditer(line))
                prefix = line[: numbers[0].start()] if numbers else ""
                if len(numbers) >= 2 and re.search(
                    r"(如下|以下|工艺|工序|方法)[^。；]{0,15}[：:]", prefix
                ):
                    for start, end in zip(numbers, numbers[1:] + [None]):
                        segment = line[start.start() : end.start() if end else len(line)]
                        segment = segment.strip(" ；;")
                        if len(segment) > 12 and valid_step(segment):
                            steps.append(segment)
        index += 1
    return steps


def prose_steps(desc_paras: list[str]) -> list[str]:
    steps: list[str] = []
    for paragraph in desc_paras:
        if not re.search(r"(制造方法|加工方法|工艺|方法为|工序)", paragraph):
            continue
        for sentence in re.split(r"[。；]", paragraph):
            sentence = sentence.strip()
            if (
                15 < len(sentence) < 320
                and SEQUENCE_WORD.search(sentence)
                and PROCESS_VERB.search(sentence)
            ):
                steps.append(sentence)
    return steps[:20]


CN_DIGITS = {c: i for i, c in enumerate("零一二三四五六七八九", 0)}
CN_DIGITS.update({"十": 10})


def cn_number(text: str) -> int | None:
    if text.isdigit():
        return int(text)
    if text in CN_DIGITS:
        return CN_DIGITS[text]
    if text.startswith("十"):
        return 10 + CN_DIGITS.get(text[1:], 0)
    if text.endswith("十"):
        return CN_DIGITS.get(text[0], 0) * 10
    if "十" in text:
        head, _, tail = text.partition("十")
        return CN_DIGITS.get(head, 0) * 10 + CN_DIGITS.get(tail, 0)
    return None


def step_key(step: str) -> int | None:
    head = step[:18]
    match = re.match(r"^([A-H])[、.．:：]", head)
    if match:
        return ord(match.group(1)) - ord("A") + 1
    match = re.match(r"^([⑴⑵⑶⑷⑸⑹⑺⑻⑼⑽])", head)
    if match:
        return "⑴⑵⑶⑷⑸⑹⑺⑻⑼⑽".index(match.group(1)) + 1
    for pattern in (
        r"^[（(]\s*(\d{1,2})",
        r"^(\d{1,2})[.．、)）]",
        r"S\s*(\d{1,2})",
        r"步骤\s*[A-Za-z]?(\d{1,2})",
        r"步骤([一二三四五六七八九十]{1,3})",
        r"第([一二三四五六七八九十]{1,3})步",
        r"^([一二三四五六七八九十]{1,3})[、.．:：]",
    ):
        match = re.match(pattern, head)
        if match:
            return cn_number(match.group(1))
    return None


ACTION_VERB = re.compile(
    PROCESS_VERB.pattern[:-1]
    + r"|确定|设置|布置|创建|利用|采用|安装|制作|清理|合箱|下芯)"
)


def claim_list_steps(claim_text: str) -> list[str]:
    segments = [segment.strip() for segment in re.split(r"[；;]", claim_text)]
    steps = [
        segment
        for segment in segments
        if len(segment) > 15
        and ACTION_VERB.search(segment)
        and not segment.endswith(("：", ":"))
    ]
    return steps if len(steps) >= 4 else []


def extract_steps(
    claim_text: str, desc_paras: list[str], title: str = ""
) -> list[str]:
    claim_steps = split_steps(claim_text, is_claim=True)
    desc_steps = split_steps("\n".join(desc_paras))
    if len(claim_steps) >= 3:
        steps = claim_steps
    elif len(desc_steps) >= 2:
        steps = desc_steps
    else:
        steps = prose_steps(desc_paras)
    if not steps and re.search(r"方法|工艺|生产", title):
        steps = claim_list_steps(claim_text)
    steps = [
        re.sub(r"^(?:优选的?|进一步的|优选地?|其中)[，,]\s*", "", s) for s in steps
    ]
    steps = [re.sub(r"^所述(?=步骤)", "", s) for s in steps]
    if any(re.match(r"步骤[一二三四五六七八九十]", step) for step in steps):
        steps = [step for step in steps if not re.match(r"步骤S\d", step)]
    keys = [step_key(step) for step in steps]
    numbered = [key for key in keys if key is not None]
    if len(numbered) >= 2 and len(set(numbered)) == len(numbered):
        order = sorted(
            range(len(steps)),
            key=lambda i: (keys[i] if keys[i] is not None else 999, i),
        )
        steps = [steps[i] for i in order]
    seen = set()
    unique = []
    for step in steps:
        key = re.sub(r"[\d\s，。；、：:,.]+", "", step)[:50]
        if key not in seen:
            seen.add(key)
            unique.append(step)
    return unique


def extract_parameters(text: str) -> list[str]:
    seen = set()
    out = []
    for match in UNIT_RE.finditer(text):
        value = re.sub(r"\s+", "", match.group(0))
        if value not in seen:
            seen.add(value)
            out.append(value)
    return out


VALVE_TYPES = [
    "刀闸阀", "球阀", "闸阀", "蝶阀", "截止阀", "止回阀", "安全阀", "调节阀",
    "旋塞阀", "隔膜阀", "柱塞阀", "减压阀", "电磁阀", "真空阀", "气阀", "水阀",
    "排气阀", "呼吸阀",
]

PROCESS_PATTERNS = [
    ("增材制造", r"3D打印|增材制造|激光选区熔化|粉末床"),
    ("离心铸造", r"离心铸造|离心浇注"),
    ("消失模铸造", r"消失模|实型铸造"),
    ("铸造", r"铸造|浇注|铸钢|铸铁|砂型"),
    ("锻造", r"锻造|模锻|锻压|轧环|自由锻|镦粗"),
    ("表面强化", r"堆焊|喷焊|喷涂|熔覆|涂层|镀膜|合金粉末"),
    ("热处理", r"热处理|淬火|回火|退火|调质|固溶|渗氮"),
    ("焊接", r"焊接|组焊|焊缝|焊工"),
    ("装配", r"装配|组装"),
    ("机加工", r"加工方法|加工工艺|机加工|车削|铣削|磨削|钻孔|镗|研磨|抛光|"
                r"加工中心|数控|夹具|机床|精加工|加工设备|加工生产线"),
    ("塑性成形", r"成形|成型|挤压|冲压|旋压|拉深|轧制"),
    ("衬里与硫化", r"衬里|硫化|注塑"),
]


def infer_valve_type(title: str, text: str) -> str:
    for name in VALVE_TYPES:
        if name in title:
            return name
    for name in VALVE_TYPES:
        if name in text[:3000]:
            return name
    return "通用阀门"


def infer_process_family(title: str, text: str) -> str:
    for source in (title, text[:1000]):
        families = []
        for name, pattern in PROCESS_PATTERNS:
            if re.search(pattern, source) and name not in families:
                families.append(name)
        if families:
            return "+".join(families[:2])
    return "通用制造"


def parse(
    patent: dict, page: str, fetched_at: str, fetched_via: str = "google_patents"
) -> dict:
    desc_block = section(page, "description")
    claim_block = section(page, "claims")
    abstract = re.sub(r"^(?:Abstract|摘要)\s*", "", clean(section(page, "abstract")))
    desc_paras = paragraphs(desc_block, 'div class="description-paragraph"')
    claims = paragraphs(claim_block, 'div class="claim" id="')
    classify_block = re.search(
        r"<h2>Classifications</h2>.*?</section>", page, re.DOTALL
    )
    codes = []
    if classify_block:
        codes = re.findall(
            r'<span itemprop="Code">([^<]+)</span>', classify_block.group(0)
        )
    dates = meta(page, "DC.date")
    title = (meta(page, "DC.title") or [""])[0]
    contributors = meta(page, "DC.contributor")
    assignees = itemprop(page, "assigneeCurrent") or itemprop(page, "assigneeOriginal")
    description = "\n".join(desc_paras)
    valve_type = patent.get("valve_type") or infer_valve_type(
        title, abstract + "\n" + description
    )
    process_family = patent.get("process_family") or infer_process_family(
        title, abstract + "\n" + description
    )
    record = {
        "id": patent["id"],
        "source": "google_patents",
        "fetched_via": fetched_via,
        "source_url": f"https://patents.google.com/patent/{patent['id']}/zh",
        "title": title,
        "valve_type": valve_type,
        "process_family": process_family,
        "assignee": assignees[0] if assignees else "",
        "inventors": itemprop(page, "inventor"),
        "contributors": contributors,
        "application_number": (itemprop(page, "applicationNumber") or [""])[0],
        "application_date": dates[0] if dates else "",
        "publication_date": dates[1] if len(dates) > 1 else "",
        "legal_status": (itemprop(page, "legalStatusIfi") or [""])[0],
        "classifications": codes,
        "abstract": abstract,
        "claims": claims,
        "description": description,
        "process_steps": extract_steps(
            claims[0] if claims else "", desc_paras, title
        ),
        "parameter_mentions": extract_parameters(
            "\n".join([abstract] + claims + desc_paras)
        ),
        "fetched_at": fetched_at,
    }
    return record


def render_summary(records: list[dict], built_at: str) -> str:
    total = sum(len(record["process_steps"]) for record in records)
    lines = [
        "# 阀门工艺文本语料 v1 — 工序步骤",
        "",
        f"- 生成时间：{built_at}",
        f"- 专利数：{len(records)}；工序步骤：{total}",
        "- 来源：Google Patents 公开的中文专利全文，正式引用请以 CNIPA 公告为准。",
        "",
    ]
    for record in records:
        lines.extend(
            [
                f"## {record['id']} {record['title']}",
                "",
                f"- 阀类：{record['valve_type']}；工艺路线：{record['process_family']}",
                f"- 申请人：{record['assignee'] or '—'}",
                f"- 公开日：{record['publication_date'] or '—'}",
                f"- 链接：{record['source_url']}",
                "",
            ]
        )
        if record["process_steps"]:
            lines.extend(
                f"{index}. {step}"
                for index, step in enumerate(record["process_steps"], 1)
            )
        else:
            lines.append("（未抽取到工序步骤，见全文。）")
        lines.append("")
    return "\n".join(lines)


def reparse_record(record: dict) -> dict:
    for field in ("title", "assignee", "abstract"):
        if record.get(field):
            record[field] = unescape_all(record[field])
    record["claims"] = [unescape_all(claim) for claim in record.get("claims", [])]
    record["description"] = unescape_all(record.get("description", ""))
    claim_text = record["claims"][0] if record.get("claims") else ""
    desc_paras = [line for line in record.get("description", "").splitlines() if line]
    record["process_steps"] = extract_steps(
        claim_text, desc_paras, record.get("title", "")
    )
    record["parameter_mentions"] = extract_parameters(
        "\n".join([record.get("abstract", "")] + record.get("claims", []) + desc_paras)
    )
    record.setdefault("fetched_via", "google_patents")
    return record


def write_corpus(path: Path, records: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/process-text/v1")
    parser.add_argument("--sleep", type=float, default=1.5)
    parser.add_argument("--ids", nargs="*", help="optional subset of publication ids")
    parser.add_argument(
        "--via",
        choices=["auto", "direct", "jina"],
        default="auto",
        help="fetch route; auto falls back to Jina Reader on 503",
    )
    parser.add_argument(
        "--resume", action="store_true", help="keep records already in patents.jsonl"
    )
    parser.add_argument(
        "--reparse",
        action="store_true",
        help="recompute process_steps/parameters from stored text, no network",
    )
    args = parser.parse_args()

    wanted = set(args.ids or [p["id"] for p in PATENTS])
    patents = [p for p in PATENTS if p["id"] in wanted]
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    corpus_path = out_dir / "patents.jsonl"

    records_by_id: dict[str, dict] = {}
    if (args.resume or args.reparse) and corpus_path.exists():
        for line in corpus_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                records_by_id[record["id"]] = record
        print(f"resume: {len(records_by_id)} existing record(s)")

    if args.reparse:
        for record in records_by_id.values():
            reparse_record(record)
        print(f"reparsed: {len(records_by_id)} record(s)")

    pending = [] if args.reparse else [
        patent for patent in patents if patent["id"] not in records_by_id
    ]
    failures = []

    for patent in pending:
        url = f"https://patents.google.com/patent/{patent['id']}/zh"
        try:
            page, via = fetch(url, args.via)
            record = parse(patent, page, fetched_at, via)
            if len(record["description"]) < 200:
                raise RuntimeError("description too short (page blocked or missing)")
            records_by_id[patent["id"]] = record
            ordered = [
                records_by_id[p["id"]] for p in PATENTS if p["id"] in records_by_id
            ]
            write_corpus(corpus_path, ordered)
            print(
                f"ok   {patent['id']}  {record['title']}  "
                f"steps={len(record['process_steps'])} via={via}"
            )
        except Exception as exc:  # noqa: BLE001 - keep going, report at end
            failures.append({"id": patent["id"], "error": str(exc)})
            print(f"FAIL {patent['id']}  {exc}")
        time.sleep(args.sleep)

    records = [records_by_id[p["id"]] for p in PATENTS if p["id"] in records_by_id]
    if not records:
        print("no records fetched")
        return 1

    write_corpus(corpus_path, records)

    summary_path = out_dir / "process-steps.md"
    summary_path.write_text(render_summary(records, fetched_at), encoding="utf-8")

    digest = hashlib.sha256(corpus_path.read_bytes()).hexdigest()
    summary_digest = hashlib.sha256(summary_path.read_bytes()).hexdigest()
    manifest = {
        "name": "valve-process-text",
        "version": "v1.1",
        "built_at": fetched_at,
        "source": (
            "Google Patents public pages (Chinese full text); "
            "direct fetch or Jina Reader fallback on 503"
        ),
        "license_note": (
            "Patent documents are public publications; this compilation is for "
            "internal research/evaluation. Cite the official CNIPA publication."
        ),
        "records": len(records),
        "failures": failures,
        "files": {
            "patents.jsonl": {
                "sha256": digest,
                "bytes": corpus_path.stat().st_size,
            },
            "process-steps.md": {
                "sha256": summary_digest,
                "bytes": summary_path.stat().st_size,
            },
        },
        "valve_types": sorted({r["valve_type"] for r in records}),
        "process_families": sorted({r["process_family"] for r in records}),
        "fetched_via": {
            via: sum(
                1 for r in records if r.get("fetched_via", "google_patents") == via
            )
            for via in sorted(
                {r.get("fetched_via", "google_patents") for r in records}
            )
        },
        "ids": [r["id"] for r in records],
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(records)} records -> {corpus_path}")
    if failures:
        print(f"{len(failures)} failure(s): {[f['id'] for f in failures]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
