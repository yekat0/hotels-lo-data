"""
Источник: https://tourism.fsa.gov.ru/ru/resorts/showcase/hotels
  /api/v1/resorts/hotels/showcase      - список объектов (фильтр: регион 47, статус «Действует»)
  /api/v1/resorts/hotels/{id}/drawer   - номерной фонд: число номеров и мест по категориям
  /api/v1/resorts/hotels/{id}/main     - карточка: сайт, координаты, сезонность
"""
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

BASE = "https://tourism.fsa.gov.ru/api/v1/resorts"
REGION_ID = 47          # Ленинградская область
STATUS_ACTIVE = 6       # «Действует»
HEADERS = {"User-Agent": "Mozilla/5.0 (study project)"}

# Муниципальный район определяется по вхождению населённого пункта или района в адрес
DISTRICTS = [
    ("Бокситогорск", "Бокситогорский"), ("Пикал", "Бокситогорский"), ("Волосов", "Волосовский"),
    ("Волхов", "Волховский"), ("Сясьстрой", "Волховский"), ("Новая Ладога", "Волховский"),
    ("Всеволож", "Всеволожский"), ("Мурино", "Всеволожский"), ("Кудрово", "Всеволожский"),
    ("Сертолово", "Всеволожский"), ("Токсово", "Всеволожский"), ("Выборг", "Выборгский"),
    ("Светогорск", "Выборгский"), ("Каменногорск", "Выборгский"), ("Высоцк", "Выборгский"),
    ("Приморск", "Выборгский"), ("Рощино", "Выборгский"), ("Гатчин", "Гатчинский"),
    ("Коммунар", "Гатчинский"), ("Вырица", "Гатчинский"), ("Кингисепп", "Кингисеппский"),
    ("Ивангород", "Кингисеппский"), ("Кириш", "Киришский"), ("Будогощь", "Киришский"),
    ("Кировск", "Кировский"), ("Шлиссельбург", "Кировский"), ("Отрадное", "Кировский"),
    ("Лодейно", "Лодейнопольский"), ("Ломоносов", "Ломоносовский"), ("Лужск", "Лужский"),
    ("г. Луга", "Лужский"), ("Подпорож", "Подпорожский"), ("Приозерск", "Приозерский"),
    ("Сланц", "Сланцевский"), ("Сосновоборск", "Сосновоборский"), ("Сосновый Бор", "Сосновоборский"),
    ("Тихвин", "Тихвинский"), ("Тосн", "Тосненский"), ("Никольское", "Тосненский"), ("Любань", "Тосненский"),
]

session = requests.Session()
session.headers.update(HEADERS)


def get_json(url, params=None, retries=3):
    for i in range(retries):
        try:
            r = session.get(url, params=params, timeout=30)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            print(f"  ошибка запроса ({type(e).__name__}), попытка {i + 1} из {retries}: {url}", flush=True)
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"Не удалось получить {url}")


def district(addr: str) -> str:
    for key, name in DISTRICTS:
        if key in addr:
            return name
    return ""


def list_objects():
    rows, page = [], 0
    while True:
        data = get_json(f"{BASE}/hotels/showcase", {
            "statusIdList": STATUS_ACTIVE, "regionIdList": REGION_ID, "page": page, "limit": 100})["data"]
        rows += data
        print(f"Список объектов: страница {page + 1}, всего {len(rows)}", flush=True)
        if len(data) < 100:
            return rows
        page += 1


def details(obj):
    oid = obj["id"]
    drawer = get_json(f"{BASE}/hotels/{oid}/drawer")
    main = get_json(f"{BASE}/hotels/{oid}/main")
    rooms_info = drawer.get("roomInfoList") or []
    addr = "; ".join(a["name"] for a in obj.get("addressList") or [])
    inn = obj.get("ownerInn") or ""
    return {
        "reg": obj.get("registerRecord"),
        "regDate": obj.get("registerRecordDate"),
        "name": obj.get("fullName"),
        "type": (obj.get("hotelType") or {}).get("name"),
        "cat": (obj.get("category") or {}).get("name"),
        "district": district(addr),
        "addr": addr,
        "coords": main.get("coordinates") or "",
        "seasonal": main.get("hasSeasonal"),
        "web": main.get("websiteAddress") or "",
        "ownerKind": "ЮЛ" if len(inn) == 10 else "ИП",
        "owner": obj.get("ownerName"),
        "inn": inn,
        "ogrn": obj.get("ownerOgrn"),
        "rooms": drawer.get("summaryApartmentCount"),
        "seats": sum(r.get("numberSeats") or 0 for r in rooms_info),
        "roomCats": "|".join((r.get("roomCategory") or {}).get("name", "") for r in rooms_info),
        "id": oid,
    }


def main():
    objects = list_objects()
    rows = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, row in enumerate(pool.map(details, objects), 1):
            rows.append(row)
    out = Path("data")
    out.mkdir(exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out / "hotels_LO_registry.csv", sep=";", index=False, encoding="utf-8-sig")
    print(f"Сохранено: {out / 'hotels_LO_registry.csv'} ({len(df)} строк)")


if __name__ == "__main__":
    main()
