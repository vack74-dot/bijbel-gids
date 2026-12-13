"""Bijbel Gids: Statenvertaling lezen, zoeken, Psalmen, voorlezen en gebeden.

Gratis versie zonder Claude/API. Alle tekst staat in bible.json en in dit bestand.
"""
import datetime
import html
import json
import re
import unicodedata
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Bijbel Gids", page_icon="📖", layout="centered")

# ---------------------------------------------------------------- data
DATA = Path(__file__).with_name("bible.json")


@st.cache_data
def load_bible():
    return json.loads(DATA.read_text(encoding="utf-8"))


BIBLE = load_bible()
NAMES = [b["n"] for b in BIBLE]
IDX = {n: i for i, n in enumerate(NAMES)}
OT_COUNT = 39

MONTHS = ["januari", "februari", "maart", "april", "mei", "juni", "juli",
          "augustus", "september", "oktober", "november", "december"]
DAYS = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]


def R(s):
    """'Mattheüs 6:9-13' -> (boekindex, hoofdstuk, van, tot)"""
    name, rest = s.rsplit(" ", 1)
    b = IDX[name]
    if ":" in rest:
        ch, vs = rest.split(":")
        a, _, z = vs.partition("-")
        a = int(a)
        z = int(z or a)
    else:
        ch = rest
        a = 1
        z = len(BIBLE[b]["c"][int(ch) - 1])
    return (b, int(ch), a, z)


def label(ref):
    b, c, v1, v2 = ref
    n = len(BIBLE[b]["c"][c - 1])
    if v1 == 1 and v2 == n:
        return f"{NAMES[b]} {c}"
    return f"{NAMES[b]} {c}:{v1}" + (f"-{v2}" if v2 > v1 else "")


def verse_texts(ref):
    b, c, v1, v2 = ref
    return [(v, BIBLE[b]["c"][c - 1][v - 1]) for v in range(v1, v2 + 1)]


def passage_html(ref):
    parts = []
    for v, t in verse_texts(ref):
        t = t or "(vers ontbreekt in deze bron)"
        parts.append(f'<span class="v"><sup>{v}</sup>{html.escape(t)} </span>')
    return '<div class="bible">' + "".join(parts) + "</div>"


def fold(s):
    # Eén teken in, één teken uit, zodat posities gelijk blijven.
    out = []
    for ch in s:
        d = unicodedata.normalize("NFD", ch)[:1].lower()
        out.append(d if len(d) == 1 else ch)
    return "".join(out)


@st.cache_resource
def search_index():
    idx = []
    for b, bk in enumerate(BIBLE):
        for c, chap in enumerate(bk["c"]):
            for v, t in enumerate(chap):
                if t:
                    idx.append((b, c + 1, v + 1, t, fold(t)))
    return idx


