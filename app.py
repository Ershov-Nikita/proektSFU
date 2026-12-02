"""MVP: прогноз окупаемости коммерческого помещения прямо в карточке объявления.

Запуск локально:  streamlit run app.py
"""
import streamlit as st
import model as M

st.set_page_config(page_title="Прогноз окупаемости помещения", page_icon="📈", layout="wide")

# ---------- оформление ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stTextInput, .stNumberInput, button { font-family: Inter, Arial, sans-serif; }
.stApp { background: #F7F6F2; }
.block-container { padding-top: 1.6rem; max-width: 1240px; }
h1, h2, h3 { font-family: Manrope, Inter, sans-serif !important; letter-spacing: -.01em; }
.card { background: #FFFFFF; border-radius: 18px; padding: 22px 24px; margin-bottom: 16px; box-shadow: 0 1px 2px rgba(20,27,45,.05); }
.card-dark { background: #141B2D; color: #F7F6F2; border-radius: 20px; padding: 22px 26px; margin-bottom: 18px; }
.muted { color: #6B7280; font-size: 14px; }
.label { font-size: 12px; letter-spacing: .08em; text-transform: uppercase; color: #6B7280; margin: 14px 0 6px; }
.chip { display: inline-block; font-size: 13px; padding: 6px 10px; border-radius: 8px; background: #F1EFEA; margin: 0 6px 6px 0; }
.tag-green { display: inline-block; font-size: 12px; font-weight: 600; color: #1B5E20; background: #E8F5E9; padding: 4px 8px; border-radius: 6px; margin: 0 6px 6px 0; }
.tag-blue { display: inline-block; font-size: 12px; font-weight: 600; color: #16308F; background: #EAEEFC; padding: 4px 8px; border-radius: 6px; margin: 0 6px 6px 0; }
.stats { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 20px; }
.stat-v { font-weight: 700; font-size: 17px; color: #141B2D; }
.row { display: flex; align-items: center; gap: 10px; font-size: 14px; margin: 7px 0; color: #141B2D; }
.track { flex: 1; height: 10px; background: #EFEDE8; border-radius: 5px; overflow: hidden; }
.photo { height: 220px; border-radius: 16px; background: linear-gradient(135deg, #D9D5CC, #E9E5DC); display: flex; align-items: flex-end; padding: 16px; color: #4B5160; margin-bottom: 16px; }
.factor { display: flex; gap: 10px; align-items: flex-start; font-size: 14px; margin: 8px 0; color: #141B2D; }
.badge { flex: 0 0 22px; height: 22px; border-radius: 11px; font-weight: 700; display: flex; align-items: center; justify-content: center; }
div[data-testid="stSegmentedControl"] button { min-height: 42px; }
</style>
""", unsafe_allow_html=True)

COL = {"прибыльное": "#2E7D32", "среднее": "#9A6B00", "убыточное": "#C62828"}
BG = {"прибыльное": "#E8F5E9", "среднее": "#FFF6DB", "убыточное": "#FDECEC"}
TEXT = {"прибыльное": "Окупится быстро — до 12 месяцев", "среднее": "Окупаемость 1–3 года, нужен точный расчёт",
        "убыточное": "Высокий риск: дольше 3 лет или убыток"}
FEW = 15   # меньше стольких похожих объектов в данных — прогноз ориентировочный


def html(s: str):
    """Вывод HTML без отступов (иначе Markdown превратит их в блок кода)."""
    st.markdown("\n".join(line.strip() for line in s.splitlines()), unsafe_allow_html=True)


def num(x):
    return f"{x:,.0f}".replace(",", " ")


def bar(name, p, color, width=120, bold=False):
    w = f"font-weight:{700 if bold else 400}"
    return (f'<div class="row"><div style="width:{width}px;{w}">{name}</div><div class="track">'
            f'<div style="width:{p * 100:.0f}%;height:10px;border-radius:5px;background:{color}"></div></div>'
            f'<div style="width:44px;text-align:right;font-weight:700">{p:.0%}</div></div>')


def fit_color(p):
    return "#2E7D32" if p >= .5 else "#C99A1E" if p >= .3 else "#C62828"


def ring(p, color):
    c = 2 * 3.14159 * 40
    return (f'<svg width="96" height="96" viewBox="0 0 96 96" role="img" aria-label="Уверенность {p:.0%}">'
            f'<circle cx="48" cy="48" r="40" fill="none" stroke="#FFFFFF" stroke-opacity=".75" stroke-width="10"/>'
            f'<circle cx="48" cy="48" r="40" fill="none" stroke="{color}" stroke-width="10" stroke-linecap="round" '
            f'stroke-dasharray="{c * p:.1f} {c:.1f}" transform="rotate(-90 48 48)"/>'
            f'<text x="48" y="55" text-anchor="middle" font-family="Manrope,Inter,sans-serif" font-size="22" font-weight="800" fill="#141B2D">{p:.0%}</text></svg>')


# ---------- модель и демо-объявления ----------
@st.cache_resource(show_spinner="Обучаем модель на 3000 помещениях…")
def load():
    return M.train()


B = load()

# Демо-объявления. Данные «вокруг» в реальном сервисе подтягиваются по адресу из 2ГИС / OpenStreetMap / Росстата.
LISTINGS = {
    "ул. Ленина, 75 · центр · 75 м²": dict(
        title="Помещение свободного назначения, 75 м²", address="г. Красноярск, ул. Ленина, д. 75 · Центральный район",
        floor="1 этаж, вход с улицы",
        obj=dict(район="Центральный", тип_локации="центр", площадь=75, ставка=2300, витрины_м2=8, ремонт=3, мощность=25,
                 пешеходы=1100, авто=700, остановки=28, тц=9, супермаркеты=30, конкуренты=12, население=9000,
                 безопасность=6.5, освещение=4)),
    "ТЦ на Северном шоссе · 60 м²": dict(
        title="Островок в торговом центре, 60 м²", address="г. Красноярск, Советский район · 2 этаж ТЦ (адрес модельный)",
        floor="галерея ТЦ",
        obj=dict(район="Советский", тип_локации="ТЦ", площадь=60, ставка=2900, витрины_м2=10, ремонт=5, мощность=20,
                 пешеходы=900, авто=900, остановки=22, тц=7, супермаркеты=28, конкуренты=9, население=10000,
                 безопасность=7, освещение=5)),
    "пр. Свободный · магистраль · 140 м²": dict(
        title="Помещение на первой линии, 140 м²", address="г. Красноярск, Октябрьский район (адрес модельный)",
        floor="1 этаж, отдельный вход",
        obj=dict(район="Октябрьский", тип_локации="магистраль", площадь=140, ставка=800, витрины_м2=12, ремонт=3, мощность=40,
                 пешеходы=480, авто=1300, остановки=24, тц=5, супермаркеты=27, конкуренты=3, население=11000,
                 безопасность=5.8, освещение=3)),
    "ул. Взлётная · спальный район · 80 м²": dict(
        title="Помещение в жилом доме, 80 м²", address="г. Красноярск, Советский район (адрес модельный)",
        floor="1 этаж жилого дома",
        obj=dict(район="Советский", тип_локации="спальный район", площадь=80, ставка=650, витрины_м2=6, ремонт=3, мощность=22,
                 пешеходы=330, авто=400, остановки=17, тц=3, супермаркеты=24, конкуренты=4, население=17000,
                 безопасность=5.5, освещение=3)),
}

# ---------- шапка ----------
html("""
<div style="display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:6px">
<div>
<div style="font-family:Manrope,Inter,sans-serif;font-size:34px;font-weight:800;color:#141B2D;letter-spacing:-.02em">Прогноз окупаемости помещения</div>
<div class="muted" style="font-size:16px">Встраиваемый блок для площадок объявлений: арендатор выбирает вид бизнеса — модель говорит, окупится ли аренда.</div>
</div>
<div class="tag-blue" style="font-size:13px;padding:8px 12px">MVP · Красноярск</div>
</div>
""")

with st.sidebar:
    st.markdown("### Демо-объявление")
    key = st.radio("Объявление", list(LISTINGS), label_visibility="collapsed")
    st.markdown("---")
    st.markdown("**Модель:** метод опорных векторов (SVM)  \n**Обучена на:** 3000 помещениях Красноярска  \n"
                "**Качество:** F1-macro ≈ 0,80 на тестовых данных")
    st.caption("Данные модельные (синтетические). Перед запуском на площадке модель дообучают на реальных итогах бизнеса.")

L = LISTINGS[key]
obj = L["obj"]

tab1, tab2, tab3 = st.tabs(["🔎  Арендатор: карточка объявления", "🏠  Арендодатель: подача объявления", "⚙️  Как это работает"])

# ---------- арендатор ----------
with tab1:
    left, right = st.columns([1.35, 1], gap="large")
    with left:
        html(f'<div class="photo">Фото помещения</div>')
        html(f"""
<div class="card">
<div style="font-family:Manrope,Inter,sans-serif;font-size:26px;font-weight:800;color:#141B2D">{L['title']}</div>
<div class="muted" style="margin:6px 0 10px">{L['address']}</div>
<div style="display:flex;gap:14px;align-items:baseline;flex-wrap:wrap;margin-bottom:12px">
<div style="font-family:Manrope,Inter,sans-serif;font-size:28px;font-weight:800;color:#141B2D">{num(obj['ставка'] * obj['площадь'])} ₽/мес</div>
<div class="muted">{num(obj['ставка'])} ₽ за м²</div></div>
<span class="chip">{L['floor']}</span><span class="chip">Витрины {obj['витрины_м2']} м²</span>
<span class="chip">Ремонт {obj['ремонт']} из 5</span><span class="chip">{obj['мощность']} кВт</span>
</div>""")
        html(f"""
<div class="card">
<div style="display:flex;gap:8px;align-items:center;margin-bottom:12px">
<div style="font-family:Manrope,Inter,sans-serif;font-size:18px;font-weight:800;color:#141B2D">Что вокруг</div>
<span class="chip" style="margin:0;font-size:12px">собрано автоматически по адресу</span></div>
<div class="stats">
<div><div class="muted">Прохожих в час</div><div class="stat-v">≈ {num(obj['пешеходы'])}</div></div>
<div><div class="muted">Жителей в 500 м</div><div class="stat-v">≈ {num(obj['население'])}</div></div>
<div><div class="muted">Остановок в 2 км</div><div class="stat-v">{obj['остановки']}</div></div>
<div><div class="muted">ТЦ / супермаркетов в 5 км</div><div class="stat-v">{obj['тц']} / {obj['супермаркеты']}</div></div>
</div>
<div class="muted" style="font-size:12px;margin-top:12px">2ГИС · OpenStreetMap · Росстат</div>
</div>""")

    with right:
        html("""<div class="card-dark" style="margin-bottom:0;border-radius:20px 20px 0 0;padding:16px 22px">
<span style="font-family:Manrope,Inter,sans-serif;font-weight:800;font-size:18px">📈 Прогноз окупаемости</span>
<span style="float:right;font-size:12px;color:#C9D3FF;border:1px solid #3A4766;padding:3px 8px;border-radius:6px">ИИ-оценка</span></div>""")
        with st.container(border=True):
            biz = st.segmented_control("Что планируете открыть?", M.BUSINESSES, default="кофейня", key="biz") or "кофейня"
            o = {**obj, "вид_бизнеса": biz}
            p = M.predict(B, o)
            k = p.idxmax()
            html(f"""
<div style="display:flex;gap:18px;align-items:center;border-radius:16px;padding:18px;background:{BG[k]};margin:6px 0 4px">
{ring(p[k], COL[k])}
<div><div style="font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#4B5160">Для бизнеса «{biz}»</div>
<div style="font-family:Manrope,Inter,sans-serif;font-size:28px;font-weight:800;color:{COL[k]}">{k.capitalize()}</div>
<div style="font-size:14px;color:#141B2D">{TEXT[k]}</div></div></div>""")
            sup = int(B["support"].get((biz, obj["тип_локации"]), 0))
            if sup < FEW:
                st.warning(f"Похожих объектов («{biz}» + «{obj['тип_локации']}») в данных всего {sup} — прогноз ориентировочный.")
            html('<div class="label">Вероятность исходов</div>' + "".join(bar(c, p[c], COL[c], 110) for c in M.CLASSES))
            fs = M.factors(B, o)
            if fs:
                html('<div class="label">Что влияет</div>' + "".join(
                    f'<div class="factor"><span class="badge" style="background:{"#E8F5E9" if s == "+" else "#FDECEC"};'
                    f'color:{"#1B5E20" if s == "+" else "#B71C1C"}">{s}</span><span>{t}</span></div>' for s, t in fs))
            allp = M.predict_all(B, obj).drop(index=biz)
            html('<div class="label">Другие виды бизнеса здесь · шанс окупиться до 12 мес.</div>' + "".join(
                bar(b, r["прибыльное"], "#B8BDC7" if r["похожих_в_данных"] < FEW else fit_color(r["прибыльное"])) for b, r in allp.iterrows()))
            st.caption("Оценка модели машинного обучения, а не финансовая гарантия. Серым — мало похожих объектов в данных.")

# ---------- арендодатель ----------
with tab2:
    st.caption("Основные поля объявления уже заполнены. Добавьте три поля, которые знаете только вы, и посмотрите, что изменится.")
    c1, c2, c3 = st.columns(3)
    vitr = c1.number_input("Площадь витрин, м²", min_value=0.0, max_value=60.0, value=None, step=1.0, placeholder="например, 8")
    power = c2.number_input("Выделенная мощность, кВт", min_value=1.0, max_value=150.0, value=None, step=1.0, placeholder="например, 25")
    with c3:
        rem = st.segmented_control("Ремонт: 1 — без отделки, 5 — можно открываться", [1, 2, 3, 4, 5], key="rem")

    given = {"витрины_м2": vitr, "мощность": power, "ремонт": rem}
    filled = sum(v is not None for v in given.values())
    pct = round(50 + filled * 50 / 3)
    done = filled == 3
    left_n = 3 - filled
    nudge = ("Отлично! Объявление получит метки и точный прогноз." if done else
             "Добавьте 3 поля — и арендаторы увидят точный прогноз окупаемости" if filled == 0 else
             f"Ещё {left_n} {'поле' if left_n == 1 else 'поля'} до меток «Подходит для…» в выдаче")
    rewards = [(0, "от 50%", "Объявление опубликовано"), (1, "от 67%", "Прогноз окупаемости для арендаторов"),
               (3, "100%", "Метки «Подходит для…» и подборка «С прогнозом»")]
    rw = "".join(
        f'<div style="display:flex;gap:10px;align-items:center;padding:10px 12px;border-radius:12px;'
        f'{"background:#1F2A44" if filled >= n else "border:1px dashed #3A4766;opacity:.75"}">'
        f'<div style="flex:0 0 24px;height:24px;border-radius:12px;display:flex;align-items:center;justify-content:center;font-weight:700;'
        f'{"background:#7BE0A0;color:#0E3B1E" if filled >= n else "border:2px solid #5A6788;color:transparent"}">✓</div>'
        f'<div><div style="font-size:12px;color:#9AA6C2">{lvl}</div><div style="font-size:14px;font-weight:600">{t}</div></div></div>'
        for n, lvl, t in rewards)
    html(f"""
<div class="card-dark">
<div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin-bottom:12px">
<div style="font-family:Manrope,Inter,sans-serif;font-size:22px;font-weight:800">Объявление заполнено на {pct}%</div>
<div style="font-size:15px;color:#C9D3FF">{nudge}</div></div>
<div style="height:12px;background:#2A3550;border-radius:6px;overflow:hidden;margin-bottom:14px">
<div style="height:12px;width:{pct}%;background:{'#7BE0A0' if done else '#9FB2FF'};border-radius:6px"></div></div>
<div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px">{rw}</div>
</div>""")

    o = {**obj, **{f: (v if v is not None else float(B["owner_defaults"][f])) for f, v in given.items()}}
    allp = M.predict_all(B, o)
    l2, r2 = st.columns([1.2, 1], gap="large")
    with l2:
        status = ("точный прогноз", "#1B5E20", "#E8F5E9") if done else \
                 (("предварительно" if filled else "по средним значениям"), "#7A3410", "#FFF4E5")
        rows = "".join(bar(b, r["прибыльное"], "#B8BDC7" if r["похожих_в_данных"] < FEW else fit_color(r["прибыльное"]), 130, True)
                       for b, r in allp.iterrows())
        html(f"""
<div class="card">
<div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
<div style="font-family:Manrope,Inter,sans-serif;font-size:19px;font-weight:800;color:#141B2D">Кому подходит ваше помещение</div>
<span style="font-size:12px;font-weight:600;padding:4px 8px;border-radius:6px;color:{status[1]};background:{status[2]}">{status[0]}</span></div>
<div class="muted" style="margin:4px 0 8px">Шанс окупиться до 12 месяцев · серым — мало похожих объектов в данных</div>
<div style="opacity:{1 if done else .6}">{rows}</div>
</div>""")
    with r2:
        ok = allp[allp["похожих_в_данных"] >= FEW]
        good = list(ok[ok["прибыльное"] >= .5].index[:2]) or list(ok.index[:1])   # нет уверенных — лучший из возможных
        tags = ("".join(f'<span class="tag-green">Подходит для: {b}</span>' for b in good) +
                '<span class="tag-blue">С прогнозом окупаемости</span>') if done else \
               '<div class="muted" style="font-size:12px;border:1px dashed #D6D2C9;border-radius:6px;padding:6px 8px">Здесь появятся метки «Подходит для…» — заполните все поля</div>'
        html(f"""
<div class="card">
<div style="font-family:Manrope,Inter,sans-serif;font-size:16px;font-weight:800;color:#141B2D;margin-bottom:10px">Так вас увидят в выдаче</div>
<div style="border:1px solid #E6E3DC;border-radius:14px;overflow:hidden">
<div style="height:100px;background:linear-gradient(135deg,#D9D5CC,#E9E5DC)"></div>
<div style="padding:12px 14px"><div style="font-weight:700;font-size:15px;color:#141B2D">{L['title']}</div>
<div class="muted" style="font-size:13px;margin:4px 0 8px">{num(obj['ставка'] * obj['площадь'])} ₽/мес</div>{tags}</div></div>
</div>""")
        if done and st.session_state.get("celebrated") != key:     # салют — один раз на объявление
            st.balloons()
            st.session_state["celebrated"] = key

# ---------- как это работает ----------
with tab3:
    steps = [("1", "Объявление", "Адрес, площадь, ставка, этаж — уже есть в любом объявлении."),
             ("2", "Арендодатель", "Три поля, которые знает только он: витрины, мощность, ремонт."),
             ("3", "Данные по адресу", "Остановки, ТЦ, супермаркеты, конкуренты, жители — 2ГИС, OpenStreetMap, Росстат."),
             ("4", "Модель", "SVM, обученная на 3000 помещениях: 17 признаков → класс окупаемости и вероятности."),
             ("5", "Арендатор", "Выбирает только вид бизнеса и сразу видит прогноз.")]
    html('<div style="display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px">' + "".join(
        f'<div class="card" style="margin:0"><div style="width:30px;height:30px;border-radius:15px;background:#2446D8;color:#fff;'
        f'font-weight:700;display:flex;align-items:center;justify-content:center;margin-bottom:10px">{n}</div>'
        f'<div style="font-weight:700;color:#141B2D;margin-bottom:4px">{t}</div><div class="muted">{d}</div></div>'
        for n, t, d in steps) + "</div>")
    st.markdown("&nbsp;")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("F1-macro на тесте", "0,80")
    m2.metric("ROC-AUC", "0,93")
    m3.metric("Помещений в обучении", "3 000")
    m4.metric("Грубых ошибок", "≈ 1 %", help="Прибыльное принято за убыточное или наоборот: 7 из 601 тестового объекта")
    st.caption("Классы: прибыльное — окупаемость до 12 месяцев; среднее — 12–36 месяцев; убыточное — дольше 36 месяцев или убыток.")
