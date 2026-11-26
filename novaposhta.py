"""Клієнт API Нової Пошти + демо-довідник (mock) без ключа.

Реальні виклики використовують лише читаючі методи (getCities, getWarehouses,
getDocumentPrice) — вони НЕ створюють документів. Створення ТТН (save)
винесено окремо і за замовчуванням вимкнене.
"""
from __future__ import annotations
import aiohttp

API_URL = "https://api.novaposhta.ua/v2.0/json/"


class NovaPoshtaError(RuntimeError):
    pass


class NovaPoshta:
    """Живий клієнт. Потрібен API-ключ (безкоштовно в кабінеті НП)."""

    def __init__(self, api_key: str):
        self.api_key = api_key

    async def _call(self, model: str, method: str, props: dict) -> list:
        payload = {
            "apiKey": self.api_key,
            "modelName": model,
            "calledMethod": method,
            "methodProperties": props,
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(API_URL, json=payload, timeout=20) as r:
                data = await r.json()
        if not data.get("success"):
            raise NovaPoshtaError("; ".join(data.get("errors") or ["unknown error"]))
        return data.get("data", [])

    async def resolve_city(self, name: str) -> dict | None:
        data = await self._call("Address", "getCities", {"FindByString": name})
        if not data:
            return None
        c = data[0]
        return {"ref": c["Ref"], "present": c["Description"]}

    async def resolve_warehouse(self, city_ref: str, number: str) -> dict | None:
        data = await self._call(
            "Address", "getWarehouses",
            {"CityRef": city_ref, "FindByString": str(number)},
        )
        exact = [w for w in data if str(w.get("Number")) == str(number)]
        w = (exact or data or [None])[0]
        if not w:
            return None
        return {"ref": w["Ref"], "number": w["Number"], "description": w["Description"]}

    async def get_price(self, sender_city_ref: str, recipient_city_ref: str,
                        weight: float, cost: float) -> dict | None:
        data = await self._call(
            "InternetDocument", "getDocumentPrice",
            {
                "CitySender": sender_city_ref,
                "CityRecipient": recipient_city_ref,
                "Weight": str(weight or 1),
                "ServiceType": "WarehouseWarehouse",
                "Cost": str(int(cost or 300)),
                "CargoType": "Cargo",
                "SeatsAmount": "1",
            },
        )
        return data[0] if data else None


# ------- демо-довідник (працює без ключа, лише для показу) -------
_MOCK = {
    "київ": {"ref": "db5c88e0-391c-11dd-90d9-001a92567626", "present": "Київ",
             "wh": {"1": "Відділення №1: вул. Пирогівський шлях, 135",
                    "2": "Відділення №2: вул. Богатирська, 11",
                    "23": "Відділення №23: вул. Здолбунівська, 7-Д"}},
    "львів": {"ref": "db5c88f0-391c-11dd-90d9-001a92567626", "present": "Львів",
              "wh": {"1": "Відділення №1: вул. Городоцька, 359",
                     "5": "Відділення №5: вул. Шевченка, 60"}},
    "одеса": {"ref": "db5c8892-391c-11dd-90d9-001a92567626", "present": "Одеса",
              "wh": {"1": "Відділення №1: вул. Отамана Головатого, 129",
                     "3": "Відділення №3: вул. Академіка Корольова, 23"}},
}


class MockNovaPoshta:
    """Локальний довідник без мережі — щоб демо працювало без API-ключа."""
    mock = True

    async def resolve_city(self, name: str) -> dict | None:
        c = _MOCK.get(name.strip().lower())
        return {"ref": c["ref"], "present": c["present"]} if c else None

    async def resolve_warehouse(self, city_ref: str, number: str) -> dict | None:
        for c in _MOCK.values():
            if c["ref"] == city_ref:
                desc = c["wh"].get(str(number))
                if desc:
                    return {"ref": f"mock-wh-{number}", "number": str(number),
                            "description": desc}
        return None

    async def get_price(self, *a, **k) -> dict | None:
        return None


def make_client(api_key: str | None):
    return NovaPoshta(api_key) if api_key else MockNovaPoshta()
