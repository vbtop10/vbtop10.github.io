"""Descobre a posição de cada jogadora.

Ordem de prioridade: posicoes_manuais.csv > posição publicada pela liga > dedução.
A dedução usa o rodízio inicial: quem joga na mesma posição começa em zonas opostas
(1-4, 2-5, 3-6). A dupla que mais recebe é a de ponteiras; das outras duas, a mais
desigual em ataques é levantadora + oposta; a que sobra é a de centrais.
"""
from collections import Counter, defaultdict

PARES = [(1, 4), (2, 5), (3, 6)]


def votos_do_time(jogadoras):
    votos = defaultdict(Counter)
    por_set = max((len(j["zonas"]) for j in jogadoras), default=0)
    for s in range(por_set):
        zona = {j["zonas"][s]: j for j in jogadoras if j["zonas"][s]}
        if set(zona) != {1, 2, 3, 4, 5, 6}:
            continue
        duplas = sorted(([zona[a], zona[b]] for a, b in PARES),
                        key=lambda d: d[0]["rc_tot"] + d[1]["rc_tot"], reverse=True)
        for j in duplas[0]:
            votos[j["chave"]]["P"] += 1
        centrais, com_lev = sorted(duplas[1:], key=lambda d: abs(d[0]["at_tot"] - d[1]["at_tot"]))
        lev, opo = sorted(com_lev, key=lambda x: x["at_tot"])
        votos[lev["chave"]]["V"] += 1
        votos[opo["chave"]]["O"] += 1
        for j in centrais:
            votos[j["chave"]]["C"] += 1
    return votos


def deduzir(jogos):
    votos, tot = defaultdict(Counter), defaultdict(Counter)
    for jogo in jogos:
        for t in jogo["times"]:
            for k, v in votos_do_time(t["jogadoras"]).items():
                votos[k].update(v)
            for j in t["jogadoras"]:
                if j["libero"]:
                    votos[j["chave"]]["L"] += 5
                tot[j["chave"]].update(rc=j["rc_tot"], at=j["at_tot"], lev=j["lev"] or 0)
    out = {k: v.most_common(1)[0][0] for k, v in votos.items()}
    for k, t in tot.items():             # reservas: só casos claros
        if k in out:
            continue
        if t["lev"] >= 20 and t["lev"] > t["at"]:
            out[k] = "V"
        elif t["rc"] >= 15 and t["at"] <= 2:
            out[k] = "L"
        elif t["rc"] >= 15 and t["at"] >= 15:
            out[k] = "P"
    return out
