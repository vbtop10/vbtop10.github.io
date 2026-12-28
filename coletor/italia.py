"""Itália: tabellini da Lega Volley Femminile"""
import re
from datetime import datetime
from bs4 import BeautifulSoup
from .comum import baixar, tentar, limpo, do_bloco16, CONFIG

URL = "https://ww5.legavolleyfemminile.it/TabellinoGara_i.asp?IdGara={}"
TIMES = {"Conegliano": "Conegliano", "Scandicci": "Scandicci", "Milano": "Milano", "Chieri": "Chieri", "Novara": "Novara",
         "Vallefoglia": "Vallefoglia", "Bergamo": "Bergamo", "Uyba": "Busto Arsizio", "Macerata": "Macerata",
         "Firenze": "Firenze", "Cuneo": "Cuneo", "Brescia": "Brescia", "Talmassons": "Talmassons", "Omag": "Omag",
         "Perugia": "Perugia"}


def nome_time(t):
    return next((v for k, v in TIMES.items() if k.lower() in t.lower()), t)


def nome_jogadora(bruto, codigo):
    """'Cucu Bianca Gabriela' + 'CUC-BIA-01' -> 'Bianca Gabriela Cucu'"""
    p = re.sub(r"\((L|C|K)\)", "", bruto).split()
    ini = codigo.split("-")[1].lower() if codigo.count("-") >= 2 else ""
    corte = next((i for i in range(1, len(p)) if ini and p[i].lower().startswith(ini[:3])), 1 if len(p) == 2 else None)
    return " ".join(p[corte:] + p[:corte]) if corte else " ".join(p)


def ler_jogo(html):
    sopa = BeautifulSoup(html, "lxml")
    m = re.search(r"\b(\d{1,2}/\d{1,2}/20\d\d)\b", sopa.get_text(" "))
    times = []
    for tab in sopa.select("table.Tabellino4"):
        linhas = tab.find_all("tr")
        jogadoras = []
        for tr in linhas[2:]:
            tds = tr.find_all("td")
            cel = [limpo(c.get_text(" ")) for c in tds]
            cod = re.search(r"Atleta=([\w'-]+)", str(tr))
            if not cod or len(cel) != 23:
                continue
            z = cel[2:7]
            jogadoras.append(do_bloco16(
                cel[7:], [int(x) if x.isdigit() else 0 for x in z], sets=sum(1 for x in z if x),
                id=cod.group(1), nome=nome_jogadora(cel[1], cod.group(1)), libero="(L)" in cel[1]))
        times.append({"time": nome_time(limpo(linhas[0].find(["th", "td"]).get_text(" "))), "jogadoras": jogadoras})
    if not m or len(times) != 2 or not any(j["at_tot"] for t in times for j in t["jogadoras"]):
        return None
    return {"data": datetime.strptime(m.group(1), "%d/%m/%Y").date().isoformat(), "times": times}


def coletar(feitos):
    c = CONFIG["ligas"]["IT"]
    vazios = 0
    for jid in range(c["primeiro_jogo"], c["primeiro_jogo"] + c["total_jogos"]):
        if str(jid) in feitos:
            vazios = 0
            continue
        url = URL.format(jid)
        jogo = tentar(url, lambda: ler_jogo(baixar(url, codificacao="windows-1252")))
        if not jogo:
            vazios += 1
            if vazios >= 14:      # duas rodadas seguidas sem jogo: chegou ao futuro
                break
            continue
        vazios = 0
        yield {"id": str(jid), "url": url, **jogo}


def posicoes():
    return {}
