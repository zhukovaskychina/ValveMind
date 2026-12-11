from __future__ import annotations

import random
from pathlib import Path

from PIL import Image

from valvemind.render import render_drawing
from valvemind.schema import BomLine, Dimension, DrawingGT, ValveSpec

IMAGE_SIZE = (2400, 1600)

VALVE_DNS = [50, 65, 80, 100, 150, 200, 250, 300, 350, 400, 500, 600]
VALVE_PNS = [10, 16, 25, 40, 63, 100]
BODY_MATERIALS = ["WCB", "WC6", "CF8", "CF8M", "A105N", "LCB"]
TRIM_MATERIALS = ["13Cr", "STL", "316SS", "Monel", "A276 410"]
SEAT_MATERIALS = ["STELLITE 6", "PTFE", "13Cr", "RTFE", "METAL"]
GASKETS = ["GRAPHITE", "SS304+GRAPHITE", "PTFE", "SPIRAL WOUND"]
END_CONNECTIONS = ["RF", "RTJ", "BW", "SW"]
OPERATORS = ["handwheel", "gear", "electric"]

TYPE_CN = {
    "gate": "闸阀",
    "ball": "球阀",
    "globe": "截止阀",
    "check": "止回阀",
    "butterfly": "蝶阀",
}
TYPE_CODE = {
    "gate": "GV",
    "ball": "BV",
    "globe": "GL",
    "check": "CV",
    "butterfly": "BF",
}
DESIGN_STANDARD = {
    "gate": "API 600 / GB/T 12234",
    "ball": "API 6D",
    "globe": "BS 1873",
    "check": "API 594 / BS 1868",
    "butterfly": "API 609",
}

PART_POOL = {
    "gate": [
        ("阀体", "body"),
        ("阀盖", "body"),
        ("闸板", "trim"),
        ("阀杆", "A182 F6a"),
        ("阀座", "seat"),
        ("垫片", "gasket"),
        ("填料", "柔性石墨"),
        ("压盖", "body"),
        ("阀盖螺栓", "A193 B7"),
        ("阀盖螺母", "A194 2H"),
        ("手轮", "球墨铸铁"),
        ("阀杆螺母", "铜合金"),
        ("支架", "body"),
        ("导向套", "铜合金"),
    ],
    "ball": [
        ("阀体", "body"),
        ("阀盖", "body"),
        ("球体", "trim"),
        ("阀座", "seat"),
        ("阀杆", "A182 F6a"),
        ("垫片", "gasket"),
        ("填料", "柔性石墨"),
        ("压盖", "body"),
        ("连接螺栓", "A193 B7"),
        ("连接螺母", "A194 2H"),
        ("手柄", "球墨铸铁"),
        ("止推垫", "PTFE"),
        ("支架", "body"),
        ("轴承", "铜合金"),
    ],
    "globe": [
        ("阀体", "body"),
        ("阀盖", "body"),
        ("阀瓣", "trim"),
        ("阀杆", "A182 F6a"),
        ("阀座", "seat"),
        ("垫片", "gasket"),
        ("填料", "柔性石墨"),
        ("压盖", "body"),
        ("阀盖螺栓", "A193 B7"),
        ("阀盖螺母", "A194 2H"),
        ("手轮", "球墨铸铁"),
        ("阀杆螺母", "铜合金"),
        ("支架", "body"),
        ("导向套", "铜合金"),
    ],
    "check": [
        ("阀体", "body"),
        ("阀盖", "body"),
        ("阀瓣", "trim"),
        ("摇杆", "body"),
        ("销轴", "A276 410"),
        ("阀座", "seat"),
        ("垫片", "gasket"),
        ("阀盖螺栓", "A193 B7"),
        ("阀盖螺母", "A194 2H"),
        ("吊环", "A105"),
        ("铭牌", "SS304"),
        ("支架", "body"),
        ("导向套", "铜合金"),
        ("轴承", "铜合金"),
    ],
    "butterfly": [
        ("阀体", "body"),
        ("蝶板", "trim"),
        ("阀杆", "A182 F6a"),
        ("阀座", "seat"),
        ("填料", "柔性石墨"),
        ("压盖", "body"),
        ("端盖", "body"),
        ("螺栓", "A193 B7"),
        ("螺母", "A194 2H"),
        ("手柄", "球墨铸铁"),
        ("轴承", "铜合金"),
        ("铭牌", "SS304"),
        ("支架", "body"),
        ("导向套", "铜合金"),
    ],
}


def _qty_for(description: str) -> int:
    if "螺栓" in description or "螺母" in description or "销轴" in description:
        return 4
    if "阀座" in description or "垫片" in description or "轴承" in description:
        return 2
    return 1


def _valve_type(rng: random.Random) -> str:
    return rng.choices(
        ["gate", "globe", "check", "ball", "butterfly"],
        weights=[70, 8, 8, 9, 5],
        k=1,
    )[0]


