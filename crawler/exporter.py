"""
Excel/CSV export — unified export logic for all crawler scripts.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Sequence

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from .constants import EXCEL_HEADERS, EXCEL_COL_WIDTHS
from .models import SellerInfo


def _deduplicate(results: Sequence[dict | SellerInfo]) -> list[dict]:
    """Deduplicate results by seller_id, preserving order."""
    seen: dict[str, dict] = {}
    for r in results:
        d = r.to_dict() if isinstance(r, SellerInfo) else r
        sid = d.get("seller_id", "")
        if sid not in seen:
            seen[sid] = d
    return list(seen.values())


def export_to_excel(results: Sequence[dict | SellerInfo], out_path: Path | str) -> Path:
    """
    Export results to a styled Excel file.

    Args:
        results: list of SellerInfo objects or dicts
        out_path: output file path

    Returns:
        Path to the written file.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    deduped = _deduplicate(results)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "+86中国卖家"

    # Header styling
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11, name="微软雅黑")

    ws.append(EXCEL_HEADERS)
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # Data rows
    for idx, r in enumerate(deduped, 1):
        ws.append([
            idx,
            r.get("store_name", ""),
            r.get("company", ""),
            r.get("person", ""),
            r.get("phone", ""),
            r.get("address", ""),
            r.get("keyword", "") or "其他",
        ])

    # Column widths
    for i, w in enumerate(EXCEL_COL_WIDTHS, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w

    # Data row styling
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.font = Font(name="微软雅黑", size=10)

    wb.save(out_path)
    return out_path


def create_excel_bytes(results: Sequence[dict | SellerInfo]) -> io.BytesIO:
    """
    Create an Excel file in memory (for Streamlit download button).

    Returns:
        BytesIO buffer positioned at 0, ready for st.download_button.
    """
    deduped = _deduplicate(results)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "+86中国卖家"

    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11, name="微软雅黑")

    ws.append(EXCEL_HEADERS)
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for idx, r in enumerate(deduped, 1):
        ws.append([
            idx,
            r.get("store_name", ""),
            r.get("company", ""),
            r.get("person", ""),
            r.get("phone", ""),
            r.get("address", ""),
            r.get("keyword", "") or "其他",
        ])

    for i, w in enumerate(EXCEL_COL_WIDTHS, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w

    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.font = Font(name="微软雅黑", size=10)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def export_to_csv(results: Sequence[dict | SellerInfo], out_path: Path | str) -> Path:
    """Export results to CSV (UTF-8 BOM for Excel compatibility)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    deduped = _deduplicate(results)

    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(EXCEL_HEADERS)
        for idx, r in enumerate(deduped, 1):
            w.writerow([
                idx,
                r.get("store_name", ""),
                r.get("company", ""),
                r.get("person", ""),
                r.get("phone", ""),
                r.get("address", ""),
                r.get("keyword", "") or "其他",
            ])

    return out_path
