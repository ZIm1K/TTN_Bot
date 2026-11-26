"""Реєстр створених ТТН + експорт в Excel.

У демо зберігаємо в пам'яті. У проді — SQLite/Postgres (структура та сама).
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment


@dataclass
class RegistryRow:
    ttn: str
    full_name: str
    city: str
    warehouse: str
    phone: str
    weight: float | None
    declared_value: float | None
    created_at: str


class Registry:
    def __init__(self):
        self._rows: list[RegistryRow] = []

    def add(self, ttn: str, parcel, city: str, warehouse: str) -> None:
        self._rows.append(RegistryRow(
            ttn=ttn,
            full_name=parcel.full_name or "",
            city=city,
            warehouse=str(warehouse),
            phone=parcel.phone or "",
            weight=parcel.weight,
            declared_value=parcel.declared_value,
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        ))

    def count(self) -> int:
        return len(self._rows)

    def clear(self) -> None:
        self._rows.clear()

    def to_xlsx(self) -> BytesIO:
        wb = Workbook()
        ws = wb.active
        ws.title = "Реєстр ТТН"
        headers = ["№", "ТТН", "Отримувач", "Місто", "Відділення",
                   "Телефон", "Вага, кг", "Оцін. вартість", "Створено"]
        ws.append(headers)
        head_fill = PatternFill("solid", fgColor="1F6F43")
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = head_fill
            cell.alignment = Alignment(horizontal="center")
        for i, r in enumerate(self._rows, 1):
            ws.append([i, r.ttn, r.full_name, r.city, r.warehouse,
                       r.phone, r.weight, r.declared_value, r.created_at])
        widths = [5, 18, 24, 16, 30, 15, 9, 14, 16]
        for col, w in enumerate(widths, 1):
            ws.column_dimensions[ws.cell(row=1, column=col).column_letter].width = w
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf
