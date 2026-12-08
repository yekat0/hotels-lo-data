# Сбор данных: гостиничные услуги Ленинградской области

Срез данных: 7 декабря 2026 года.

| Шаг | Файл | Источник | Результат                                               |
| --- | --- | --- |---------------------------------------------------------|
| 1 | `01_registry.py` | Реестр классифицированных средств размещения, Росаккредитация (tourism.fsa.gov.ru) | `data/hotels_LO_registry.csv`                           |
| 2 | `02_finance.py` | ГИР БО, ФНС России (bo.nalog.gov.ru) | `data/hotels_LO_owners_finance.csv`                     |
| 3 | `03_prices_yandex.js` | Яндекс Путешествия (travel.yandex.ru), запуск в консоли браузера | `hotels_LO_prices_yandex.csv`        |
| 4 | `04_analysis.py` | файлы шагов 1–3 | `data/hotels_LO_objects.csv`, таблицы и графики в `out/` |

Порядок запуска:

```
pip install requests pandas matplotlib
python 01_registry.py
python 02_finance.py
# шаг 3 — в браузере, см. комментарий в начале 03_prices_yandex.js
python 04_analysis.py
```

## Блокнот с анализом
`notebooks/lo_data_analysis.ipynb` — просмотр результатов всех четырёх скриптов, сводных таблиц и построение рисунков для отчёта. Для запуска в Colab загрузите в него CSV из `data/` и `out/`.
