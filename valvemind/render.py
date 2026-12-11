from __future__ import annotations

import io
import math
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from valvemind.schema import DrawingGT

FONT_CANDIDATES = [
    Path("C:/Windows/Fonts/msyh.ttc"),
    Path("C:/Windows/Fonts/simhei.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
]


@lru_cache(maxsize=64)
def load_cjk_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    raise RuntimeError("no CJK font found; install msyh/simhei/Noto Sans CJK")


def layout_for(template: int) -> dict[str, int]:
    variants = [
        {
            "bom_x": 40,
            "bom_y": 930,
            "notes_x": 900,
            "notes_y": 930,
            "title_x": 1480,
            "title_y": 1230,
            "view_cx": 990,
            "view_cy": 560,
            "top_x": 1900,
            "top_y": 300,
        },
        {
            "bom_x": 40,
            "bom_y": 900,
            "notes_x": 900,
            "notes_y": 900,
            "title_x": 1540,
            "title_y": 1200,
            "view_cx": 900,
            "view_cy": 560,
            "top_x": 1870,
            "top_y": 280,
        },
        {
            "bom_x": 40,
            "bom_y": 960,
            "notes_x": 900,
            "notes_y": 960,
            "title_x": 1420,
            "title_y": 1210,
            "view_cx": 1080,
            "view_cy": 560,
            "top_x": 1950,
            "top_y": 320,
        },
    ]
    return variants[template % len(variants)]


def draw_frame(draw: ImageDraw.ImageDraw, size: tuple[int, int]) -> None:
    width, height = size
    draw.rectangle((20, 20, width - 20, height - 20), outline="black", width=4)
    draw.rectangle((45, 45, width - 45, height - 45), outline="black", width=2)
    font = load_cjk_font(20)
    for index, label in enumerate("ABCD"):
        y = 45 + index * (height - 90) // 4
        draw.text((25, y + 20), label, font=font, fill="black")
    for index, label in enumerate("12345678"):
        x = 45 + index * (width - 90) // 8
        draw.text((x + 20, height - 42), label, font=font, fill="black")


def fit_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> str:
    if font.getlength(text) <= max_width:
        return text
    suffix = "…"
    while text and font.getlength(text + suffix) > max_width:
        text = text[:-1]
    return text + suffix


def draw_title_block(draw: ImageDraw.ImageDraw, gt: DrawingGT, layout: dict) -> None:
    x = layout["title_x"]
    y = layout["title_y"]
    w = 880
    h = 320
    draw.rectangle((x, y, x + w, y + h), outline="black", width=3)
    draw.line((x, y + 55, x + w, y + 55), fill="black", width=2)
    draw.line((x, y + 115, x + w, y + 115), fill="black", width=2)
    draw.line((x, y + 175, x + w, y + 175), fill="black", width=2)
    draw.line((x, y + 235, x + w, y + 235), fill="black", width=2)
    draw.line((x + 520, y + 115, x + 520, y + h), fill="black", width=2)
    draw.line((x + 520, y + 175, x + w, y + 175), fill="black", width=2)

    title_font = load_cjk_font(28)
    label_font = load_cjk_font(20)
    draw.text((x + 18, y + 10), "VALVEMIND · 阀门图纸", font=title_font, fill="black")
    draw.text(
        (x + 18, y + 68),
        fit_text(gt.title or "", title_font, 480),
        font=title_font,
        fill="black",
    )
    draw.text((x + 18, y + 128), "图号", font=label_font, fill="black")
    draw.text(
        (x + 120, y + 128),
        fit_text(gt.drawing_no or "N/A", label_font, 380),
        font=label_font,
        fill="black",
    )
    draw.text((x + 18, y + 188), "材料", font=label_font, fill="black")
    draw.text(
        (x + 120, y + 188),
        fit_text(gt.valve.body_material or "N/A", label_font, 380),
        font=label_font,
        fill="black",
    )
    draw.text((x + 18, y + 248), "比例", font=label_font, fill="black")
    draw.text((x + 120, y + 248), gt.scale or "NTS", font=label_font, fill="black")
    draw.text((x + 260, y + 248), "图幅", font=label_font, fill="black")
    draw.text((x + 340, y + 248), "A3", font=label_font, fill="black")
    draw.text((x + 260, y + 188), "日期", font=label_font, fill="black")
    draw.text((x + 340, y + 188), gt.date or "N/A", font=label_font, fill="black")
    draw.text((x + 540, y + 128), "版本", font=label_font, fill="black")
    draw.text((x + 620, y + 128), gt.revision or "A", font=label_font, fill="black")
    draw.text((x + 540, y + 188), "张次", font=label_font, fill="black")
    draw.text((x + 620, y + 188), gt.sheet or "1/1", font=label_font, fill="black")
    draw.text((x + 540, y + 248), "设计", font=label_font, fill="black")
    draw.text((x + 620, y + 248), "VALVEMIND", font=label_font, fill="black")


def draw_revision_table(draw: ImageDraw.ImageDraw, gt: DrawingGT, layout: dict) -> None:
    x = layout["title_x"]
    y = layout["title_y"] - 170
    w = 880
    row_h = 34
    draw.rectangle((x, y, x + w, y + row_h * 4), outline="black", width=2)
    font = load_cjk_font(18)
    headers = ["版本", "日期", "说明", "审核"]
    widths = [100, 220, 420, 140]
    cursor = x
    for header, width in zip(headers, widths):
        draw.line((cursor, y, cursor, y + row_h * 4), fill="black", width=1)
        draw.text((cursor + 8, y + 6), header, font=font, fill="black")
        cursor += width
    rows = [
        (gt.revision or "A", gt.date or "2026-12-10", "首次发布", "VLM"),
        ("B", "2026-12-10", "尺寸与 BOM 复核", "QA"),
        ("", "", "", ""),
    ]
    for index, row in enumerate(rows, start=1):
        top = y + row_h * index
        draw.line((x, top, x + w, top), fill="black", width=1)
        cursor = x
        for value, width in zip(row, widths):
            draw.text(
                (cursor + 8, top + 6),
                fit_text(value, font, width - 16),
                font=font,
                fill="black",
            )
            cursor += width


def draw_bom_table(draw: ImageDraw.ImageDraw, gt: DrawingGT, layout: dict) -> None:
    x = layout["bom_x"]
    y = layout["bom_y"]
    widths = [50, 140, 220, 250, 60, 100]
    row_h = 30
    header_h = 36
    total_w = sum(widths)
    font = load_cjk_font(18)
    header_font = load_cjk_font(19)
    draw.rectangle(
        (x, y, x + total_w, y + header_h + row_h * len(gt.bom)),
        outline="black",
        width=2,
    )
    headers = ["NO", "PART NO", "名称", "材料", "QTY", "备注"]
    cursor = x
    for header, width in zip(headers, widths):
        draw.line((cursor, y, cursor, y + header_h + row_h * len(gt.bom)), fill="black")
        draw.text((cursor + 4, y + 8), header, font=header_font, fill="black")
        cursor += width
    draw.line((x, y + header_h, x + total_w, y + header_h), fill="black", width=2)
    for index, line in enumerate(gt.bom):
        top = y + header_h + index * row_h
        draw.line((x, top, x + total_w, top), fill="black", width=1)
        values = [
            str(line.item),
            line.part_no,
            line.description,
            line.material or "",
            str(line.qty),
            line.remark or "",
        ]
        cursor = x
        for value, width in zip(values, widths):
            draw.text(
                (cursor + 4, top + 5),
                fit_text(value, font, width - 8),
                font=font,
                fill="black",
            )
            cursor += width


def draw_notes(draw: ImageDraw.ImageDraw, gt: DrawingGT, layout: dict) -> None:
    x = layout["notes_x"]
    y = layout["notes_y"]
    font = load_cjk_font(20)
    draw.text((x, y), "技术要求", font=load_cjk_font(24), fill="black")
    for index, note in enumerate(gt.notes, start=1):
        draw.text((x, y + 35 + index * 30), f"{index}. {note}", font=font, fill="black")


def draw_gate_valve_section(
    draw: ImageDraw.ImageDraw,
    gt: DrawingGT,
    layout: dict,
    line_width: int,
    hatch_angle: int,
) -> None:
    cx = layout["view_cx"]
    cy = layout["view_cy"]
    half_w = 230
    half_h = 130
    body = [
        (cx - half_w, cy - half_h),
        (cx - 120, cy - half_h),
        (cx - 80, cy - 70),
        (cx + 80, cy - 70),
        (cx + 120, cy - half_h),
        (cx + half_w, cy - half_h),
        (cx + half_w, cy + half_h),
        (cx + 120, cy + half_h),
        (cx + 80, cy + 70),
        (cx - 80, cy + 70),
        (cx - 120, cy + half_h),
        (cx - half_w, cy + half_h),
    ]
    draw.polygon(body, outline="black", width=line_width)
    for offset in range(-180, 181, 24):
        draw.line(
            (cx - 200, cy + offset, cx + 200, cy + offset - 40),
            fill="black",
            width=max(1, line_width - 1),
        )
    for side in (-1, 1):
        flange_x = cx + side * (half_w + 70)
        draw.rectangle(
            (flange_x - 35, cy - 175, flange_x + 35, cy + 175),
            outline="black",
            width=line_width,
        )
        for hole_y in range(cy - 140, cy + 141, 70):
            draw.ellipse(
                (flange_x - 8, hole_y - 8, flange_x + 8, hole_y + 8),
                outline="black",
                width=2,
            )
    draw.rectangle(
        (cx - 80, cy - 280, cx + 80, cy - half_h),
        outline="black",
        width=line_width,
    )
    draw.rectangle(
        (cx - 110, cy - 300, cx + 110, cy - 280),
        outline="black",
        width=line_width,
    )
    draw.line((cx, cy - 460, cx, cy - 120), fill="black", width=line_width)
    draw.ellipse((cx - 120, cy - 510, cx + 120, cy - 430), outline="black", width=line_width)
    for angle in range(0, 360, 45):
        rad = math.radians(angle)
        draw.line(
            (
                cx,
                cy - 470,
                cx + int(110 * math.cos(rad)),
                cy - 470 + int(40 * math.sin(rad)),
            ),
            fill="black",
            width=2,
        )
    wedge = [
        (cx - 55, cy - 60),
        (cx + 55, cy - 60),
        (cx + 35, cy + 55),
        (cx - 35, cy + 55),
    ]
    draw.polygon(wedge, outline="black", width=line_width)
    draw.line((cx - 260, cy, cx + 260, cy), fill="black", width=1)
    draw.line((cx, cy - 560, cx, cy + 220), fill="black", width=1)
    draw.text((cx - 30, cy + 190), "主视图", font=load_cjk_font(22), fill="black")


def draw_top_view(draw: ImageDraw.ImageDraw, gt: DrawingGT, layout: dict) -> None:
    cx = layout["top_x"]
    cy = layout["top_y"]
    draw.ellipse((cx - 150, cy - 150, cx + 150, cy + 150), outline="black", width=3)
    draw.ellipse((cx - 90, cy - 90, cx + 90, cy + 90), outline="black", width=2)
    for angle in range(0, 360, 45):
        rad = math.radians(angle)
        x = cx + int(120 * math.cos(rad))
        y = cy + int(120 * math.sin(rad))
        draw.ellipse((x - 8, y - 8, x + 8, y + 8), outline="black", width=2)
    draw.line((cx - 190, cy, cx + 190, cy), fill="black", width=1)
    draw.line((cx, cy - 190, cx, cy + 190), fill="black", width=1)
    draw.text((cx - 40, cy + 175), "俯视图", font=load_cjk_font(22), fill="black")


def draw_dimensions(
    draw: ImageDraw.ImageDraw,
    gt: DrawingGT,
    layout: dict,
) -> None:
    cx = layout["view_cx"]
    cy = layout["view_cy"]
    font = load_cjk_font(20)
    by_name = {dim.name: dim.nominal_mm for dim in gt.dimensions}

    def label(name: str, x: int, y: int) -> None:
        if name in by_name:
            draw.text((x, y), f"{name}={by_name[name]:.0f}", font=font, fill="black")

    draw.line((cx - 300, cy + 230, cx + 300, cy + 230), fill="black", width=1)
    draw.line((cx - 300, cy + 220, cx - 300, cy + 240), fill="black", width=1)
    draw.line((cx + 300, cy + 220, cx + 300, cy + 240), fill="black", width=1)
    label("L", cx - 40, cy + 238)

    draw.line((cx + 360, cy - 170, cx + 360, cy + 170), fill="black", width=1)
    draw.line((cx + 350, cy - 170, cx + 370, cy - 170), fill="black", width=1)
    draw.line((cx + 350, cy + 170, cx + 370, cy + 170), fill="black", width=1)
    label("H", cx + 375, cy - 10)

    draw.line((cx - 350, cy - 170, cx - 350, cy + 170), fill="black", width=1)
    label("D", cx - 390, cy - 60)
    label("b", cx - 340, cy + 185)
    label("D1", cx - 390, cy + 20)


def draw_callouts(draw: ImageDraw.ImageDraw, gt: DrawingGT, layout: dict) -> None:
    cx = layout["view_cx"]
    cy = layout["view_cy"]
    font = load_cjk_font(18)
    positions = [
        (cx - 300, cy - 240),
        (cx - 220, cy - 300),
        (cx - 120, cy - 340),
        (cx + 160, cy - 300),
        (cx + 260, cy - 230),
        (cx + 300, cy - 80),
        (cx + 300, cy + 90),
        (cx + 240, cy + 230),
        (cx - 240, cy + 230),
        (cx - 320, cy + 100),
    ]
    for index in range(min(len(gt.bom), len(positions))):
        x, y = positions[index]
        target_x = cx + (index - 4) * 30
        target_y = cy + (index % 3 - 1) * 40
        draw.line((x, y, target_x, target_y), fill="black", width=1)
        draw.ellipse((x - 16, y - 16, x + 16, y + 16), outline="black", width=2)
        text = str(index + 1)
        draw.text(
            (x - 6 * len(text), y - 10),
            text,
            font=font,
            fill="black",
        )


def apply_scan_effects(image: Image.Image, rng: random.Random, strength: float = 1.0) -> Image.Image:
    angle = rng.uniform(-1.5, 1.5) * strength
    image = image.rotate(angle, resample=Image.BICUBIC, fillcolor="white")
    image = image.filter(ImageFilter.GaussianBlur(radius=0.5 * strength))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    buffer.seek(0)
    image = Image.open(buffer).convert("RGB")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for _ in range(int(500 * strength)):
        x = rng.randrange(image.width)
        y = rng.randrange(image.height)
        shade = rng.randint(0, 60)
        draw.point((x, y), fill=(shade, shade, shade, 80))
    draw.text(
        (image.width - 360, image.height - 90),
        "SAMPLE",
        font=load_cjk_font(48),
        fill=(200, 30, 30, 90),
    )
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    return image


def render_drawing(
    gt: DrawingGT,
    rng: random.Random,
    template: int,
    scan: bool = False,
) -> Image.Image:
    from valvemind.generator import IMAGE_SIZE

    layout = layout_for(template)
    image = Image.new("RGB", IMAGE_SIZE, "white")
    draw = ImageDraw.Draw(image)
    draw_frame(draw, IMAGE_SIZE)
    draw_title_block(draw, gt, layout)
    draw_revision_table(draw, gt, layout)
    draw_bom_table(draw, gt, layout)
    draw_notes(draw, gt, layout)
    line_width = 3 if template % 2 == 0 else 2
    hatch_angle = 45 if template % 3 else 60
    draw_gate_valve_section(draw, gt, layout, line_width, hatch_angle)
    draw_top_view(draw, gt, layout)
    draw_dimensions(draw, gt, layout)
    draw_callouts(draw, gt, layout)
    if scan:
        image = apply_scan_effects(image, rng, strength=1.0)
    return image