def _operator(kind: str, rng: random.Random) -> str:
    if kind == "check":
        return "automatic"
    if kind == "ball" or kind == "butterfly":
        return rng.choice(["lever", "lever / gear", "gear"])
    return rng.choice(OPERATORS)


def _end_connection(kind: str, rng: random.Random) -> str:
    if kind == "check" and rng.random() < 0.1:
        return "WAFER"
    if kind == "gate":
        return rng.choice(["RF", "RTJ", "BW"])
    return rng.choice(END_CONNECTIONS)


def build_gt(rng: random.Random, template: int) -> DrawingGT:
    kind = _valve_type(rng)
    dn = rng.choice(VALVE_DNS)
    pn = rng.choice(VALVE_PNS)
    body = rng.choice(BODY_MATERIALS)
    trim = rng.choice(TRIM_MATERIALS)
    seat = rng.choice(SEAT_MATERIALS)
    gasket = rng.choice(GASKETS)
    end = _end_connection(kind, rng)
    operator = _operator(kind, rng)

    face_to_face = round(0.9 * dn + 120 + rng.uniform(-8, 8), 1)
    height = round(3.0 * dn + 180 + rng.uniform(-10, 10), 1)

    pool = PART_POOL[kind]
    count = rng.randint(8, 14)
    chosen = pool[:count]
    if count > 1:
        head, tail = chosen[0], chosen[1:]
        rng.shuffle(tail)
        chosen = [head] + tail
    prefix = f"{TYPE_CODE[kind]}{rng.randint(100, 999)}"
    bom = [
        BomLine(
            item=index,
            part_no=f"{prefix}-{index:03d}",
            description=description,
            material={
                "body": body,
                "trim": trim,
                "seat": seat,
                "gasket": gasket,
            }.get(material, material),
            qty=_qty_for(description),
            remark=None,
        )
        for index, (description, material) in enumerate(chosen, start=1)
    ]

    dimension_pool = [
        Dimension(name="L", nominal_mm=face_to_face, tolerance="±2"),
        Dimension(name="H", nominal_mm=height, tolerance="±3"),
        Dimension(name="D", nominal_mm=round(dn * 1.6, 1), tolerance="±1.5"),
        Dimension(name="D1", nominal_mm=round(dn * 1.25, 1), tolerance="±1.5"),
        Dimension(name="b", nominal_mm=round(dn * 0.16, 1), tolerance="±0.5"),
        Dimension(name="f", nominal_mm=2.0, tolerance="±0.5"),
        Dimension(name="T", nominal_mm=round(dn * 0.1 + 10, 1), tolerance="±1"),
        Dimension(name="n-Ød", nominal_mm=18.0, tolerance=None),
    ]
    dimensions = dimension_pool[: rng.randint(4, 8)]

    drawing_no = f"GV-2026-{rng.randint(1, 9999):04d}"
    title = f"PN{pn} DN{dn} {TYPE_CN[kind]}装配图"
    return DrawingGT(
        drawing_no=drawing_no,
        title=title,
        project=f"PN{pn} DN{dn} {TYPE_CN[kind]}",
        revision=rng.choice(["0", "A", "B"]),
        date="2026-12-10",
        scale=rng.choice(["1:5", "1:10", "NTS"]),
        sheet="1/1",
        valve=ValveSpec(
            type=kind,
            dn=dn,
            dn_range=None,
            pn=pn,
            pressure_class=None,
            body_material=body,
            trim_material=trim,
            seat_material=seat,
            gasket_material=gasket,
            end_connection=end,
            operator=operator,
            face_to_face_mm=face_to_face,
            height_mm=height,
            design_standard=DESIGN_STANDARD[kind],
            test_standard=rng.choice(["API 598", "GB/T 13927"]),
        ),
        bom=bom,
        dimensions=dimensions,
        notes=[
            "未注公差按 GB/T 1804-m",
            "密封面不得有划伤、气孔等缺陷",
            "装配后按 API 598 做壳体与密封试验",
        ],
    )


def generate_drawing(
    seed: int,
    template: int,
    scan: bool = False,
    drawing_no: str | None = None,
) -> tuple[Image.Image, DrawingGT]:
    rng = random.Random(seed)
    gt = build_gt(rng, template)
    if drawing_no is not None:
        gt = gt.model_copy(update={"drawing_no": drawing_no})
    image = render_drawing(gt, rng, template, scan=scan)
    return image, gt


def save_drawing(
    image: Image.Image,
    gt: DrawingGT,
    image_path: Path,
    gt_path: Path,
) -> None:
    image_path.parent.mkdir(parents=True, exist_ok=True)
    gt_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(image_path)
    gt_path.write_text(gt.model_dump_json(indent=2), encoding="utf-8")
