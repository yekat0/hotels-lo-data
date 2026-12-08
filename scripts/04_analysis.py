from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DATA, OUT = Path("data"), Path("../out")
OUT.mkdir(exist_ok=True)
CAT_ORDER = ["нет категории", "одна звезда", "две звезды", "три звезды", "четыре звезды", "пять звезд"]


def load():
    reg = pd.read_csv(DATA / "hotels_LO_registry.csv", sep=";", dtype={"inn": str, "ogrn": str})
    fin = pd.read_csv(DATA / "hotels_LO_owners_finance.csv", sep=";", dtype={"inn": str, "okved": str})
    pr =pd.read_csv(DATA / "hotels_LO_prices_yandex (1).csv", sep=";", dtype={"permalink": str})
    return reg, fin, pr


def merge_prices(reg, pr):
    """Цены привязываются к объекту реестра по номеру реестровой записи (поле fsa у Яндекса)."""
    lo = pr[pr["fsa"].fillna("").str.startswith("С47")]
    wide = lo.pivot_table(index="fsa", columns="date_key", values="price", aggfunc="min")
    wide.columns = [f"p_{c}" for c in wide.columns]
    meta = lo.sort_values("date_key").groupby("fsa")[["rating", "reviews", "stars"]].first()
    meta = meta.rename(columns={"stars": "ystars"})
    obj = reg.merge(wide, left_on="reg", right_index=True, how="left") \
             .merge(meta, left_on="reg", right_index=True, how="left")
    for c in ["p_wd", "p_we", "p_su"]:
        if c not in obj:
            obj[c] = np.nan
    return obj


def describe(obj, fin):
    t = {}
    obj["has_any_price"] = obj[["p_wd", "p_we", "p_su"]].notna().any(axis=1)
    t["by_type"] = obj.groupby("type").agg(
        objects=("reg", "count"), rooms=("rooms", "sum"),
        median_rooms=("rooms", lambda s: s[s > 0].median()),
        with_any_price=("has_any_price", "sum"),
        with_price=("p_wd", "count"), median_price_wd=("p_wd", "median"))
    t["by_district"] = obj.assign(district=obj["district"].fillna("не определён")).groupby("district").agg(
        objects=("reg", "count"), rooms=("rooms", "sum"), with_price=("p_wd", "count"),
        median_price_wd=("p_wd", "median")).sort_values("objects", ascending=False)
    t["by_category"] = obj.groupby("cat").agg(
        objects=("reg", "count"), with_price=("p_wd", "count"),
        q25=("p_wd", lambda s: s.quantile(.25)), median=("p_wd", "median"),
        q75=("p_wd", lambda s: s.quantile(.75))).reindex(CAT_ORDER)
    bins = [0, 5, 10, 20, 50, 100, 10_000]
    t["by_size"] = obj[obj["rooms"] > 0].groupby(pd.cut(obj["rooms"], bins), observed=False).agg(
        objects=("reg", "count"), rooms=("rooms", "sum"))
    t["by_owner_kind"] = obj.groupby("ownerKind").agg(
        objects=("reg", "count"), owners=("inn", "nunique"), rooms=("rooms", "sum"),
        median_rooms=("rooms", lambda s: s[s > 0].median()), median_price_wd=("p_wd", "median"))
    t["registrations_by_month"] = obj.groupby(obj["regDate"].str[:7]).size().rename("objects")

    # ценовые соотношения внутри одного объекта
    # p_wd — ночь ср→чт 20–21.01.2027, p_we — ночь сб→вс 23–24.01.2027, p_su — ночь сб→вс 17–18.07.2027
    both = obj.dropna(subset=["p_wd", "p_we"])      # выходные: январская суббота / январская среда
    sw = obj.dropna(subset=["p_we", "p_su"])        # сезон: июльская суббота / январская суббота
    t["price_ratios"] = pd.Series({
        "n_weekend": len(both), "weekend_to_weekday_median": (both.p_we / both.p_wd).median(),
        "weekend_to_weekday_mean": (both.p_we / both.p_wd).mean(),
        "share_weekend_higher": ((both.p_we / both.p_wd) > 1.001).mean(),
        "n_season": len(sw), "summer_to_winter_weekend_median": (sw.p_su / sw.p_we).median(),
        "summer_to_winter_weekend_mean": (sw.p_su / sw.p_we).mean(),
        "share_summer_higher": ((sw.p_su / sw.p_we) > 1.001).mean(),
    })

    # концентрация номерного фонда по владельцам
    own = obj.groupby("inn")["rooms"].sum().sort_values(ascending=False)
    share = own / own.sum() * 100
    t["concentration"] = pd.Series({"owners": len(own), "top10_share_pct": share.head(10).sum(),
                                    "HHI": (share ** 2).sum()})

    # финансы компаний с основным ОКВЭД 55 «Деятельность по предоставлению мест для временного проживания»
    f55 = fin[fin["okved"].fillna("").str.startswith("55")].copy()
    panel = f55[(f55.rev2023 > 0) & (f55.rev2024 > 0) & (f55.rev2025 > 0)]
    f55["rev_per_room_2025"] = f55["rev2025"] / f55["rooms"].where(f55["rooms"] > 0)
    f55["margin_2025"] = f55["profit2025"] / f55["rev2025"].where(f55["rev2025"] > 0)
    t["finance"] = pd.Series({
        "companies_okved55": len(f55), "balanced_panel_2023_2025": len(panel),
        "median_rev_2023_mln": panel.rev2023.median() / 1000, "median_rev_2024_mln": panel.rev2024.median() / 1000,
        "median_rev_2025_mln": panel.rev2025.median() / 1000,
        "median_growth_2024_pct": ((panel.rev2024 / panel.rev2023) - 1).median() * 100,
        "median_growth_2025_pct": ((panel.rev2025 / panel.rev2024) - 1).median() * 100,
        "share_profitable_2025": (f55.dropna(subset=["profit2025"]).profit2025 > 0).mean(),
        "median_margin_2025_pct": f55["margin_2025"].median() * 100,
        "median_rev_per_room_2025_thsd": f55["rev_per_room_2025"].median(),
    })
    for k, v in t.items():
        v.to_csv(OUT / f"{k}.csv", sep=";", encoding="utf-8-sig")
    return t, f55


