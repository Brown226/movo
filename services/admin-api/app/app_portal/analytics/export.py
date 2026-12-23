"""Bounded XLSX export for app-portal analytics using literal text cells."""
from __future__ import annotations

import io
import re
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

MIME_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"

LABELS_ZH = [
    "应用名称", "所属分类", "状态", "打开方式", "打开次数", "使用人数",
    "人均次数", "平均有效时长(秒)", "占比(%)", "环比(%)", "最后使用时间",
]
LABELS_EN = [
    "App Name", "Category", "Status", "Open Mode", "Opens", "Users",
    "Avg Opens", "Avg Duration (s)", "Share (%)", "Change (%)", "Last Used At",
]
STATUS_LABELS = {
    "zh": {"active": "启用", "disabled": "停用", "deleted": "已删除"},
    "en": {"active": "Active", "disabled": "Disabled", "deleted": "Deleted"},
}
MODE_LABELS = {
    "zh": {"iframe": "内嵌", "window": "新窗口"},
    "en": {"iframe": "Embedded", "window": "New Window"},
}


def _text(value) -> str:
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", str("" if value is None else value))
    return escape(text[:32767])


def _col_name(index: int) -> str:
    name = ""
    n = index + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        name = chr(65 + rem) + name
    return name


def workbook_bytes(items: list[dict], language: str | None = None) -> bytes:
    lang = "en" if (language or "").lower().startswith("en") else "zh"
    headers = LABELS_EN if lang == "en" else LABELS_ZH
    rows: list[list] = [headers]
    for item in items:
        change = item.get("changePct")
        rows.append([
            item.get("name", ""),
            item.get("categoryName", ""),
            STATUS_LABELS[lang].get(str(item.get("status")), str(item.get("status"))),
            MODE_LABELS[lang].get(str(item.get("openMode")), str(item.get("openMode"))),
            item.get("opens", 0),
            item.get("users", 0),
            item.get("avgOpensPerUser", 0),
            item.get("avgDurationSeconds", 0),
            item.get("sharePct", 0),
            "—" if change is None else change,
            item.get("lastUsedAt", ""),
        ])

    sheet_rows = []
    for number, values in enumerate(rows, 1):
        cells = "".join(
            f'<c r="{_col_name(col)}{number}" t="inlineStr"><is><t xml:space="preserve">{_text(value)}</t></is></c>'
            for col, value in enumerate(values)
        )
        sheet_rows.append(f'<row r="{number}">{cells}</row>')
    sheet = (
        f'<worksheet xmlns="{NS}">'
        f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" state="frozen"/></sheetView></sheetViews>'
        f'<cols><col min="1" max="11" width="18" customWidth="1"/></cols>'
        f'<sheetData>{"".join(sheet_rows)}</sheetData>'
        f'<autoFilter ref="A1:K{len(rows)}"/></worksheet>'
    )
    output = io.BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            "</Types>",
        )
        archive.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>",
        )
        archive.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{NS}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets><sheet name="AppAnalytics" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            "</Relationships>",
        )
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
    return output.getvalue()
