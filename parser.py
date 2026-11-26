"""Парсер вхідного повідомлення клієнта у структуровані поля.

Формат (приблизний, поля можуть бути в різному порядку):
    Шевченко Тарас
    Київ 23
    0501234567
    2000 ( оціночна вартість)
    10кг (об'єм)
"""
from __future__ import annotations
import re
from dataclasses import dataclass, asdict

PHONE_RE = re.compile(r"(?:\+?38)?0\d{9}")
WEIGHT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*кг", re.IGNORECASE)
# рядок "Місто № відділення": слова (укр.) + число в кінці
CITY_WH_RE = re.compile(r"^([А-ЯІЇЄҐа-яіїєґ'’\-\s]+?)\s+(\d{1,5})\s*$")
NAME_RE = re.compile(r"^[А-ЯІЇЄҐ][а-яіїєґ'’\-]+(?:\s+[А-ЯІЇЄҐ][а-яіїєґ'’\-]+){1,2}\s*$")


@dataclass
class ParcelInput:
    full_name: str | None = None
    city: str | None = None
    warehouse: str | None = None
    phone: str | None = None
    declared_value: float | None = None
    weight: float | None = None

    def is_complete(self) -> bool:
        return all([self.full_name, self.city, self.warehouse, self.phone])

    def missing(self) -> list[str]:
        labels = {
            "full_name": "ПІБ отримувача",
            "city": "місто",
            "warehouse": "№ відділення",
            "phone": "телефон",
        }
        return [labels[k] for k in labels if not getattr(self, k)]

    def as_dict(self) -> dict:
        return asdict(self)


def normalize_phone(raw: str) -> str:
    """0501234567 / +380501234567 -> 380501234567 (формат API НП)."""
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("380"):
        return digits
    if digits.startswith("0"):
        return "38" + digits
    return digits


def parse(text: str) -> ParcelInput:
    p = ParcelInput()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    for ln in lines:
        # телефон
        if p.phone is None:
            m = PHONE_RE.search(ln)
            if m:
                p.phone = normalize_phone(m.group(0))
                continue
        # вага
        if p.weight is None:
            m = WEIGHT_RE.search(ln)
            if m:
                p.weight = float(m.group(1).replace(",", "."))
                continue
        # місто + відділення
        if p.city is None:
            m = CITY_WH_RE.match(ln)
            if m and not WEIGHT_RE.search(ln):
                p.city = m.group(1).strip()
                p.warehouse = m.group(2)
                continue
        # ПІБ
        if p.full_name is None and NAME_RE.match(ln) and not PHONE_RE.search(ln):
            p.full_name = ln
            continue

    # оціночна вартість: рядок зі словом "вартіст" або самотнє число,
    # яке не є телефоном/вагою/відділенням
    for ln in lines:
        if p.declared_value is not None:
            break
        low = ln.lower()
        if "вартіст" in low or "оцін" in low:
            m = re.search(r"\d+(?:[.,]\d+)?", ln)
            if m:
                p.declared_value = float(m.group(0).replace(",", "."))
                break
    if p.declared_value is None:
        for ln in lines:
            if PHONE_RE.search(ln) or WEIGHT_RE.search(ln):
                continue
            if p.warehouse and ln.strip() == p.warehouse:
                continue
            m = re.fullmatch(r"\d+(?:[.,]\d+)?", ln.strip())
            if m:
                p.declared_value = float(m.group(0).replace(",", "."))
                break

    return p


if __name__ == "__main__":
    sample = """Шевченко Тарас
Київ 23
0501234567
2000 ( оціночна вартість)
10кг (об'єм)"""
    res = parse(sample)
    print("Розпарсено:")
    for k, v in res.as_dict().items():
        print(f"  {k:14}: {v}")
    print("Повний набір даних:", res.is_complete())
