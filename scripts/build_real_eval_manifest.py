"""Build a provenance manifest for downloaded real evaluation PDFs.

The PDFs are third-party vendor samples. They are kept out of git and used
for internal evaluation only; this script records where each file came from,
its hash, size, page count, and the license note shown on the source page.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

SOURCE_PAGE = "https://flowvalvetech.com/resources/"
SOURCE_BASE = "https://flowvalvetech.com/assets/drawings/"
LICENSE_NOTE = (
    "© 2026 YINKE VALVE; page labels the file 'Website sample · Not for fabrication'; "
    "no reuse or training license stated. Internal evaluation only; do not redistribute."
)

FEVISA_SOURCE_PAGE = "https://valvulasfevisa.com/resources.html"
FEVISA_LICENSE_NOTE = (
    "© 2026 Valvulas Fevisa S.A.U.; page states no license, usage terms, or reuse "
    "permission. Internal evaluation only; do not redistribute or train on it."
)

# Page claims come from the YINKE resource page; they are not a substitute for
# opening the PDF. has_bom_claim is only true where the page explicitly says BOM.
DOCS = {
    "api-602-forged-steel-gate-valve-ga-drawing": {
        "valve_type": "gate",
        "product": "API 602 forged steel gate valve",
        "page_claim": "section view, dimensions, material schedule, layout",
        "has_section_view_claim": "yes",
        "has_bom_claim": "unknown",
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "YKV-GA-800-02-SW-F91-00",
        "notes": "visually checked 2026-12-10: section view, BOM 16 lines, callouts 1-16; website sample not for fabrication",
    },
    "api-602-forged-steel-globe-valve-ga-drawing": {
        "valve_type": "globe",
        "product": "API 602 forged steel globe valve",
        "page_claim": "section view, dimensions, material schedule, layout",
        "has_section_view_claim": "yes",
        "has_bom_claim": "unknown",
    },
    "api-600-swing-check-valve-ga-drawing": {
        "valve_type": "check",
        "product": "API 600 swing check valve",
        "page_claim": "sectional view, dimensions, material schedule",
        "has_section_view_claim": "yes",
        "has_bom_claim": "unknown",
    },
    "api-600-bolted-bonnet-gate-valve-ga-drawing": {
        "valve_type": "gate",
        "product": "API 600 bolted bonnet gate valve",
        "page_claim": "section view, dimension table",
        "has_section_view_claim": "yes",
        "has_bom_claim": "unknown",
    },
    "api-599-lubricated-plug-valve-ga-drawing": {
        "valve_type": "plug",
        "product": "API 599 lubricated plug valve",
        "page_claim": "section view, dimensions, material schedule",
        "has_section_view_claim": "yes",
        "has_bom_claim": "unknown",
    },
    "api-600-bolted-bonnet-globe-valve-ga-drawing": {
        "valve_type": "globe",
        "product": "API 600 bolted bonnet globe valve",
        "page_claim": "section view, dimension schedule",
        "has_section_view_claim": "yes",
        "has_bom_claim": "unknown",
    },
    "api-602-piston-check-valve-ga-drawing": {
        "valve_type": "check",
        "product": "API 602 forged steel piston check valve",
        "page_claim": "section view, dimensions, material schedule",
        "has_section_view_claim": "yes",
        "has_bom_claim": "unknown",
    },
    "api-594-dual-plate-wafer-check-valve-ga-drawing": {
        "valve_type": "check",
        "product": "API 594 dual plate wafer check valve",
        "page_claim": "section view, dimensional data",
        "has_section_view_claim": "yes",
        "has_bom_claim": "unknown",
    },
    "api-6d-trunnion-mounted-ball-valve-ga-drawing": {
        "valve_type": "ball",
        "product": "API 6D trunnion mounted ball valve",
        "page_claim": "sectional view, dimensions, bill of materials",
        "has_section_view_claim": "yes",
        "has_bom_claim": "yes",
    },
    "floating-ball-valve-ga-drawing": {
        "valve_type": "ball",
        "product": "floating ball valve",
        "page_claim": "section view, dimensions, material schedule",
        "has_section_view_claim": "yes",
        "has_bom_claim": "unknown",
    },
}

FIELDS = [
    "file",
    "source",
    "source_page",
    "source_url",
    "valve_type",
    "product",
    "page_claim",
    "has_section_view_claim",
    "has_bom_claim",
    "content_checked",
    "has_section_view_observed",
    "has_bom_observed",
    "has_part_numbers_observed",
    "drawing_no",
    "sha256",
    "bytes",
    "pages",
    "text_layer_chars",
    "page_size",
    "pdf_version",
    "downloaded_at",
    "license_note",
    "use_scope",
    "notes",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pdf_info(path: Path) -> dict[str, str]:
    try:
        proc = subprocess.run(
            ["pdfinfo", str(path)],
            capture_output=True,
            check=False,
            timeout=30,
        )
        out = proc.stdout.decode("utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return {}
    info: dict[str, str] = {}
    for key in ("Pages", "Page size", "PDF version"):
        m = re.search(rf"^{re.escape(key)}:\s*(.+)$", out, re.MULTILINE)
        if m:
            info[key] = m.group(1).strip()
    return info


def pdf_text(path: Path) -> str:
    try:
        proc = subprocess.run(
            ["pdftotext", "-f", "1", "-l", "1", "-layout", str(path), "-"],
            capture_output=True,
            check=False,
            timeout=30,
        )
        return proc.stdout.decode("utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return ""


def detect_content(text: str) -> dict[str, str]:
    text = text or ""
    upper = text.upper()
    checked = "text-layer" if len(text.strip()) >= 50 else "no"
    section = "yes" if ("SECTION VIEW" in upper or "SECTIONAL VIEW" in upper) else "unknown"
    bom = "yes" if (
        "MATERIAL LIST" in upper
        or "BILL OF MATERIAL" in upper
        or ("PART NAME" in upper and "QTY" in upper)
    ) else "unknown"
    parts = "yes" if ("PART NAME" in upper and "QTY" in upper) else "unknown"
    m = re.search(r"DRAWING\s*NO\.?\s*([A-Z0-9][A-Z0-9-]{3,})", text, re.IGNORECASE)
    return {
        "content_checked": checked,
        "has_section_view_observed": section,
        "has_bom_observed": bom,
        "has_part_numbers_observed": parts,
        "drawing_no": m.group(1).strip() if m else "",
    }


FEVISA_OBSERVED = {
    "7f64be7575-cast-gate-valve-150cls-wcb-2inc-to-24inc-rf": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 10 lines, callouts 1-10; class 150 gate valve; no drawing number visible",
    },
    "9ac9df4d5c-cast-gate-valve-300cls-wcb-2inc-to-24inc-rf": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 10 lines; class 300, 2-24 in; no drawing number",
    },
    "32902a08fd-cast-gate-valve-600cls-wcb-2inc-to-14inc-rf": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 10 lines; class 600, 2-14 in; no drawing number",
    },
    "ca3bf3e6be-cast-gate-valve-1500cls-wcb-3inc-to-5inc-rtj": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 20 lines, RTJ details D3/E/F; class 1500, 3-5 in; no drawing number",
    },
    "0fda5543b5-cast-gate-valve-300cls-wcb-26inc-to-30inc-rf": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 19 lines, gear operator; class 300, 26-30 in; no drawing number",
    },
    "3ee8f38975-cast-gate-valve-600cls-wcb-16inc-to-28inc-rf": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 19 lines, gear operator; class 600, 16-28 in; no drawing number",
    },
    "6e43b95e2b-forged-gate-valve-800cls-a105-0-5inc-to-2inc-fnpt": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 18 lines; forged A105 800 LB, FNPT, 1/2-2 in; no drawing number",
    },
    "8fed69d77f-cast-gate-valve-1500cls-wcb-6inc-to-16inc-rtj": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 21 lines, RTJ details, gear operator; title says 6~12 in but table lists NPS 6-16; no drawing number",
    },
    "9407b00e95-forged-gate-valve-800cls-a105-0-5inc-to-2inc-sw": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 18 lines; forged A105 800 LB, SW, 1/2-2 in; no drawing number",
    },
    "e820dbf8b6-cast-gate-valve-900cls-wcb-4inc-to-6inc-rtj": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 20 lines, RTJ details; class 900, 4-6 in; no drawing number",
    },
    "169ec2625b-cast-globe-valve-300cls-wcb-2inc-to-12inc-rf": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 10 lines; globe, class 300, 2-12 in, handwheel; no drawing number",
    },
    "005dad2f7d-globe-1500lb-3in-to-5in-wcb-trim8-rtj-hw": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 21 lines, RTJ details; globe, class 1500, 3-5 in, handwheel; no drawing number",
    },
    "3411110638-globe-150lb-14in-16in-wcb-trim8-rf-gear": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 21 lines; globe, class 150, 14-16 in, gear operator; no drawing number",
    },
    "4523d9ed8a-forged-globe-valve-800cls-a105-0-5inc-to-2inc-fnpt": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 17 lines; forged globe, 800 LB, FNPT, 1/2-2 in; no drawing number",
    },
    "19fe2ce61e-check-600lb-2in-to-12in-wcb-trim8-rf": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 9 lines; swing check, class 600, 2-12 in; no drawing number",
    },
    "07586cad76-check-1500lb-2in-to-5in-wcb-trim8-rtj": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 11 lines, RTJ details; swing check, class 1500, 2-5 in; no drawing number",
    },
    "2efd32a1a4-forged-piston-check-valve-800cls-a105-0-5inc-to-2inc-fnpt": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 7 lines; forged piston check, 800 LB, FNPT, 1/2-2 in; no drawing number",
    },
    "3b1b40a7e2-trunnion-ball-valve-600lb-2in-wcb-ss316-rf-lever": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 17 lines; 2 in trunnion ball, class 600, lever; no drawing number",
    },
    "00e0873e07-fbv-150lb-0-5in-to-3in-wcb-ss316-rf-lever": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 15 lines; floating ball, class 150, 1/2-3 in, lever; no drawing number",
    },
    "6a582df80f-forged-floating-ball-valve-1500cls-a105-0-5in-to-1-5inc-rtj": {
        "content_checked": "yes",
        "has_section_view_observed": "yes",
        "has_bom_observed": "yes",
        "has_part_numbers_observed": "yes",
        "drawing_no": "",
        "notes": "visually checked 2026-12-10: section view, BOM 14 lines; forged floating ball, class 1500, RTJ, 1/2-1.5 in, lever; no drawing number",
    },
}


def label_observations(path: Path) -> dict[str, dict[str, str]]:
    """Derive visual-check fields from the human label ledger."""
    if not path.exists():
        return {}
    out: dict[str, dict[str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        stem = row.get("source_doc_id") or Path(row.get("source_pdf", "")).stem
        if not stem:
            continue
        gt = row.get("gt", {})
        notes = "; ".join(gt.get("notes", []))
        checked_at = row.get("labeled_at", "unknown")
        out[stem] = {
            "content_checked": "yes",
            "has_section_view_observed": "yes" if row.get("has_section_view") else "no",
            "has_bom_observed": "yes" if row.get("has_bom") else "no",
            "has_part_numbers_observed": "yes" if row.get("has_bom") else "unknown",
            "drawing_no": gt.get("drawing_no", ""),
            "notes": (
                f"visually checked {checked_at}: {notes}"
                if notes
                else f"visually checked {checked_at}"
            ),
        }
    return out


def fevisa_meta(stem: str) -> dict[str, str]:
    s = stem.lower()
    if "gate" in s:
        valve_type = "gate"
    elif "globe" in s:
        valve_type = "globe"
    elif "check" in s:
        valve_type = "check"
    elif "ball" in s or "-fbv-" in s:
        valve_type = "ball"
    else:
        valve_type = "unknown"
    product = re.sub(r"^[0-9a-f]{10}-", "", stem).replace("-", " ")
    return {
        "valve_type": valve_type,
        "product": product,
        "page_claim": "not stated on page",
        "has_section_view_claim": "unknown",
        "has_bom_claim": "unknown",
    }


def read_url_map(list_path: Path) -> dict[str, str]:
    if not list_path.exists():
        return {}
    return {
        line.rsplit("/", 1)[-1]: line
        for line in list_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }


def build(
    raw_dir: Path,
    out_csv: Path,
    fevisa_dir: Path,
    fevisa_list: Path,
    labels_path: Path,
) -> list[str]:
    missing: list[str] = []
    rows: list[dict[str, str]] = []
    label_obs = label_observations(labels_path)
    for stem, doc_meta in DOCS.items():
        path = raw_dir / f"{stem}.pdf"
        if not path.exists():
            missing.append(str(path))
            continue
        meta = {**doc_meta, **label_obs.get(stem, {})}
        info = pdf_info(path)
        stat = path.stat()
        text = pdf_text(path)
        auto = detect_content(text)
        rows.append(
            {
                "file": str(path.as_posix()),
                "source": "YINKE",
                "source_page": SOURCE_PAGE,
                "source_url": SOURCE_BASE + path.name,
                "valve_type": meta["valve_type"],
                "product": meta["product"],
                "page_claim": meta["page_claim"],
                "has_section_view_claim": meta["has_section_view_claim"],
                "has_bom_claim": meta["has_bom_claim"],
                "content_checked": meta.get("content_checked") or auto["content_checked"],
                "has_section_view_observed": meta.get(
                    "has_section_view_observed"
                ) or auto["has_section_view_observed"],
                "has_bom_observed": meta.get("has_bom_observed")
                or auto["has_bom_observed"],
                "has_part_numbers_observed": meta.get(
                    "has_part_numbers_observed"
                ) or auto["has_part_numbers_observed"],
                "drawing_no": meta.get("drawing_no") or auto["drawing_no"],
                "sha256": sha256_file(path),
                "bytes": str(stat.st_size),
                "pages": info.get("Pages", "unknown"),
                "text_layer_chars": str(len(text.strip())),
                "page_size": info.get("Page size", "unknown"),
                "pdf_version": info.get("PDF version", "unknown"),
                "downloaded_at": datetime.fromtimestamp(
                    stat.st_mtime, tz=timezone.utc
                ).astimezone().isoformat(timespec="seconds"),
                "license_note": LICENSE_NOTE,
                "use_scope": "real-eval-only",
                "notes": meta.get("notes")
                or (
                    "text layer auto-checked; verify sample visually"
                    if auto["content_checked"] == "text-layer"
                    else "no text layer; visual check needed"
                ),
            }
        )
    url_map = read_url_map(fevisa_list)
    for path in sorted(fevisa_dir.glob("*.pdf")):
        info = pdf_info(path)
        stat = path.stat()
        text = pdf_text(path)
        auto = detect_content(text)
        meta = {
            **fevisa_meta(path.stem),
            **label_obs.get(path.stem, {}),
            **FEVISA_OBSERVED.get(path.stem, {}),
        }
        rows.append(
            {
                "file": str(path.as_posix()),
                "source": "FEVISA",
                "source_page": FEVISA_SOURCE_PAGE,
                "source_url": url_map.get(path.name, ""),
                "valve_type": meta["valve_type"],
                "product": meta["product"],
                "page_claim": meta["page_claim"],
                "has_section_view_claim": meta["has_section_view_claim"],
                "has_bom_claim": meta["has_bom_claim"],
                "content_checked": meta.get("content_checked")
                or auto["content_checked"],
                "has_section_view_observed": meta.get(
                    "has_section_view_observed"
                ) or auto["has_section_view_observed"],
                "has_bom_observed": meta.get("has_bom_observed")
                or auto["has_bom_observed"],
                "has_part_numbers_observed": meta.get(
                    "has_part_numbers_observed"
                ) or auto["has_part_numbers_observed"],
                "drawing_no": meta.get("drawing_no") or auto["drawing_no"],
                "sha256": sha256_file(path),
                "bytes": str(stat.st_size),
                "pages": info.get("Pages", "unknown"),
                "text_layer_chars": str(len(text.strip())),
                "page_size": info.get("Page size", "unknown"),
                "pdf_version": info.get("PDF version", "unknown"),
                "downloaded_at": datetime.fromtimestamp(
                    stat.st_mtime, tz=timezone.utc
                ).astimezone().isoformat(timespec="seconds"),
                "license_note": FEVISA_LICENSE_NOTE,
                "use_scope": "real-eval-only",
                "notes": meta.get("notes")
                or (
                    "text layer auto-checked; verify sample visually"
                    if auto["content_checked"] == "text-layer"
                    else "no text layer; page does not describe content; visual check needed"
                ),
            }
        )
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return missing


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("data/real-eval/v1/raw/yinke"),
    )
    parser.add_argument(
        "--fevisa-dir",
        type=Path,
        default=Path("data/real-eval/v1/raw/fevisa"),
    )
    parser.add_argument(
        "--fevisa-list",
        type=Path,
        default=Path("data/real-eval/v1/raw/_source/fevisa-drawings-clean.txt"),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/real-eval/v1/manifest.csv"),
    )
    parser.add_argument(
        "--labels",
        type=Path,
        default=Path("data/real-eval/v1/labels.jsonl"),
    )
    args = parser.parse_args()
    missing = build(
        args.raw_dir, args.out, args.fevisa_dir, args.fevisa_list, args.labels
    )
    print(f"wrote {args.out}")
    if missing:
        print("missing:")
        for path in missing:
            print(f"  {path}")


if __name__ == "__main__":
    main()
