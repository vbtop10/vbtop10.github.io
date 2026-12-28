"""EUA: lovb.com (os números vêm em JSON dentro da página)"""
import json, re
from bs4 import BeautifulSoup
from .comum import baixar, tentar, limpo, aparicao, hoje, CONFIG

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
    """Página de elenco de um time: {atleta: (nome, posição)}"""
    achados = {}
    for tr in BeautifulSoup(html, "lxml").find_all("tr"):
        link, cel = tr.select_one('a[href*="/athletes/"]'), tr.find_all("td")
        if link and len(cel) > 1:
            nome = re.sub(r"^\d+\s*|\s*Founding Athlete$", "", limpo(cel[0].get_text(" ")))
            achados[link["href"].rstrip("/").split("/")[-1]] = (nome, POS.get(limpo(cel[1].get_text(" "))))
    return achados


def posicoes(jogos=()):
    """Uma página de elenco por time."""
    out, nomes = {}, {}
    sopa = BeautifulSoup(baixar(BASE + CONFIG["ligas"]["US"]["calendario"]), "lxml")
    times = {m.group(1) for a in sopa.select('a[href*="/teams/"]') if (m := re.search(r"/teams/([\w-]+)", a["href"]))}
    for time in sorted(times):
        for s, (nome, pos) in (tentar(time, lambda: ler_elenco(baixar(f"{BASE}/teams/{time}/roster"))) or {}).items():
            nomes[s] = nome
            if pos:
                out[s] = pos
    return out, nomes