def charts(obj, f55):
    plt.rcParams.update({"figure.dpi": 150, "font.size": 9})
    # 1. Объекты по районам
    d = obj["district"].fillna("не определён").value_counts().sort_values()
    d.plot.barh(color="#2a6fdb", figsize=(6, 5), title="Число объектов по районам")
    plt.tight_layout(); plt.savefig(OUT / "01_districts.png"); plt.close()
    # 2. Распределение размера (число номеров), логарифмическая шкала
    r = obj.loc[obj["rooms"] > 0, "rooms"]
    plt.figure(figsize=(6, 3.5)); plt.hist(r, bins=np.logspace(0, np.log10(r.max()), 25), color="#2a6fdb")
    plt.xscale("log"); plt.xlabel("номеров в объекте"); plt.ylabel("объектов"); plt.title("Размер объектов")
    plt.tight_layout(); plt.savefig(OUT / "02_size.png"); plt.close()
    # 3. Цена по категории (медиана и межквартильный размах)
    c = obj.groupby("cat")["p_wd"].describe().reindex(CAT_ORDER)
    plt.figure(figsize=(6, 3.5))
    plt.errorbar(range(len(c)), c["50%"], yerr=[c["50%"] - c["25%"], c["75%"] - c["50%"]], fmt="o", color="#2a6fdb")
    plt.xticks(range(len(c)), c.index, rotation=20); plt.yscale("log"); plt.ylabel("руб. за ночь, 2 взрослых")
    plt.title("Цена буднего дня по категории"); plt.tight_layout(); plt.savefig(OUT / "03_price_category.png"); plt.close()
    # 4. Выходные к будням
    b = obj.dropna(subset=["p_wd", "p_we"])
    plt.figure(figsize=(4.5, 4.5)); plt.scatter(b.p_wd, b.p_we, s=10, color="#2a6fdb")
    m = max(b.p_wd.max(), b.p_we.max()); plt.plot([1e3, m], [1e3, m], "--", color="grey")
    plt.xscale("log"); plt.yscale("log"); plt.xlabel("будни, руб."); plt.ylabel("выходные, руб.")
    plt.title("Цена выходных против будней"); plt.tight_layout(); plt.savefig(OUT / "04_weekend.png"); plt.close()
    # 5. Выручка на номер, 2025
    v = f55["rev_per_room_2025"].dropna()
    plt.figure(figsize=(6, 3.5)); plt.hist(v[v > 0], bins=np.logspace(1, 4.5, 25), color="#2a6fdb")
    plt.xscale("log"); plt.xlabel("тыс. руб. на номер в год"); plt.ylabel("компаний")
    plt.title("Выручка на номер, 2025"); plt.tight_layout(); plt.savefig(OUT / "05_rev_per_room.png"); plt.close()


def main():
    reg, fin, pr = load()
    obj = merge_prices(reg, pr)
    obj.to_csv(DATA / "hotels_LO_objects.csv", sep=";", index=False, encoding="utf-8-sig")
    t, f55 = describe(obj, fin)
    charts(obj, f55)
    for k in ["by_type", "price_ratios", "concentration", "finance"]:
        print(f"\n== {k} ==\n{t[k]}")


if __name__ == "__main__":
    main()