# ---------------------------------------------------------------- stijl
st.markdown(
    """
<style>
.bible{font-family:Georgia,'Iowan Old Style','Times New Roman',serif;font-size:1.15rem;line-height:1.8}
.bible sup{color:#a9761b;font:600 .7rem system-ui,sans-serif;margin-right:3px}
.prayer{font-family:Georgia,'Iowan Old Style',serif;font-size:1.1rem;line-height:1.75}
.snip mark{background:rgba(169,118,27,.28);color:inherit;border-radius:3px}
.note{opacity:.7;font-size:.85rem}
.care{background:#fbeede;color:#6b3f08;border-radius:12px;padding:12px 16px;margin:8px 0 16px}
div[data-testid="stRadio"] label{padding-right:6px}
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------- voorlezen (stem van het toestel)
TTS_HTML = """
<style>
html,body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color-scheme:light dark;color:CanvasText}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
button,select{font:inherit;font-size:15px;padding:8px 12px;border-radius:10px;border:1px solid #8886;background:Canvas;color:CanvasText;min-height:42px}
button.p{background:#2f6b70;color:#fff;border-color:#2f6b70;font-weight:600}
select{max-width:100%}
.n{font-size:12px;opacity:.7;margin-top:6px}
</style>
<div class="row" id="r">
  <button id="b" class="p" type="button">Lees voor</button>
  <select id="v" aria-label="Stem"></select>
  <select id="s" aria-label="Snelheid">
    <option value="0.85">Langzaam</option><option value="1" selected>Normaal</option><option value="1.15">Sneller</option>
  </select>
</div>
<div class="n" id="n"></div>
<script>
const L = __LINES__;
const syn = window.speechSynthesis;
const b = document.getElementById('b'), sv = document.getElementById('v'), ss = document.getElementById('s'), nn = document.getElementById('n');
if (!syn) { document.getElementById('r').style.display = 'none'; nn.textContent = 'Voorlezen wordt door deze browser niet ondersteund.'; }
let voices = [], playing = false;
function fill() {
  voices = syn ? syn.getVoices() : [];
  const nl = voices.filter(v => /^nl/i.test(v.lang));
  const list = nl.length ? nl : voices;
  let saved = ''; try { saved = localStorage.getItem('bg_voice') || ''; } catch (e) {}
  sv.textContent = '';
  list.forEach(v => { const o = document.createElement('option'); o.value = v.name + '|' + v.lang; o.textContent = v.name; sv.appendChild(o); });
  if (saved) { for (const o of sv.options) if (o.value === saved) sv.value = saved; }
  if (!nl.length && voices.length) nn.textContent = 'Er is geen Nederlandse stem gevonden op dit toestel. Er wordt een andere stem gebruikt.';
}
if (syn) { fill(); syn.onvoiceschanged = fill; }
sv.addEventListener('change', () => { try { localStorage.setItem('bg_voice', sv.value); } catch (e) {} });
function reset() { playing = false; b.textContent = 'Lees voor'; }
b.addEventListener('click', () => {
  if (playing) { syn.cancel(); reset(); return; }
  syn.cancel(); playing = true; b.textContent = 'Stop';
  const v = voices.find(x => x.name + '|' + x.lang === sv.value);
  L.forEach((t, i) => {
    const u = new SpeechSynthesisUtterance(t);
    u.lang = v ? v.lang : 'nl-NL'; if (v) u.voice = v; u.rate = parseFloat(ss.value);
    if (i === L.length - 1) { u.onend = reset; u.onerror = reset; }
    syn.speak(u);
  });
});
window.addEventListener('pagehide', () => { if (syn) syn.cancel(); });
</script>
"""


def tts(lines):
    lines = [l for l in lines if l and l.strip()]
    if not lines:
        return
    payload = json.dumps(lines, ensure_ascii=False).replace("</", "<\\/")
    page = TTS_HTML.replace("__LINES__", payload)
    if hasattr(st, "iframe"):
        st.iframe(page, height=100)
    else:  # oudere Streamlit-versies
        components.html(page, height=100)


# ---------------------------------------------------------------- navigatie
PAGES = ["Lezen", "Hoe voel je je?", "Psalmen", "Voorlezen", "Gebeden"]
ss = st.session_state


def goto(b, c, v1=None, v2=None):
    """Callback: open een gedeelte in het leesvenster."""
    n = len(BIBLE[b]["c"][c - 1])
    ss.sel_book = NAMES[b]
    ss.sel_ch = c
    ss.sel_v1 = v1 or 1
    ss.sel_v2 = v2 or n
    ss.last_pos = (NAMES[b], c)
    ss.page = "Lezen"


def open_button(ref, key):
    b, c, v1, v2 = ref
    st.button("Open in Lezen", key=key, on_click=goto, args=(b, c, v1, v2))


def show_passage(ref, key, title=None, why=None, open_btn=True):
    st.markdown(f"**{html.escape(title or label(ref))}**" + (f" <span class='note'>{html.escape(label(ref))}</span>" if title else ""),
                unsafe_allow_html=True)
    if why:
        st.caption(why)
    st.markdown(passage_html(ref), unsafe_allow_html=True)
    tts([t for _, t in verse_texts(ref)])
    if open_btn:
        open_button(ref, f"open_{key}")


# ---------------------------------------------------------------- pagina: lezen
def highlight(text, words):
    f = fold(text)
    mark = [False] * len(text)
    for w in words:
        i = f.find(w)
        while i != -1:
            for k in range(i, i + len(w)):
                mark[k] = True
            i = f.find(w, i + 1)
    out, buf, cur = [], "", False
    for ch, m in zip(text, mark):
        if m != cur:
            out.append(("<mark>" + html.escape(buf) + "</mark>") if cur else html.escape(buf))
            buf, cur = "", m
        buf += ch
    out.append(("<mark>" + html.escape(buf) + "</mark>") if cur else html.escape(buf))
    return "".join(out)


def page_lezen():
    ss.setdefault("sel_book", "Mattheüs")
    ss.setdefault("sel_ch", 4)
    ss.setdefault("sel_v1", 5)
    ss.setdefault("sel_v2", 9)
    ss.setdefault("last_pos", ("Mattheüs", 4))

    # waarden netjes houden voordat de keuzelijsten getekend worden
    b = IDX[ss.sel_book]
    nch = len(BIBLE[b]["c"])
    if ss.sel_ch > nch or ss.sel_ch < 1:
        ss.sel_ch = 1
    n = len(BIBLE[b]["c"][ss.sel_ch - 1])
    pos = (ss.sel_book, ss.sel_ch)
    if ss.last_pos != pos:
        ss.sel_v1, ss.sel_v2, ss.last_pos = 1, n, pos
    ss.sel_v1 = min(max(ss.sel_v1, 1), n)
    ss.sel_v2 = min(max(ss.sel_v2, ss.sel_v1), n)

    st.subheader("Kies een gedeelte")
    st.selectbox("Boek", NAMES, key="sel_book")
    c1, c2, c3 = st.columns(3)
    c1.selectbox("Hoofdstuk", list(range(1, nch + 1)), key="sel_ch")
    c2.selectbox("Van vers", list(range(1, n + 1)), key="sel_v1")
    c3.selectbox("Tot vers", list(range(ss.sel_v1, n + 1)), key="sel_v2")

    ref = (b, ss.sel_ch, ss.sel_v1, ss.sel_v2)
    st.divider()
    st.markdown(f"### {label(ref)}")
    st.markdown(passage_html(ref), unsafe_allow_html=True)

    pb, pc = (b, ss.sel_ch - 1) if ss.sel_ch > 1 else ((b - 1, len(BIBLE[b - 1]["c"])) if b > 0 else (None, None))
    nb, nc = (b, ss.sel_ch + 1) if ss.sel_ch < nch else ((b + 1, 1) if b < len(BIBLE) - 1 else (None, None))
    l, r = st.columns(2)
    l.button("← Vorig hoofdstuk", disabled=pb is None, on_click=goto, args=(pb, pc) if pb is not None else None, use_container_width=True)
    r.button("Volgend hoofdstuk →", disabled=nb is None, on_click=goto, args=(nb, nc) if nb is not None else None, use_container_width=True)
    tts([t for _, t in verse_texts(ref)])

    st.divider()
    with st.expander("Zoeken in de hele Bijbel", expanded=bool(ss.get("q"))):
        q = st.text_input("Zoek een woord of zin", key="q", placeholder="bijvoorbeeld: vrede, herder, vrees niet")
        if q and len(q.strip()) >= 2:
            words = fold(q.strip()).split()
            hits, total = [], 0
            for (hb, hc, hv, t, f) in search_index():
                if all(w in f for w in words):
                    total += 1
                    if len(hits) < 30:
                        hits.append((hb, hc, hv, t))
            if not total:
                st.info('Niets gevonden. De Statenvertaling gebruikt oudere woorden, bijvoorbeeld "vrees" en "goedertierenheid".')
            else:
                st.caption(f"{total} verzen gevonden" + (", de eerste 30 staan hieronder." if total > 30 else "."))
                for i, (hb, hc, hv, t) in enumerate(hits):
                    n2 = len(BIBLE[hb]["c"][hc - 1])
                    st.markdown(f"**{NAMES[hb]} {hc}:{hv}**", unsafe_allow_html=False)
                    st.markdown(f'<div class="snip">{highlight(t, words)}</div>', unsafe_allow_html=True)
                    st.button("Open", key=f"hit{i}", on_click=goto, args=(hb, hc, max(1, hv - 2), min(n2, hv + 2)))


# ---------------------------------------------------------------- pagina: gevoel
FEELINGS = {
    "Onzeker": ("Je hoeft niet alles te weten. Je mag vertrouwen dat je wordt vastgehouden.", ["Spreuken 3:5-6", "Jesaja 41:10", "Psalmen 139:1-5"]),
    "Bang": ("Angst hoort bij het leven. Deze teksten zeggen dat je er niet alleen voor staat.", ["Jesaja 41:10", "Psalmen 56:4-5", "Psalmen 27:1", "Johannes 14:27"]),
    "Verdrietig": ("Verdriet mag er zijn. God is dichtbij wie gebroken is.", ["Psalmen 34:19", "Mattheüs 5:4", "Psalmen 147:3", "Openbaring 21:4"]),
    "Boos": ("Boosheid is een gevoel, geen zonde. Deze teksten helpen om er wijs mee om te gaan.", ["Efeze 4:26-27", "Jakobus 1:19-20", "Spreuken 15:1"]),
    "Dankbaar": ("Fijn om stil te staan bij het goede.", ["Psalmen 103:1-5", "1 Thessalonicenzen 5:16-18", "Psalmen 107:1"]),
    "Eenzaam": ("Je bent nooit helemaal alleen. Er is Iemand die blijft.", ["Deuteronomium 31:8", "Mattheüs 28:20", "Psalmen 139:7-10", "Jesaja 43:1-2"]),
    "Moe": ("Rust is niet alleen een luxe. Het is ook een gave.", ["Mattheüs 11:28-30", "Jesaja 40:28-31", "Psalmen 121:1-8"]),
    "Bezorgd": ("Zorgen mag je neerleggen. Je hoeft ze niet alleen te dragen.", ["Mattheüs 6:25-34", "1 Petrus 5:7", "Filippenzen 4:6-7"]),
    "Schuldig": ("Vergeving is er echt, ook voor wat je zwaar op het hart ligt.", ["1 Johannes 1:9", "Psalmen 103:8-12", "Romeinen 8:1"]),
    "Blij": ("Mooi om te delen. Blijdschap mag je vieren.", ["Psalmen 118:24", "Filippenzen 4:4", "Romeinen 15:13", "Nehemia 8:10"]),
    "Twijfel": ("Twijfel is niet het einde van geloof. Ook in de Bijbel wordt er eerlijk getwijfeld.", ["Markus 9:24", "Hebreeën 11:1", "Jakobus 1:5-6", "Johannes 20:27-29"]),
    "Rouw": ("Gemis doet pijn. Deze teksten spreken van troost en hoop.", ["Psalmen 23:1-6", "Johannes 14:1-3", "Johannes 11:25-26", "Psalmen 34:19"]),
}
KEYWORDS = {
    "Onzeker": ["onzeker", "zelfvertrouwen", "durf niet", "weet niet wat ik moet"],
    "Twijfel": ["twijfel"],
    "Bang": ["bang", "angst", "angstig", "vrees", "schrik", "eng "],
    "Verdrietig": ["verdriet", "triest", "huil", "somber", "neerslachtig", "down"],
    "Boos": ["boos", "woede", "kwaad", "ergernis", "gefrustreerd", "irritat"],
    "Dankbaar": ["dankbaar", "bedank", "gezegend"],
    "Eenzaam": ["eenzaam", "alleen", "verlaten", "niemand"],
    "Moe": ["moe", "uitgeput", "overspannen", "burn"],
    "Bezorgd": ["bezorgd", "zorgen", "piekeren", "stress", "gespannen", "onrust"],
    "Schuldig": ["schuld", "spijt", "berouw", "geschaamd", "schaamte"],
    "Blij": ["blij", "vrolijk", "gelukkig", "vreugde"],
    "Rouw": ["rouw", "overleden", "verlies", "gemis", "afscheid", "gestorven"],
}
CRISIS = re.compile(
    r"zelfmoord|suicid|niet meer (wil )?leven|dood willen|dood wil|mezelf (iets )?aandoen|er een eind aan maken|einde aan (mijn|het) leven",
    re.I,
)


def match_feeling(text):
    low = text.lower() + " "
    for name, keys in KEYWORDS.items():
        if any(k in low for k in keys):
            return name
    return None


def page_gevoel():
    st.subheader("Hoe voel je je?")
    st.caption("Kies een gevoel, of typ het in je eigen woorden. Je krijgt verzen uit de Bijbel die daarbij passen.")
    pick = st.pills("Kies een gevoel", list(FEELINGS), selection_mode="single", key="feel_pick", label_visibility="collapsed")
    txt = st.text_input("Of typ in je eigen woorden", key="feel_txt", placeholder="bijvoorbeeld: ik voel me onzeker over mijn werk")

    if txt and CRISIS.search(txt):
        st.markdown(
            '<div class="care"><b>Fijn dat je het zegt. Je hoeft dit niet alleen te dragen.</b><br>'
            "Praat er vandaag nog over met iemand die je vertrouwt, of met je huisarts. In Nederland kun je altijd, dag en nacht en gratis, "
            "bellen of chatten met 113 Zelfmoordpreventie: 0800-0113 (113.nl). Is er direct gevaar, bel dan 112.</div>",
            unsafe_allow_html=True,
        )

    feeling = None
    if txt.strip():
        feeling = match_feeling(txt)
        if not feeling and not CRISIS.search(txt):
            st.info("Ik herken dat gevoel niet uit de woorden. Kies hierboven een gevoel, of probeer andere woorden zoals onzeker, bang, moe of bezorgd.")
    elif pick:
        feeling = pick

    if feeling:
        zin, refs = FEELINGS[feeling]
        st.markdown(f"### Ik voel me {feeling.lower()}")
        st.write(zin)
        for i, s in enumerate(refs):
            st.divider()
            show_passage(R(s), f"f_{feeling}_{i}")


# ---------------------------------------------------------------- pagina: psalmen
def psalm_step(d):
    ss.psalm_n = min(150, max(1, ss.psalm_n + d))


def page_psalmen():
    st.subheader("Psalmen")
    ss.setdefault("psalm_n", 23)
    st.selectbox("Kies een psalm", list(range(1, 151)), key="psalm_n", format_func=lambda n: f"Psalm {n}")
    pb = IDX["Psalmen"]
    n = len(BIBLE[pb]["c"][ss.psalm_n - 1])
    ref = (pb, ss.psalm_n, 1, n)
    st.markdown(f"### {label(ref)}")
    st.markdown(passage_html(ref), unsafe_allow_html=True)
    l, r = st.columns(2)
    l.button("← Vorige psalm", disabled=ss.psalm_n <= 1, on_click=psalm_step, args=(-1,), use_container_width=True)
    r.button("Volgende psalm →", disabled=ss.psalm_n >= 150, on_click=psalm_step, args=(1,), use_container_width=True)
    tts([t for _, t in verse_texts(ref)])


# ---------------------------------------------------------------- pagina: voorlezen
READINGS = {
    "Ochtend": [("Elke morgen nieuw", "Klaagliederen 3:22-23"), ("Laat mij Uw goedertierenheid horen", "Psalmen 143:8"), ("Dit is de dag", "Psalmen 118:24")],
    "Avond": [("In vrede nederliggen", "Psalmen 4:8"), ("Schuilen bij de Allerhoogste", "Psalmen 91:1-6"), ("Mijn hulp is van de HEERE", "Psalmen 121:1-8")],
    "Vertrouwen": [("Vertrouw op den HEERE", "Spreuken 3:5-6"), ("De HEERE is mijn Herder", "Psalmen 23:1-6"), ("Nieuwe kracht", "Jesaja 40:28-31")],
    "Liefde": [("Het hoogste lied van de liefde", "1 Korinthe 13:4-7"), ("Zo lief heeft God de wereld", "Johannes 3:16-17"), ("Niets kan ons scheiden", "Romeinen 8:38-39")],
    "Dankbaarheid": [("Een lofzang", "Psalmen 100:1-5"), ("Loof den HEERE, mijn ziel", "Psalmen 103:1-5"), ("Dankt in alles", "1 Thessalonicenzen 5:16-18")],
    "Troost": [("Komt tot Mij", "Mattheüs 11:28-30"), ("God is ons een Toevlucht", "Psalmen 46:2-4"), ("Uw hart worde niet ontroerd", "Johannes 14:1-3"), ("Uit de diepten", "Psalmen 130:1-4")],
    "Kerst": [("De geboorte", "Lukas 2:1-7"), ("De herders en de engelen", "Lukas 2:8-14"), ("De herders gaan naar Bethlehem", "Lukas 2:15-20")],
}


def today():
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo("Europe/Amsterdam")).date()
    except Exception:
        return datetime.date.today()


def page_voorlezen():
    d = today()
    allr = [x for lst in READINGS.values() for x in lst]
    t, s = allr[d.timetuple().tm_yday % len(allr)]
    st.subheader("Tekst van vandaag")
    st.caption(f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}")
    show_passage(R(s), "dag", title=t)

    st.divider()
    st.subheader("Om voor te lezen")
    cat = st.pills("Moment of thema", list(READINGS), selection_mode="single", default="Ochtend", key="read_cat", label_visibility="collapsed")
    if cat:
        titles = [x[0] for x in READINGS[cat]]
        choice = st.radio("Kies een tekst", titles, key=f"read_{cat}")
        s2 = dict(READINGS[cat])[choice]
        show_passage(R(s2), f"r_{cat}", title=choice)


# ---------------------------------------------------------------- pagina: gebeden
PRAYERS = {
    "Ochtendgebed": "Heere, dank U voor deze nieuwe dag. Dank dat U mij vannacht hebt bewaard.\nLeid mij vandaag in alles wat ik doe en zeg. Geef mij wijsheid voor de keuzes die voor mij liggen en een open oog voor de mensen die ik tegenkom.\nHelp mij niet te vergeten dat U dichtbij bent, ook als ik het druk heb. Amen.",
    "Avondgebed": "Heere, de dag is voorbij. Dank U voor alles wat goed was.\nVergeef mij waar ik tekortgeschoten ben en help mij los te laten wat ik niet kan veranderen.\nBewaar mij en de mensen van wie ik hou in de nacht. Geef rust en een goede slaap. Amen.",
    "Als ik onzeker ben": "God, ik voel me onzeker en weet niet goed welke kant ik op moet.\nU kent mij en U weet wat ik nodig heb. Geef mij vertrouwen dat U mij vasthoudt, ook als ik het overzicht kwijt ben.\nLaat mij stap voor stap zien wat het volgende is. Amen.",
    "Bij zorgen": "Vader, mijn gedachten draaien rond en mijn zorgen voelen groot.\nIk leg ze nu bij U neer, één voor één. U zorgt voor mij.\nGeef mij een vrede die ik zelf niet kan maken, en kracht voor vandaag. Amen.",
    "Dankgebed": "Heere God, dank U voor het leven, voor de mensen om mij heen, voor eten, een dak boven mijn hoofd en veiligheid.\nLeer mij zien hoeveel goeds U geeft, ook in kleine dingen. Amen.",
    "Voor mijn gezin": "Heere, ik bid voor mijn gezin en voor de kinderen van wie ik hou.\nBewaar hen, geef hen goede vrienden en een zacht hart, en laat hen merken dat U van hen houdt.\nHelp mij om hen goed nabij te zijn. Amen.",
}
TAFEL = {
    "Voor het eten": {
        "Kort": "Heere, dank U voor dit eten. Zegen het en zegen ons. Amen.",
        "Gewoon": "Heere God, wij danken U voor het eten en drinken dat U ons geeft.\nZegen deze maaltijd en allen die eraan zitten.\nDenk aan wie vandaag honger heeft. Amen.",
        "Uitgebreid": "Hemelse Vader, dank U voor deze maaltijd en voor de handen die het klaargemaakt hebben.\nU geeft ons elke dag ons brood.\nZegen ons eten en drinken, en geef ons de kracht om te delen met wie tekortkomt. Wees bij ons aan tafel. Amen.",
        "Voor kinderen": "Lieve Heer, dank U wel voor ons eten.\nFijn dat we samen aan tafel zitten. Amen.",
    },
    "Na het eten": {
        "Kort": "Heere, dank U voor het eten. Amen.",
        "Gewoon": "Heere God, wij danken U voor deze maaltijd.\nGeef ons kracht om te doen wat goed is, en blijf bij ons de rest van de dag. Amen.",
        "Uitgebreid": "Barmhartige God, wij danken U voor wat wij gegeten en gedronken hebben.\nDank voor ons gezin en onze vrienden, en voor al het goede dat U geeft.\nZegen wie vandaag alleen eten of niets hebben. Wees ons nabij. Amen.",
    },
}
TAFEL_VERZEN = ["Psalmen 136:1", "Psalmen 145:15-16", "Psalmen 107:1"]


def show_prayer(text):
    body = "<br>".join(html.escape(x) for x in text.split("\n"))
    st.markdown(f'<div class="prayer">{body}</div>', unsafe_allow_html=True)
    tts(text.split("\n"))


def page_gebeden():
    st.subheader("Gebeden")
    st.caption("Korte gebeden voor verschillende momenten. Ze zijn nieuw geschreven en niet uit een kerkelijk gebedenboek. Pas ze gerust aan.")
    options = ["Onze Vader"] + list(PRAYERS)
    choice = st.selectbox("Kies een gebed", options, key="pray_choice")
    if choice == "Onze Vader":
        st.caption("Het gebed dat Jezus leerde, Mattheüs 6:9-13")
        ref = R("Mattheüs 6:9-13")
        st.markdown(passage_html(ref), unsafe_allow_html=True)
        tts([t for _, t in verse_texts(ref)])
    else:
        show_prayer(PRAYERS[choice])

    st.divider()
    st.subheader("Tafelgebeden")
    when = st.radio("Wanneer", list(TAFEL), horizontal=True, key="tafel_when", label_visibility="collapsed")
    variants = list(TAFEL[when]) + (["Bijbeltekst bij tafel"] if when == "Voor het eten" else [])
    v = st.selectbox("Kies een gebed", variants, key=f"tafel_{when}")
    if v == "Bijbeltekst bij tafel":
        s = st.selectbox("Kies een tekst", TAFEL_VERZEN, key="tafel_vers")
        ref = R(s)
        st.markdown(passage_html(ref), unsafe_allow_html=True)
        tts([t for _, t in verse_texts(ref)])
    else:
        show_prayer(TAFEL[when][v])


# ---------------------------------------------------------------- start
st.title("Bijbel Gids")
st.caption("Lezen, begrijpen en tot rust komen · Statenvertaling")
ss.setdefault("page", PAGES[0])
st.radio("Onderdeel", PAGES, horizontal=True, key="page", label_visibility="collapsed")
st.divider()

{
    "Lezen": page_lezen,
    "Hoe voel je je?": page_gevoel,
    "Psalmen": page_psalmen,
    "Voorlezen": page_voorlezen,
    "Gebeden": page_gebeden,
}[ss.page]()

st.divider()
st.markdown('<div class="note">Bijbeltekst: Statenvertaling (publiek domein). Gebeden zijn nieuw geschreven.</div>', unsafe_allow_html=True)
