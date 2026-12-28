"""EUA: lovb.com (os números vêm em JSON dentro da página)"""
import json, re
from bs4 import BeautifulSoup
from .comum import baixar, tentar, aparicao, hoje, CONFIG

BASE = "https://www.lovb.com"
POS = {"Outside Hitter": "P", "Opposite": "O", "Opposite Hitter": "O", "Middle Blocker": "C", "Libero": "L", "Setter": "V"}


def texto_embutido(html):
    partes = []
    for m in re.finditer(r'self\.__next_f\.push\((\[1,"[\s\S]*?"\])\)</script>', html):
        try:
            partes.append(json.loads(m.group(1))[1])
        except ValueError:
            pass
    return "".join(partes)


def ler_jogo(html):
    t = texto_embutido(html)
    i = t.find('"mainMatch":[')
    if i < 0:
        return None
    linhas, _ = json.JSONDecoder().raw_decode(t[i + len('"mainMatch":'):])
    adversarios = list(dict.fromkeys(l["opponent"]["name"] for l in linhas))
    if len(adversarios) != 2 or not any(l["attack_att"] for l in linhas):
        return None
    times = {n: [] for n in adversarios}
    for l in linhas:
        meu = next(n for n in adversarios if n != l["opponent"]["name"])
        slug = l["athlete"]["slug"]
        times[meu].append(aparicao(
            id=slug, nome=slug.replace("-", " ").title(), sets=l["sets_played"], lev=l["setting_assist"],
            sq_tot=l["serving_att"], sq_err=l["serving_e"], sq_pts=l["serving_ace"],
            rc_tot=l["reception_att"], rc_err=l["reception_error"], rc_pos=l["reception_made"], rc_perf=None,
            at_tot=l["attack_att"], at_err=l["attack_e"], at_blo=l["attack_b"], at_pts=l["attack_kills"],
            bk=l["block_blks"]))
    return [{"time": n, "jogadoras": js} for n, js in times.items()]


def coletar(feitos):
    c = CONFIG["ligas"]["US"]
    sopa = BeautifulSoup(baixar(BASE + c["calendario"]), "lxml")
    vistos = set()
    for a in sopa.select(f'a[href*="/{c["ano"]}/schedule/"]'):
        slug = a["href"].rstrip("/").split("/")[-1]
        m = re.match(r"(\d\d)(\d\d)(\d\d)-", slug)
        if not m or slug in vistos:
            continue
        vistos.add(slug)
        data = f"20{m[1]}-{m[2]}-{m[3]}"
        if slug in feitos or data >= hoje():
            continue
        url = f"{BASE}/{c['ano']}/schedule/{slug}"
        times = tentar(url, lambda: ler_jogo(baixar(url)))
        if times:
            yield {"id": slug, "data": data, "url": url, "times": times}


def ler_elenco(html):
    """A página de uma atleta traz nome e posição das colegas de time."""
    achados = {}
    for m in re.finditer(r'"slug":"([\w-]+)","firstName":"[^"]*","fullName":"([^"]*)"[^{}]*?"position":"([^"]*)"',
                         texto_embutido(html)):
        achados[m[1]] = (" ".join(m[2].split()), POS.get(m[3]))
    return achados


def posicoes(jogos=()):
    """Abre duas atletas por time, o que basta para cobrir o elenco inteiro."""
    out, nomes = {}, {}
    sopa = BeautifulSoup(baixar(BASE + CONFIG["ligas"]["US"]["calendario"]), "lxml")
    equipes = {}
    for j in jogos:
        for t in j["times"]:
            equipes.setdefault(t["time"], []).extend(x["id"] for x in t["jogadoras"])
    links = {re.search(r"/teams/([\w-]+)", a["href"]).group(1) for a in sopa.select('a[href*="/teams/"]')}
    for time, ids in equipes.items():
        chave_time = time.lower().replace(" ", "-")
        pag = next((l for l in links if chave_time in l), None)
        for slug in list(dict.fromkeys(ids))[:2]:
            if not pag:
                break
            for s, (nome, pos) in ler_elenco(baixar(f"{BASE}/teams/{pag}/athletes/{slug}")).items():
                nomes[s] = nome
                if pos:
                    out[s] = pos
    return out, nomes
