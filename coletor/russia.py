"""Rússia: volley.ru (nomes convertidos para o alfabeto latino)"""
import re
from bs4 import BeautifulSoup
from .comum import baixar, tentar, limpo, do_bloco16, hoje, CONFIG

BASE = "https://volley.ru"
LETRAS = dict(zip("абвгдезийклмнопрстуфыэ", "a b v g d e z i y k l m n o p r s t u f y e".split()))
LETRAS.update({"ё": "yo", "ж": "zh", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ь": "",
               "ю": "yu", "я": "ya"})
TIMES = {"динамо м": "Dínamo Moscou", "динамо-ак барс": "Dínamo Kazan", "локомотив": "Lokomotiv Kaliningrado",
         "заречье-одинцово": "Zarechye Odintsovo", "уралочка-нтмк": "Uralochka", "ленинградка": "Leningradka",
         "протон": "Proton Saratov", "тулица": "Tulitsa", "енисей": "Yenisey", "корабелка": "Korabelka",
         "минчанка": "Minchanka", "омичка": "Omichka", "динамо-метар": "Dínamo Metar"}


def latim(t):
    t = re.sub(r"ия\b", "иа", t)
    out = "".join(LETRAS.get(c, LETRAS.get(c.lower(), c).capitalize() if c.lower() in LETRAS else c) for c in t)
    return out


def nome_time(t):
    t = limpo(t).lower()
    if t in TIMES:
        return TIMES[t]
    if t.startswith("динамо"):
        return "Dínamo Krasnodar"
    return latim(t).title()


def ler_jogo(html):
    sopa = BeautifulSoup(html, "lxml")
    m = re.match(r"(.+?) VS (.+?)\. Трансляция", sopa.title.get_text()) if sopa.title else None
    tab = sopa.select_one("table.ts-table")
    if not m or not tab:
        return None
    grupos, atual = [], None
    for tr in tab.find_all("tr"):
        cel = [limpo(c.get_text(" ")) for c in tr.find_all(["td", "th"])]
        texto = " ".join(cel)
        if "Партия Очки Подача" in texto:      # cabeçalho de um time
            atual = []
            grupos.append(atual)
            continue
        if atual is None or len(cel) != 23 or not re.match(r"\d", cel[0]):
            continue
        rotulo = f" {cel[0]} {cel[1]} "
        libero = bool(re.search(r"\s[LЛ]\s", rotulo))
        p = re.sub(r"\s[LЛ]\s|\d", " ", rotulo).split()
        z = cel[2:7]
        atual.append(do_bloco16(
            cel[7:], [int(x) if x.isdigit() else 0 for x in z], sets=sum(1 for x in z if x.isdigit() or x == "*"),
            id=None, nome=latim(" ".join(p[1:] + p[:1])), libero=libero))
    if len(grupos) != 2:
        return None
    return {"nomes": [nome_time(m.group(1)), nome_time(m.group(2))], "grupos": grupos}


def coletar(feitos):
    """O calendário só mostra jogos passados quando se abre cada rodada."""
    camp = CONFIG["ligas"]["RU"]["campeonato"]
    for rodada in range(1, 61):
        sopa = BeautifulSoup(baixar(f"{BASE}/calendar/{camp}/allgames?round={rodada}&showgames=-1"), "lxml")
        cartoes = sopa.select("a.ginfo-card")
        jogados = 0
        for a in cartoes:
            jid = a["href"].rstrip("/").split("/")[-1]
            m = re.search(r"(\d\d)\.(\d\d)\.(\d{4})", a.select_one(".ginfo__datetime").get_text())
            placar = limpo(a.select_one(".ginfo-data__score").get_text())
            if not m or not placar:
                continue
            data = f"{m[3]}-{m[2]}-{m[1]}"
            if data >= hoje():
                continue
            jogados += 1
            if jid in feitos:
                continue
            url = f"{BASE}/games/{jid}"
            jogo = tentar(url, lambda: ler_jogo(baixar(url)))
            if jogo:
                yield {"id": jid, "data": data, "url": url,
                       "times": [{"time": n, "jogadoras": g} for n, g in zip(jogo["nomes"], jogo["grupos"])]}
        if not jogados:
            break


def posicoes():
    return {}
