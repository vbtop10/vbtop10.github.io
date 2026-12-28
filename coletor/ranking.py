"""Transforma as partidas em notas e nos top 10 da temporada e da semana."""
from collections import defaultdict
from datetime import date, timedelta
from math import floor
from statistics import pstdev
from .comum import CAMPOS, CONFIG

# indicador: (numerador, denominador). Em todos, quanto maior, melhor.
METRICAS = {
    "ef_at": (lambda s: s["at_pts"] - s["at_err"] - s["at_blo"], "at_tot"),
    "ef_rc": (lambda s: s["rc_pos"] - s["rc_err"], "rc_tot"),
    "bloqueio": (lambda s: s["bk"], "sets"),
    "saque": (lambda s: s["sq_pts"] - s["sq_err"], "sq_tot"),
    "ef_time": (lambda s: s["ti_sal"], "ti_tot"),
}
ATACANTES = "POC"                # o ranking "Todas" junta só estas posições
SOMAVEIS = CAMPOS + ["sets", "ti_sal", "ti_tot"]
MINIMO_DE_JOGADORAS = 4


def segunda(d):
    d = date.fromisoformat(d)
    return d - timedelta(days=d.weekday())


def somar(lista):
    s = {}
    for c in SOMAVEIS:
        v = [x[c] for x in lista]
        s[c] = None if any(i is None for i in v) else sum(v)
    return s


def arred(x, casas):
    """Arredondamento de calculadora (0,05 sobe). O site calcula com os números que mostra."""
    return floor(x * 10 ** casas + 0.5 + 1e-7) / 10 ** casas


def valor(m, s):
    num, den = METRICAS[m]
    return arred(num(s) / s[den], 2 if m == "bloqueio" else 3) if s[den] else None      # 0,403 = 40,3%


def diferenca(m, s, media):
    v = valor(m, s)
    return 0 if v is None else v - media


def medir(todas, blocos, pesos):
    """Régua de cada indicador: [média da liga, diferença típica entre as jogadoras]."""
    regua = {}
    if len(blocos) < MINIMO_DE_JOGADORAS:
        return regua
    for m in pesos:
        media = valor(m, todas)
        if media is None:
            continue
        tipica = arred((sum(diferenca(m, s, media) ** 2 for s in blocos) / len(blocos)) ** .5, 4)
        if tipica:
            regua[m] = [media, tipica]
    return regua


def notas_do_grupo(blocos, pesos, regua):
    """A conta do site, igual à explicada na página.

    pontos = 50 + 20 x (valor - média da liga) / diferença típica
    nota   = média dos pontos com os pesos da posição. 50 é a média da liga."""
    total, notas = sum(pesos[m] for m in regua), {}
    for i, s in blocos.items():
        if regua:
            notas[i] = arred(sum(arred(arred(50 + 20 * diferenca(m, s, md) / tp, 1)
                                       * arred(100 * pesos[m] / total, 1) / 100, 2) for m, (md, tp) in regua.items()), 1)
    return notas, {i: {m: valor(m, s) for m in pesos} for i, s in blocos.items()}


def bonus(cfg):
    """1 ponto por medalha de clubes do país nas edições do Mundial listadas em config.json."""
    b = dict.fromkeys(cfg["ligas"], 0)
    for ed in cfg["mundial_de_clubes"]:
        for m in ed["podio"]:
            if m["liga"] in b:
                b[m["liga"]] += 1
    return b


def periodo(aps, ate, cfg):
    """Notas da temporada (até a data) e de cada semana."""
    aps = [a for a in aps if date.fromisoformat(a["data"]) <= ate]
    bon = bonus(cfg)
    grupos, sem_time = defaultdict(list), defaultdict(set)
    for a in aps:
        grupos[a["liga"], a["pos"]].append(a)
        sem_time[a["liga"], a["time"]].add(segunda(a["data"]))
    temporada, semana, reguas = {}, defaultdict(dict), {}
    for (liga, pos), lista in grupos.items():
        pesos, minimo = cfg["pesos"][pos], cfg["minimo_semanal"][pos]
        por_j, por_s = defaultdict(list), defaultdict(lambda: defaultdict(list))
        for a in lista:
            por_j[a["chave"]].append(a)
            por_s[segunda(a["data"])][a["chave"]].append(a)
        cumpridas, semanas_ok = defaultdict(int), {}
        for sem, js in por_s.items():
            soma = {k: somar(l) for k, l in js.items()}
            semanas_ok[sem] = {k: s for k, s in soma.items() if all((s[c] or 0) >= v for c, v in minimo.items())}
            for k in semanas_ok[sem]:
                cumpridas[k] += 1
        # temporada: cumprir o mínimo em pelo menos 4 semanas e em metade das semanas em que o time jogou
        blocos = {k: somar(l) for k, l in por_j.items()
                  if cumpridas[k] >= cfg.get("minimo_de_semanas", 1) and 2 * cumpridas[k] >= len(sem_time[liga, l[-1]["time"]])}
        todas = somar(lista)
        # temporada: compara com as que se classificaram. semana: com todas as semanas já cumpridas na liga
        rg_t = medir(todas, list(blocos.values()), pesos)
        rg_s = medir(todas, [s for b in semanas_ok.values() for s in b.values()], pesos)
        reguas["temporada", liga, pos], reguas["semana", liga, pos] = rg_t, rg_s
        for destino, bl, rg in [(temporada, blocos, rg_t), *((semana[sem], b, rg_s) for sem, b in semanas_ok.items())]:
            notas, vals = notas_do_grupo(bl, pesos, rg)
            for k, n in notas.items():
                destino[k] = {"liga": n, "geral": n + bon[liga], "pos": pos, "lg": liga, "soma": bl[k], "val": vals[k]}
    return temporada, semana, reguas


