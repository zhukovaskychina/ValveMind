"""Create the human-checked real-drawing label set.

Covers 10 YINKE GA drawings plus 10 Fevisa gate-valve range drawings. They are
evaluation-only: the vendor PDFs are copyrighted samples and are not used for
training or redistribution. Only the first three BOM lines are labeled;
bom_line_count records the full table size visible on the drawing.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

LICENSE = (
    "© 2026 YINKE VALVE; 'Website sample · Not for fabrication'; "
    "no reuse or training license stated. Internal evaluation only."
)
IMG = "data/real-eval/v1/pages/yinke"
PDF = "data/real-eval/v1/raw/yinke"

FEVISA_LICENSE = (
    "© 2026 Valvulas Fevisa S.A.U.; no license or reuse terms stated. "
    "Internal evaluation only; not for training or redistribution."
)
FEVISA_IMG = "data/real-eval/v1/pages/fevisa"
FEVISA_PDF = "data/real-eval/v1/raw/fevisa"


def bom(item: int, description: str, material: str | None, qty: int, remark: str | None = None) -> dict:
    return {
        "item": item,
        "part_no": str(item),
        "description": description,
        "material": material,
        "qty": qty,
        "remark": remark,
    }


def valve(
    kind: str,
    dn: int | None,
    pressure_class: str,
    body_material: str,
    trim_material: str,
    seat_material: str,
    end_connection: str,
    operator: str,
    face_to_face_mm: float | None,
    height_mm: float | None,
    design_standard: str,
    *,
    dn_range: str | None = None,
    gasket_material: str | None = None,
    pn: int | None = None,
    test_standard: str = "API 598",
) -> dict:
    return {
        "type": kind,
        "dn": dn,
        "dn_range": dn_range,
        "pn": pn,
        "pressure_class": pressure_class,
        "body_material": body_material,
        "trim_material": trim_material,
        "seat_material": seat_material,
        "gasket_material": gasket_material,
        "end_connection": end_connection,
        "operator": operator,
        "face_to_face_mm": face_to_face_mm,
        "height_mm": height_mm,
        "design_standard": design_standard,
        "test_standard": test_standard,
    }


YINKE_LABELS = [
    {
        "id": "yinke-api-602-gate-800-dn50-sw",
        "image": f"{IMG}/api-602-forged-steel-gate-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/api-602-forged-steel-gate-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 16,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "BODY", "ASTM A182 F91", 1),
            bom(2, "SEAT RING", "STELLITE 6", 2),
            bom(3, "GATE (WEDGE)", "A182 F91 + STL 6", 1),
        ],
        "gt": {
            "drawing_no": "YKV-GA-800-02-SW-F91-00",
            "title": "API 602 FORGED STEEL GATE VALVE",
            "revision": "0",
            "date": "2025-05-18",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("gate", 50, "800", "ASTM A182 F91", "A276 410 + STELLITE 6",
                           "STELLITE 6", "SW", "handwheel", 216.0, 385.0,
                           "API 602 / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 216.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
    {
        "id": "yinke-api-600-gate-600-dn200-rf",
        "image": f"{IMG}/api-600-bolted-bonnet-gate-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/api-600-bolted-bonnet-gate-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 17,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "BODY", "ASTM A216 WCB", 1),
            bom(2, "BODY SEAT RING", "STELLITE 6", 2),
            bom(3, "BODY", "ASTM A216 WCB", 1),
        ],
        "gt": {
            "drawing_no": "YKV-GA-600-08-RF-BB-00",
            "title": "API 600 BOLTED BONNET GATE VALVE",
            "revision": "0",
            "date": "2025-05-28",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("gate", 200, "600", "ASTM A216 WCB", "13Cr / STL + HF",
                           "STELLITE 6", "RF", "handwheel", 292.0, 910.0,
                           "API 600 / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 292.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
    {
        "id": "yinke-api-602-globe-800-dn50-sw",
        "image": f"{IMG}/api-602-forged-steel-globe-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/api-602-forged-steel-globe-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 18,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "BODY SEALING SURFACE", "STELLITE 6", 1),
            bom(2, "SOCKET WELD END", "A105N FORGED", 2),
            bom(3, "BODY", "A105N FORGED", 1),
        ],
        "gt": {
            "drawing_no": "YKV-GA-800-02-SW-GV-01",
            "title": "API 602 FORGED STEEL GLOBE VALVE",
            "revision": "0",
            "date": "2025-05-28",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("globe", 50, "800", "A105N FORGED", "13Cr / STL + HF",
                           "STELLITE 6", "SW", "handwheel", 216.0, 327.0,
                           "API 602 / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 216.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
    {
        "id": "yinke-api-600-globe-600-dn200-rf",
        "image": f"{IMG}/api-600-bolted-bonnet-globe-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/api-600-bolted-bonnet-globe-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 20,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "BODY BOLT", "ALLOY STEEL", 8),
            bom(2, "BODY GASKET", "SPIRAL WOUND + GRAPHITE", 1),
            bom(3, "BODY SEAT RING", "STELLITE 6", 2),
        ],
        "gt": {
            "drawing_no": "YKV-GA-600-08-GL-RF-00",
            "title": "API 600 BOLTED BONNET GLOBE VALVE",
            "revision": "A",
            "date": "2025-05-28",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("globe", 200, "600", "ASTM A216 WCB", "13Cr / STL + HF",
                           "STELLITE 6", "RF", "handwheel", 419.0, 905.0,
                           "API 600 / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 419.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
    {
        "id": "yinke-api-600-swing-check-600-dn200-rf",
        "image": f"{IMG}/api-600-swing-check-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/api-600-swing-check-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 12,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "DRAIN PLUG", "CARBON STEEL A105", 1),
            bom(2, "SEAT RING RETAINER", "CARBON STEEL", 1),
            bom(3, "BODY", "CARBON STEEL A216 WCB", 1),
        ],
        "gt": {
            "drawing_no": "YKV-GA-600-08-CH-00",
            "title": "API 600 SWING CHECK VALVE",
            "revision": "0",
            "date": "2025-05-18",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("check", 200, "600", "ASTM A216 WCB", "A105 + 13Cr",
                           "STELLITE 6", "RF", "automatic", 927.0, 546.0,
                           "API 600 / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 927.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
    {
        "id": "yinke-api-602-piston-check-800-dn50-sw",
        "image": f"{IMG}/api-602-piston-check-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/api-602-piston-check-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 13,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "BODY END", "FORGED STEEL A105", 2),
            bom(2, "SOCKET WELD INSERT", "STAINLESS STEEL A276 316", 2),
            bom(3, "NAME PLATE", "STAINLESS STEEL A182 F304", 1),
        ],
        "gt": {
            "drawing_no": "YKV-CV-800-02-SW-RF-00",
            "title": "API 602 PISTON CHECK VALVE",
            "revision": "0",
            "date": "2025-05-28",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("check", 50, "800", "ASTM A105", "13Cr / STL + STO",
                           "STELLITE 6", "SW", "automatic", 216.0, 138.0,
                           "API 602 / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 216.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
    {
        "id": "yinke-api-594-dual-plate-check-300-dn150-wafer",
        "image": f"{IMG}/api-594-dual-plate-wafer-check-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/api-594-dual-plate-wafer-check-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 12,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "BODY", "CARBON STEEL A216 WCB", 1),
            bom(2, "SEAT RING", "STAINLESS STEEL A276 304", 1),
            bom(3, "PLATE BUSHING", "PTFE", 2),
        ],
        "gt": {
            "drawing_no": "YKV-CV-300-06-WF-00",
            "title": "WAFER CHECK VALVE (DUAL PLATE TYPE)",
            "revision": "A",
            "date": "2026-08-18",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("check", 150, "300", "ASTM A216 WCB", "ASTM A276 304",
                           "METAL SEAT", "WAFER", "automatic", 124.0, None,
                           "API 594 / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 124.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
    {
        "id": "yinke-api-6d-trunnion-ball-600-dn150-rf",
        "image": f"{IMG}/api-6d-trunnion-mounted-ball-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/api-6d-trunnion-mounted-ball-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 18,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "BODY STUD NUT", "ALLOY STEEL A194 2H", 32),
            bom(2, "BODY", "ASTM A216 WCB", 1),
            bom(3, "END CAP BOLT", "ALLOY STEEL A193 B7", 16),
        ],
        "gt": {
            "drawing_no": "YKV-GA-600-06-RF-GO-01",
            "title": "TRUNNION MOUNTED BALL VALVE (FULL BORE)",
            "revision": "A",
            "date": "2026-08-18",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("ball", 150, "600", "ASTM A216 WCB", "A105 + ENP",
                           "PTFE", "RF", "gear", 559.0, None,
                           "API 6D / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 559.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
    {
        "id": "yinke-floating-ball-300-dn150-rf",
        "image": f"{IMG}/floating-ball-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/floating-ball-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 17,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "BODY SEAL RING", "SS316 A276 316", 2),
            bom(2, "GASKET", "SPIRAL WOUND SS304 + GRAPHITE", 2),
            bom(3, "END CAP BOLT", "ASTM A193 B7", 4, "SETS"),
        ],
        "gt": {
            "drawing_no": "YKV-BV-300-06-RF-00",
            "title": "FLOATING BALL VALVE - FULL BORE",
            "revision": "0",
            "date": "2025-05-18",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("ball", 150, "300", "ASTM A216 WCB", "A105 + ENP",
                           "PTFE", "RF", "lever / gear", 457.0, None,
                           "API 6D / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 457.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
    {
        "id": "yinke-api-599-plug-300-dn150-rf",
        "image": f"{IMG}/api-599-lubricated-plug-valve-ga-drawing.png",
        "source_pdf": f"{PDF}/api-599-lubricated-plug-valve-ga-drawing.pdf",
        "source": "YINKE",
        "license_note": LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": 20,
        "bom_label_scope": "first3",
        "bom": [
            bom(1, "BODY DRAIN PLUG", "CARBON STEEL A105", 1),
            bom(2, "PIPE PLUG", "CARBON STEEL", 1),
            bom(3, "LUBRICATION PASSAGE", "CARBON STEEL A216 WCB", 1),
        ],
        "gt": {
            "drawing_no": "YKV-GA-599-06-RF-00",
            "title": "API 599 LUBRICATED PLUG VALVE",
            "revision": "0",
            "date": "2025-05-28",
            "scale": "NTS",
            "sheet": "1 OF 1",
            "valve": valve("plug", 150, "300", "A216 WCB", "A216 WCB / 410 SS OVERLAY",
                           "LUBRICATED", "RF", "handwheel / wrench", 292.0, 740.0,
                           "API 599 / ASME B16.34"),
            "dimensions": [{"name": "L", "nominal_mm": 292.0, "tolerance": None}],
            "notes": ["WEBSITE SAMPLE - NOT FOR FABRICATION"],
        },
    },
]


def fevisa_row(
    rid: str,
    stem: str,
    title: str,
    valve_spec: dict,
    bom_line_count: int,
    bom_lines: list[dict],
    notes: list[str],
) -> dict:
    return {
        "id": rid,
        "image": f"{FEVISA_IMG}/{stem}.png",
        "source_pdf": f"{FEVISA_PDF}/{stem}.pdf",
        "source_doc_id": stem,
        "source": "FEVISA",
        "license_note": FEVISA_LICENSE,
        "label_status": "human_checked",
        "labeled_at": "2026-12-10",
        "has_section_view": True,
        "has_bom": True,
        "bom_line_count": bom_line_count,
        "bom_label_scope": "first3",
        "bom": bom_lines,
        "gt": {
            "drawing_no": "",
            "drawing_no_visible": False,
            "title": title,
            "revision": None,
            "date": None,
            "scale": None,
            "sheet": None,
            "valve": valve_spec,
            "dimensions": [],
            "notes": notes,
        },
    }


FEVISA_LABELS = [
    fevisa_row(
        "fevisa-gate-150-2-24-rf",
        "7f64be7575-cast-gate-valve-150cls-wcb-2inc-to-24inc-rf",
        '2" to 24" GATE VALVE - CLASS-150',
        valve(
            "gate", None, "150", "ASTM A216 WCB + STL", "13Cr", "13Cr / STL",
            "RF", "handwheel", None, None, "ANSI B16.34 & API 600",
            dn_range="2-24 in", gasket_material="SS304 + graphite",
        ),
        10,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "WEDGE", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "STEM", "ASTM A182 F6a", 1),
        ],
        ["range drawing 2-24 in; section view and 10-line BOM; no drawing number on sheet"],
    ),
    fevisa_row(
        "fevisa-gate-300-2-24-rf",
        "9ac9df4d5c-cast-gate-valve-300cls-wcb-2inc-to-24inc-rf",
        '2" to 24" GATE VALVE - CLASS-300',
        valve(
            "gate", None, "300", "ASTM A216 WCB + STL", "13Cr", "13Cr / STL",
            "RF", "handwheel", None, None, "ASME B16.34 / API 600",
            dn_range="2-24 in", gasket_material="SS + graphite",
        ),
        10,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "WEDGE", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "STEM", "ASTM A182 F6a", 1),
        ],
        ["range drawing 2-24 in; section view and 10-line BOM; no drawing number on sheet"],
    ),
    fevisa_row(
        "fevisa-gate-600-2-14-rf",
        "32902a08fd-cast-gate-valve-600cls-wcb-2inc-to-14inc-rf",
        '2" to 14" GATE VALVE - CLASS-600',
        valve(
            "gate", None, "600", "ASTM A216 WCB + STL", "13Cr", "13Cr / STL",
            "RF", "handwheel", None, None, "ASME B16.34 / API 600",
            dn_range="2-14 in", gasket_material="SS + graphite",
        ),
        10,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "WEDGE", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "STEM", "ASTM A182 F6a", 1),
        ],
        ["range drawing 2-14 in; section view and 10-line BOM; no drawing number on sheet"],
    ),
    fevisa_row(
        "fevisa-gate-1500-3-5-rtj",
        "ca3bf3e6be-cast-gate-valve-1500cls-wcb-3inc-to-5inc-rtj",
        '3"-5" GATE VALVE - CLASS-1500',
        valve(
            "gate", None, "1500", "ASTM A216 WCB + STL", "13Cr", "13Cr / STL",
            "RTJ", "handwheel", None, None, "API 600",
            dn_range="3-5 in", gasket_material="SS304",
        ),
        20,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "WEDGE", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "STEM", "ASTM A182 F6a", 1),
        ],
        ["range drawing 3-5 in; RTJ ring-groove details D3/E/F; 20-line BOM"],
    ),
    fevisa_row(
        "fevisa-gate-300-26-30-rf",
        "0fda5543b5-cast-gate-valve-300cls-wcb-26inc-to-30inc-rf",
        '26"-30" GATE VALVE - CLASS-300',
        valve(
            "gate", None, "300", "ASTM A216 WCB + STL", "13Cr", "13Cr / STL",
            "RF", "gear", None, None, "ASME B16.34 / API 600",
            dn_range="26-30 in", gasket_material="SS + graphite",
        ),
        19,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "WEDGE", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "STEM", "ASTM A182 F6a", 1),
        ],
        ["range drawing 26-30 in; gear operator (BOM item 19 GEAR); 19-line BOM"],
    ),
    fevisa_row(
        "fevisa-gate-600-16-28-rf",
        "3ee8f38975-cast-gate-valve-600cls-wcb-16inc-to-28inc-rf",
        '16"~28" GATE VALVE CLASS-600',
        valve(
            "gate", None, "600", "ASTM A216 WCB + STL", "13Cr", "13Cr / STL",
            "RF", "gear", None, None, "ASME B16.34 / API 600",
            dn_range="16-28 in", gasket_material="SS + graphite",
        ),
        19,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "WEDGE", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "STEM", "ASTM A182 F6a", 1),
        ],
        ["range drawing 16-28 in; gear operator (BOM item 19 GEAR); 19-line BOM"],
    ),
    fevisa_row(
        "fevisa-gate-800-0-5-2-fnpt",
        "6e43b95e2b-forged-gate-valve-800cls-a105-0-5inc-to-2inc-fnpt",
        "GATE VALVE - FORGED A105 TRIM#4, FNPT END 800LB, 1/2-2 INCH (DN15-DN50)",
        valve(
            "gate", None, "800", "ASTM A105 (forged)", "A276 420", "A276 410 + STL",
            "NPT", "handwheel", None, None, "API 602 / ASME B16.34",
            dn_range="1/2-2 in (DN15-DN50)", gasket_material="304 + graphite",
        ),
        18,
        [
            bom(1, "BODY", "A105", 1),
            bom(2, "WEDGE", "A276 420", 1),
            bom(3, "SEAT RING", "A276 410 + STL", 1),
        ],
        [
            "forged 800 LB gate valve, FNPT per ASME B1.20.1; size range 1/2-2 in",
            "18-line BOM; no drawing number in title block",
        ],
    ),
    fevisa_row(
        "fevisa-gate-1500-6-16-rtj",
        "8fed69d77f-cast-gate-valve-1500cls-wcb-6inc-to-16inc-rtj",
        '6"~12" GATE VALVE - CLASS-1500',
        valve(
            "gate", None, "1500", "ASTM A216 WCB + STL", "13Cr", "13Cr / STL",
            "RTJ", "gear", None, None, "API 600",
            dn_range="6-16 in", gasket_material="SS + graphite",
        ),
        21,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "WEDGE", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "STEM", "ASTM A182 F6a", 1),
        ],
        [
            "sheet title says 6~12 in but dimension table lists NPS 6-16; label uses 6-16 in",
            "RTJ ring-groove details; gear operator; 21-line BOM",
        ],
    ),
    fevisa_row(
        "fevisa-gate-800-0-5-2-sw",
        "9407b00e95-forged-gate-valve-800cls-a105-0-5inc-to-2inc-sw",
        "GATE VALVE - FORGED A105 TRIM#4, SW END 800LB, 1/2-2 INCH (DN15-DN50)",
        valve(
            "gate", None, "800", "ASTM A105 (forged)", "A276 420", "A276 410 + STL",
            "SW", "handwheel", None, None, "API 602 / ASME B16.34",
            dn_range="1/2-2 in (DN15-DN50)", gasket_material="304 + graphite",
        ),
        18,
        [
            bom(1, "BODY", "A105", 1),
            bom(2, "WEDGE", "A276 420", 1),
            bom(3, "SEAT RING", "A276 410 + STL", 1),
        ],
        [
            "forged 800 LB gate valve, socket weld per ASME B16.11; size range 1/2-2 in",
            "18-line BOM; no drawing number in title block",
        ],
    ),
    fevisa_row(
        "fevisa-gate-900-4-6-rtj",
        "e820dbf8b6-cast-gate-valve-900cls-wcb-4inc-to-6inc-rtj",
        '4"~6" GATE VALVE - CLASS-900',
        valve(
            "gate", None, "900", "ASTM A216 WCB + STL", "13Cr", "13Cr / STL",
            "RTJ", "handwheel", None, None, "API 600",
            dn_range="4-6 in", gasket_material="SS304",
        ),
        20,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "WEDGE", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "STEM", "ASTM A182 F6a", 1),
        ],
        ["range drawing 4-6 in; RTJ ring-groove details D3/E/F; 20-line BOM"],
    ),
    fevisa_row(
        "fevisa-globe-300-2-12-rf",
        "169ec2625b-cast-globe-valve-300cls-wcb-2inc-to-12inc-rf",
        '2" to 12" GLOBE VALVE - CLASS-300',
        valve(
            "globe", None, "300", "ASTM A216 WCB + STL", "A105 + 13Cr", "13Cr / STL",
            "RF", "handwheel", None, None, "ASME B16.34",
            dn_range="2-12 in", gasket_material="SS + graphite",
        ),
        10,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "DISC", "ASTM A105 + 13Cr", 1),
            bom(3, "STEM", "ASTM A182 F6a", 1),
        ],
        ["range drawing 2-12 in; globe valve, handwheel; 10-line BOM"],
    ),
    fevisa_row(
        "fevisa-globe-1500-3-5-rtj",
        "005dad2f7d-globe-1500lb-3in-to-5in-wcb-trim8-rtj-hw",
        '3"-5" GLOBE VALVE - CLASS-1500',
        valve(
            "globe", None, "1500", "ASTM A216 WCB + STL", "A105 + 13Cr", "13Cr / STL",
            "RTJ", "handwheel", None, None, "ASME B16.34",
            dn_range="3-5 in", gasket_material="SS + graphite",
        ),
        21,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "MAIN DISC", "ASTM A105 + 13Cr", 1),
            bom(3, "AUXILIARY DISC", "ASTM A105 + 13Cr", 1),
        ],
        ["range drawing 3-5 in; globe valve, RTJ details D3/E/F; 21-line BOM"],
    ),
    fevisa_row(
        "fevisa-globe-150-14-16-rf",
        "3411110638-globe-150lb-14in-16in-wcb-trim8-rf-gear",
        '14"-16" GLOBE VALVE - CLASS-150',
        valve(
            "globe", None, "150", "ASTM A216 WCB + STL", "A105 + 13Cr", "13Cr / STL",
            "RF", "gear", None, None, "BS 1873",
            dn_range="14-16 in",
        ),
        21,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "MAIN DISC", "ASTM A105 + 13Cr", 1),
            bom(3, "DISC NUT", "CARBON STEEL", 1),
        ],
        ["range drawing 14-16 in; globe valve, gear operator; 21-line BOM; no gasket row"],
    ),
    fevisa_row(
        "fevisa-globe-800-0-5-2-fnpt",
        "4523d9ed8a-forged-globe-valve-800cls-a105-0-5inc-to-2inc-fnpt",
        "GLOBE VALVE - FORGED A105 TRIM#8, FNPT END 800LB, 1/2-2 INCH (DN15-DN50)",
        valve(
            "globe", None, "800", "ASTM A105 + STL", "A276 420", "STL",
            "NPT", "handwheel", None, None, "API 602 / ASME B16.34",
            dn_range="1/2-2 in (DN15-DN50)", gasket_material="304 + graphite",
        ),
        17,
        [
            bom(1, "BODY", "A105 + STL", 1),
            bom(2, "DISC", "A276 420", 1),
            bom(3, "STEM", "A276 410", 1),
        ],
        ["forged globe 800 LB, FNPT, 1/2-2 in; 17-line BOM"],
    ),
    fevisa_row(
        "fevisa-check-600-2-12-rf",
        "19fe2ce61e-check-600lb-2in-to-12in-wcb-trim8-rf",
        '2" to 12" CHECK VALVE - CLASS-600',
        valve(
            "check", None, "600", "ASTM A216 WCB + STL", "A216 WCB + 13Cr", "13Cr / STL",
            "RF", "automatic", None, None, "ASME B16.34",
            dn_range="2-12 in", gasket_material="SS + graphite",
        ),
        9,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "DISC", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "HINGE", "ASTM A216 WCB", 1),
        ],
        ["range drawing 2-12 in; swing check, automatic; 9-line BOM"],
    ),
    fevisa_row(
        "fevisa-check-1500-2-5-rtj",
        "07586cad76-check-1500lb-2in-to-5in-wcb-trim8-rtj",
        '2"-5" CHECK VALVE - CLASS-1500',
        valve(
            "check", None, "1500", "ASTM A216 WCB + STL", "A216 WCB + 13Cr", "13Cr / STL",
            "RTJ", "automatic", None, None, "BS 1868",
            dn_range="2-5 in",
        ),
        11,
        [
            bom(1, "BODY", "ASTM A216 WCB + STL", 1),
            bom(2, "DISC", "ASTM A216 WCB + 13Cr", 1),
            bom(3, "DISC BOLT", "ASTM A193 B7", 1),
        ],
        ["range drawing 2-5 in; swing check, RTJ details D3/E/F; 11-line BOM"],
    ),
    fevisa_row(
        "fevisa-check-800-0-5-2-fnpt",
        "2efd32a1a4-forged-piston-check-valve-800cls-a105-0-5inc-to-2inc-fnpt",
        "PISTON CHECK VALVE - FORGED A105 TRIM#4, FNPT END 800LB, 1/2-2 INCH (DN15-DN50)",
        valve(
            "check", None, "800", "ASTM A105 + STL", "A276 420", "STL",
            "NPT", "automatic", None, None, "API 602 / ASME B16.34",
            dn_range="1/2-2 in (DN15-DN50)", gasket_material="304 + graphite",
        ),
        7,
        [
            bom(1, "BODY", "A105 + STL", 1),
            bom(2, "BONNET", "A105", 1),
            bom(3, "DISC", "A276 420", 1),
        ],
        ["forged piston check 800 LB, FNPT, 1/2-2 in; 7-line BOM"],
    ),
    fevisa_row(
        "fevisa-ball-trunnion-600-2-rf",
        "3b1b40a7e2-trunnion-ball-valve-600lb-2in-wcb-ss316-rf-lever",
        '2" Trunnion Ball Valve - Class 600#',
        valve(
            "ball", 50, "600", "ASTM A216 WCB", "A182 F316", "NYLON",
            "RF", "lever", 292.0, None, "API 6D",
            gasket_material="SS304 + graphite",
        ),
        17,
        [
            bom(1, "BODY", "A216 WCB", 1),
            bom(2, "SCREW", "A193 B7", 1),
            bom(3, "TRUNNION", "17-4PH", 1),
        ],
        ["single size 2 in; trunnion ball, lever operator; 17-line BOM"],
    ),
    fevisa_row(
        "fevisa-ball-floating-150-0-5-3-rf",
        "00e0873e07-fbv-150lb-0-5in-to-3in-wcb-ss316-rf-lever",
        '1/2"-3" Floating Ball Valve - Class 150#',
        valve(
            "ball", None, "150", "ASTM A216 WCB", "SS316", "PTFE",
            "RF", "lever", None, None, "API 6D",
            dn_range="1/2-3 in", gasket_material="SS304 + graphite",
        ),
        15,
        [
            bom(1, "BODY", "A216 WCB", 1),
            bom(2, "BODY GASKET", "SS304 + GRAPHITE", 1),
            bom(3, "NUT", "A194-2H", 1),
        ],
        ["range drawing 1/2-3 in; floating ball, lever operator; 15-line BOM"],
    ),
    fevisa_row(
        "fevisa-ball-floating-1500-0-5-1-5-rtj",
        "6a582df80f-forged-floating-ball-valve-1500cls-a105-0-5in-to-1-5inc-rtj",
        '1/2"-1 1/2" Floating Ball Valve - Class 1500# RTJ',
        valve(
            "ball", None, "1500", "ASTM A105 (forged)", "A182 F316", "NYLON",
            "RTJ", "lever", None, None, "API 6D",
            dn_range="1/2-1.5 in", gasket_material="SS304 + graphite",
        ),
        14,
        [
            bom(1, "BODY", "ASTM A105", 1),
            bom(2, "SEAT", "NYLON", 1),
            bom(3, "BALL", "A182-F316", 1),
        ],
        ["range drawing 1/2-1.5 in; forged floating ball, RTJ, lever; 14-line BOM"],
    ),
]

ANNOTATIONS = Path("data/real-eval/v1/fevisa_annotations.jsonl")


def load_annotations(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        rows.append(
            fevisa_row(
                d["id"],
                d["stem"],
                d["title"],
                valve(
                    d["type"], d["dn"], d["pclass"], d["body"], d["trim"],
                    d["seat"], d["end"], d["operator"], d.get("face_to_face_mm"),
                    d.get("height_mm"), d["design"],
                    dn_range=d["dn_range"], gasket_material=d["gasket"],
                ),
                d["bom_count"],
                [
                    bom(i, desc, mat, qty)
                    for i, (desc, mat, qty) in enumerate(d["bom"], start=1)
                ],
                d["notes"],
            )
        )
    return rows


if ANNOTATIONS.exists():
    FEVISA_LABELS += load_annotations(ANNOTATIONS)

LABELS = YINKE_LABELS + FEVISA_LABELS


def validate(rows: list[dict], root: Path) -> list[str]:
    errors: list[str] = []
    ids: set[str] = set()
    source_ids: set[str] = set()
    for row in rows:
        rid = row.get("id", "")
        if not rid:
            errors.append("missing id")
        elif rid in ids:
            errors.append(f"duplicate id: {rid}")
        ids.add(rid)
        sid = row.get("source_doc_id")
        if sid:
            if sid in source_ids:
                errors.append(f"{rid}: duplicate source_doc_id: {sid}")
            source_ids.add(sid)
        for key in ("image", "source_pdf", "gt", "bom", "bom_line_count"):
            if key not in row:
                errors.append(f"{rid}: missing {key}")
        if not (root / row["image"]).exists():
            errors.append(f"{rid}: image missing: {row['image']}")
        if not (root / row["source_pdf"]).exists():
            errors.append(f"{rid}: source_pdf missing: {row['source_pdf']}")
        if row.get("bom_line_count", 0) < len(row.get("bom", [])):
            errors.append(f"{rid}: bom_line_count smaller than labeled BOM")
        gt = row.get("gt", {})
        if "drawing_no" not in gt:
            errors.append(f"{rid}: missing drawing_no")
        elif not gt["drawing_no"] and gt.get("drawing_no_visible", True):
            errors.append(f"{rid}: empty drawing_no but drawing_no_visible is not false")
        valve = gt.get("valve", {})
        for key in (
            "type", "dn", "dn_range", "pn", "pressure_class", "body_material",
            "trim_material", "seat_material", "gasket_material", "end_connection",
            "operator", "face_to_face_mm", "height_mm", "design_standard",
            "test_standard",
        ):
            if key not in valve:
                errors.append(f"{rid}: missing valve.{key}")
        for i, line in enumerate(row.get("bom", []), start=1):
            for key in ("item", "part_no", "description", "material", "qty"):
                if key not in line:
                    errors.append(f"{rid}: BOM line {i} missing {key}")
        if not isinstance(row.get("has_section_view"), bool):
            errors.append(f"{rid}: has_section_view must be bool")
        if not isinstance(row.get("has_bom"), bool):
            errors.append(f"{rid}: has_bom must be bool")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/real-eval/v1/labels.jsonl"),
    )
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args()
    errors = validate(LABELS, args.root)
    if errors:
        print("validation errors:")
        for error in errors:
            print(f"  {error}")
        raise SystemExit(1)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        for row in LABELS:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {args.out} rows={len(LABELS)}")


if __name__ == "__main__":
    main()
