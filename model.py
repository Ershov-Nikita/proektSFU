"""Модель окупаемости: обучение итоговой модели из ноутбука и прогноз.

Модель обучается при запуске приложения (≈10 секунд, результат кэшируется),
поэтому не зависит от версии scikit-learn, на которой сохранялся файл .joblib.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from sklearn.svm import SVC
from sklearn.calibration import CalibratedClassifierCV

DATA_FILE = Path(__file__).with_name("TsIS_dataset_3000.xlsx")
SEED = 42
CLASSES = ["прибыльное", "среднее", "убыточное"]
BUSINESSES = ["кофейня", "пекарня", "салон красоты", "магазин у дома", "автосервис"]
CAT = ["район", "тип_локации", "вид_бизнеса"]
NUM = ["площадь", "ставка", "витрины_м2", "ремонт", "мощность", "пешеходы", "авто", "остановки", "тц",
       "супермаркеты", "конкуренты", "население", "безопасность", "освещение"]
SKEW = ["площадь", "ставка", "мощность", "пешеходы", "авто", "конкуренты", "население"]
FEATS = CAT + NUM
OWNER_FIELDS = ["витрины_м2", "мощность", "ремонт"]          # знает только арендодатель
RENAME = {"Район": "район", "Тип локации": "тип_локации", "Площадь, м²": "площадь", "Ставка аренды, руб./м²": "ставка",
          "Витрины": "витрины_м2", "Состояние ремонта": "ремонт", "Мощность, кВт": "мощность",
          "Пешеходный трафик, чел/час": "пешеходы", "Автотрафик, авто/час": "авто", "Остановки": "остановки",
          "Торговые центры": "тц", "Супермаркеты": "супермаркеты", "Конкуренты": "конкуренты",
          "Население, чел/500м": "население", "Безопасность": "безопасность", "Освещение": "освещение",
          "Вид бизнеса": "вид_бизнеса", "Прибыльность": "класс"}


def _outliers(tr):
    """Крайние выбросы (3×IQR) на лог-шкале внутри каждого типа локации — как в ноутбуке."""
    x = np.log1p(tr[NUM])
    flags = []
    for _, g in x.groupby(tr["тип_локации"]):
        q1, q3 = g.quantile(.25), g.quantile(.75)
        flags.append(((g < q1 - 3 * (q3 - q1)) | (g > q3 + 3 * (q3 - q1))).any(axis=1))
    return pd.concat(flags).reindex(tr.index)


def train():
    """Обучает итоговую модель (SVM, общий датасет) и возвращает её вместе со справочными данными."""
    df = pd.read_excel(DATA_FILE, sheet_name="датасет").rename(columns=RENAME)
    tr, te = train_test_split(df, test_size=.2, stratify=df["класс"], random_state=SEED)
    for col, by in [("пешеходы", "тип_локации"), ("безопасность", "тип_локации"), ("мощность", "вид_бизнеса")]:
        med = tr[col].groupby(tr[by]).median()
        for d in (tr, te):
            d[col] = d[col].fillna(d[by].map(med))
    tr = tr[~_outliers(tr)]
    prep = ColumnTransformer([("log", make_pipeline(FunctionTransformer(np.log1p), StandardScaler()), SKEW),
                              ("num", StandardScaler(), [c for c in NUM if c not in SKEW]),
                              ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT)])
    model = Pipeline([("prep", prep), ("model", CalibratedClassifierCV(SVC(C=100, gamma=0.01), ensemble=False, cv=5))])   # то же, что SVC(probability=True)
    model.fit(tr[FEATS], tr["класс"])
    from sklearn.metrics import f1_score
    f1 = f1_score(te["класс"], model.predict(te[FEATS]), average="macro")
    defaults = tr.groupby("тип_локации")[["пешеходы", "безопасность"]].median()
    owner_defaults = tr[OWNER_FIELDS].median()
    support = df.groupby(["вид_бизнеса", "тип_локации"]).size()
    medians = df[["ставка", "пешеходы", "конкуренты", "население"]].median()
    return {"model": model, "f1": f1, "zone_defaults": defaults, "owner_defaults": owner_defaults,
            "support": support, "medians": medians}


def predict(bundle, obj: dict) -> pd.Series:
    """Вероятности трёх классов для одного помещения."""
    p = bundle["model"].predict_proba(pd.DataFrame([obj])[FEATS])[0]
    return pd.Series(p, index=bundle["model"].classes_)[CLASSES]


def predict_all(bundle, obj: dict) -> pd.DataFrame:
    """Вероятности для всех видов бизнеса — для блока «Кому подходит»."""
    rows = {b: predict(bundle, {**obj, "вид_бизнеса": b}) for b in BUSINESSES}
    out = pd.DataFrame(rows).T
    out["похожих_в_данных"] = [int(bundle["support"].get((b, obj["тип_локации"]), 0)) for b in out.index]
    return out.sort_values("прибыльное", ascending=False)


def factors(bundle, obj: dict) -> list[tuple[str, str]]:
    """Короткие пояснения «что влияет» — по сравнению с медианой по городу."""
    m, out = bundle["medians"], []
    if obj["пешеходы"] >= 1.5 * m["пешеходы"]:
        out.append(("+", f"Поток ≈ {obj['пешеходы']:,.0f} прохожих в час — заметно выше среднего по городу".replace(",", " ")))
    elif obj["пешеходы"] <= .7 * m["пешеходы"]:
        out.append(("−", f"Мало прохожих: ≈ {obj['пешеходы']:,.0f} в час".replace(",", " ")))
    if obj["население"] >= 1.3 * m["население"]:
        out.append(("+", f"Много жителей рядом: ≈ {obj['население']:,.0f} в радиусе 500 м".replace(",", " ")))
    if obj["конкуренты"] >= 1.5 * m["конкуренты"]:
        out.append(("−", f"Высокая конкуренция: {obj['конкуренты']} заведений того же профиля в 1 км"))
    elif obj["конкуренты"] <= .6 * m["конкуренты"]:
        out.append(("+", f"Мало конкурентов: {obj['конкуренты']} в радиусе 1 км"))
    if obj["ставка"] >= 1.8 * m["ставка"]:
        out.append(("−", f"Ставка {obj['ставка']:,.0f} ₽/м² — выше средней по городу".replace(",", " ")))
    elif obj["ставка"] <= .85 * m["ставка"]:
        out.append(("+", f"Доступная ставка: {obj['ставка']:,.0f} ₽/м²".replace(",", " ")))
    return out[:4]