def calcular(aps, ate, cfg=CONFIG):
    """aps: aparições já com liga, chave, pos, time, adv e data. ate: último domingo (date)."""
    aps = [a for a in aps if a["pos"] and date.fromisoformat(a["data"]) <= ate]
    if not aps:
        return None
    fim = ate - timedelta(days=6)                       # segunda da última semana
    temp, semanas, reguas = periodo(aps, ate, cfg)
    antes, _, _ = periodo(aps, ate - timedelta(days=7), cfg)

    def tabela(notas, escopo, pos):
        col = "geral" if escopo == "geral" else "liga"
        c = [(round(n[col], 1), k) for k, n in notas.items()
             if escopo in ("geral", n["lg"]) and (n["pos"] in ATACANTES if pos == "T" else pos == n["pos"])]
        return sorted(c, key=lambda x: (-x[0], x[1]))

    listas = {"temporada": {}, "semana": {}}
    for escopo in ["geral", *cfg["ligas"]]:
        for pos in ["T", *cfg["pesos"]]:
            ant = {k: p for p, (_, k) in enumerate(tabela(antes, escopo, pos), 1)}
            listas["temporada"].setdefault(escopo, {})[pos] = [
                {"k": k, "nota": n, "antes": ant.get(k)} for n, k in tabela(temp, escopo, pos)[:10]]
            listas["semana"].setdefault(escopo, {})[pos] = [
                {"k": k, "nota": n} for n, k in tabela(semanas.get(fim, {}), escopo, pos)[:10]]

    usadas = {x["k"] for v in listas.values() for e in v.values() for l in e.values() for x in l}
    jogos, nomes = defaultdict(list), {}
    for a in sorted(aps, key=lambda a: a["data"]):
        nomes[a["chave"]] = a
        if a["chave"] in usadas:
            jogos[a["chave"]].append(a)
    fichas = {}
    for k in usadas:
        l = jogos[k][::-1]
        ns = [semanas[s][k]["liga"] for s in sorted(semanas) if k in semanas[s]]
        fichas[k] = {"nome": l[0]["nome"], "time": l[0]["time"], "liga": l[0]["liga"], "pos": l[0]["pos"],
                     "oscila": round(pstdev(ns), 1) if len(ns) >= 4 else None,
                     "jogos": [[a["data"], a["adv"], a["url"], *[a[c] for c in SOMAVEIS]] for a in l]}
    rg = {"temporada": {}, "semana": {}}
    for (rot, liga, pos), r in reguas.items():
        rg[rot].setdefault(liga, {})[pos] = r
    # planilha com todas as que cumpriram o mínimo, para quem quiser refazer a conta
    planilha = []
    for nome, notas in (("temporada", temp), ("semana", semanas.get(fim, {}))):
        for k, n in sorted(notas.items(), key=lambda x: -x[1]["geral"]):
            planilha.append({"periodo": nome, "liga": n["lg"], "posicao": n["pos"], "jogadora": nomes[k]["nome"],
                             "time": nomes[k]["time"], **n["soma"],
                             **{f"ind_{m}": None if v is None else round(v, 5) for m, v in n["val"].items()},
                             "nota_na_liga": round(n["liga"], 2), "nota_todas_as_ligas": round(n["geral"], 2)})
    return {"semana": [fim.isoformat(), ate.isoformat()], "colunas": SOMAVEIS, "listas": listas, "reguas": rg,
            "bonus": bonus(cfg), "jogadoras": fichas, "_planilha": planilha}
