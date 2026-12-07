"""Read-only table loading with provenance; no macros or formulas are executed."""

import hashlib
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from docx import Document
from openpyxl import load_workbook


@dataclass
class SourceTable:
    frame: pd.DataFrame
    name: str
    sha256: str
    location: str = "CSV records"

    def evidence(self, positions=None, columns=None):
        # Data rows are 1-based, excluding the header; they are not physical CSV line numbers.
        positions = list(range(len(self.frame))) if positions is None else list(positions)
        return {
            "source": self.name,
            "sha256": self.sha256,
            "location": self.location,
            "data_rows": [int(p) + 1 for p in positions],
            "columns": list(columns or self.frame.columns),
        }


def source_from_frame(frame, name="in-memory"):
    frame = pd.DataFrame(frame).reset_index(drop=True).copy()
    _validate_headers(frame)
    payload = frame.to_csv(index=False).encode("utf-8")
    return SourceTable(frame, name, hashlib.sha256(payload).hexdigest(), "in-memory canonical CSV")


def _validate_headers(frame):
    if not len(frame.columns) or frame.columns.duplicated().any():
        raise ValueError("Table must have unique column headers")
    if any(not isinstance(c, str) or not c.strip() for c in frame.columns):
        raise ValueError("Every column needs a nonempty text header")


def load_table(source, *, sheet=None, table_index=0):
    """CSV, XLSX or a simple DOCX table. Header is the first row.

    XLSX formula cells are rejected: cached values could be stale. DOCX merged,
    nested or ragged tables are rejected rather than guessing cell alignment.
    """
    if isinstance(source, (str, Path)):
        path = Path(source)
        raw, name = path.read_bytes(), path.name
    else:
        name = Path(source.name).name
        raw = source.getvalue() if hasattr(source, "getvalue") else source.read()
    if len(raw) > 20_000_000:
        raise ValueError("Input exceeds 20 MB; use a smaller extract")
    suffix = Path(name).suffix.lower()
    if suffix in {".xlsx", ".docx"}:
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if (
                    len(archive.infolist()) > 10_000
                    or sum(i.file_size for i in archive.infolist()) > 100_000_000
                ):
                    raise ValueError("Office archive exceeds expanded size/entry limits")
        except zipfile.BadZipFile:
            raise ValueError("Invalid Office file archive") from None
    if suffix == ".csv":
        import csv

        records = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        if not records:
            raise ValueError("CSV is empty")
        if any(len(row) != len(records[0]) for row in records):
            raise ValueError("CSV records have inconsistent column counts")
        frame = pd.DataFrame(records[1:], columns=records[0]).replace("", pd.NA)
        location = "CSV records"
    elif suffix == ".xlsx":
        workbook = load_workbook(io.BytesIO(raw), data_only=False, read_only=False)
        try:
            if sheet is not None and sheet not in workbook.sheetnames:
                raise ValueError(f"Unknown worksheet: {sheet}")
            ws = workbook[sheet] if sheet else workbook.worksheets[0]
            if ws.merged_cells.ranges:
                raise ValueError("Merged XLSX cells are unsupported; export a flat table")
            rows = list(ws.iter_rows())
            if any(c.data_type == "f" for row in rows for c in row):
                raise ValueError("Formula cells are unsupported; export verified values explicitly")
            values = [[c.value for c in row] for row in rows]
            if not values:
                raise ValueError("Worksheet is empty")
            frame = pd.DataFrame(values[1:], columns=values[0])
            location = f"XLSX worksheet {ws.title}; header row 1"
        finally:
            workbook.close()
    elif suffix == ".docx":
        doc = Document(io.BytesIO(raw))
        if (
            isinstance(table_index, bool)
            or not isinstance(table_index, int)
            or not 0 <= table_index < len(doc.tables)
        ):
            raise ValueError("Select an existing zero-based DOCX table index")
        table = doc.tables[table_index]
        if table._tbl.xpath(".//w:gridSpan | .//w:vMerge"):
            raise ValueError("Merged DOCX cells are unsupported; export a flat table")
        if any(c.tables for row in table.rows for c in row.cells):
            raise ValueError("Nested DOCX tables are unsupported")
        values = [[c.text.strip() for c in row.cells] for row in table.rows]
        if not values or any(len(row) != len(values[0]) for row in values):
            raise ValueError("Empty or ragged DOCX table")
        frame = pd.DataFrame(values[1:], columns=values[0]).replace("", pd.NA)
        location = f"DOCX table {table_index + 1}; first row is header"
    else:
        raise ValueError("Supported inputs: CSV, XLSX and DOCX tables")
    _validate_headers(frame)
    if frame.empty:
        raise ValueError("Table has no data rows")
    return SourceTable(
        frame.reset_index(drop=True), name, hashlib.sha256(raw).hexdigest(), location
    )
