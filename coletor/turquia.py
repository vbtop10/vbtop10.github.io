"""Turquia: sultanlar.volleystation.com"""
import re
from datetime import datetime
from bs4 import BeautifulSoup
from .comum import baixar, tentar, num, contagem, limpo, aparicao, titulo, hoje

BASE = "https://sultanlar.volleystation.com"
POS = {"outside hitter": "P", "opposite": "O", "middle blocker": "C", "libero": "L", "setter": "V"}
TIMES = {"BEŞİKTAŞ": "Beşiktaş", "VAKIFBANK": "VakıfBank", "FENERBAHÇE MEDICANA": "Fenerbahçe",
         "GALATASARAY DAIKIN": "Galatasaray", "ECZACIBAŞI PERON İSTANBUL": "Eczacıbaşı", "ZEREN SPOR": "Zeren",
         "TÜRK HAVA YOLLARI": "THY", "İLBANK": "İlbank", "ARAS KARGO": "Aras Kargo", "GÖZTEPE YUPPO": "Göztepe",
         "KUZEYBORU": "Kuzeyboru", "NİLÜFER BELEDİYESPOR EKER": "Nilüfer",
         "MANİSA BÜYÜKŞEHİR BELEDİYE SPOR": "Manisa", "SİNNADA HOTELS AFYON BLD. YÜNTAŞ": "Afyon"}


def ler_tabela(html):
    sopa = BeautifulSoup(html, "lxml")
    tab = sopa.select_one(".stats-table table")
    saida = []
    if not tab:
        return saida
    for tr in tab.select("tr"):
        link = tr.select_one('a[href*="/players/"]')
        cel = [limpo(c.get_text(" ")) for c in tr.find_all(["td", "th"])]
        if not link or len(cel) != 26:
            continue
        z = cel[2:7]
        v = cel[7:]
        rc = num(v[7])
        saida.append(aparicao(
            id=re.search(r"/players/(\d+)", link["href"]).group(1), nome=limpo(link.get_text()),
            libero=bool(tr.select_one(".libero")), zonas=[int(x) if x.isdigit() else 0 for x in z],
            sets=sum(1 for x in z if x),
            sq_tot=num(v[3]), sq_err=num(v[4]), sq_pts=num(v[5]),
            rc_tot=rc, rc_err=num(v[8]), rc_pos=contagem(v[9], rc), rc_perf=contagem(v[10], rc),
            at_tot=num(v[11]), at_err=num(v[12]), at_blo=num(v[13]), at_pts=num(v[14]), bk=num(v[17])))
    return saida


def lista_jogos():
    sopa = BeautifulSoup(baixar(BASE + "/en/results/"), "lxml")
    for dia in sopa.select(".day-group"):
        rot = limpo(dia.select_one(".day-label").get_text())
        data = datetime.strptime(rot.split(",")[0], "%d %B %Y").date().isoformat()
        for a in dia.select('a[href*="/matches/"]'):
            nomes = [limpo(n.get_text()) for n in a.select(".team .name")]
            yield re.search(r"(\d+)", a["href"]).group(1), data, nomes


def coletar(feitos):
    for jid, data, nomes in lista_jogos():
        if jid in feitos or data >= hoje() or len(nomes) != 2:
            continue
        url = f"{BASE}/en/matches/{jid}/"
        times = tentar(url, lambda: [{"time": TIMES.get(n, titulo(n)), "jogadoras": ler_tabela(baixar(url + s))}
                                     for n, s in zip(nomes, ("", "?stats_team=away"))])
        # números ainda não publicados: deixa para a próxima semana
        if times and all(any(j["at_tot"] for j in t["jogadoras"]) for t in times):
            yield {"id": jid, "data": data, "url": url, "times": times}


def posicoes():
    sopa = BeautifulSoup(baixar(BASE + "/en/players/"), "lxml")
    out = {}
    for a in sopa.select("a.player-personal-card"):
        p = a.select_one(".position")
        if p and limpo(p.get_text()) in POS:
            out[re.search(r"(\d+)", a["href"]).group(1)] = POS[limpo(p.get_text())]
    return out
