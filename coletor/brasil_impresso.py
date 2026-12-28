"""Brasil: relatórios "impressos em PDF", em que cada letra virou um desenho.
Só os algarismos são reconhecidos, pelo formato. A leitura só vale se a soma das
jogadoras bater com a linha de totais do próprio relatório."""
from .comum import do_bloco16

# centro do último algarismo de cada coluna, na ordem de do_bloco16 (None = coluna que não usamos)
COLUNAS = {3: 319.8, 4: 336, 5: 353, 6: 379, 7: 393.5, 8: 412, 9: 436, 10: 469, 11: 483, 12: 499.3, 13: 518.5,
           14: 535, 15: 560.7}
CONFERIR = (3, 4, 5, 6, 7, 10, 11, 12, 13, 15)


def _algarismo(c, furos):
    n, larg = len(c["pts"]), c["x1"] - c["x0"]
    if len(furos) == 2:
        return 0 if n < 26 else 8
    if len(furos) == 1:
        f = furos[0]
        if len(f["pts"]) <= 6:
            return 4
        return 6 if (f["top"] + f["bottom"]) / 2 > (c["top"] + c["bottom"]) / 2 else 9
    if larg < 2.7 and n <= 12:
        return 1
    if n <= 16:
        return 7
    if n > 44:
        return 3
    topo = [x for x, y in c["pts"] if y - c["top"] < 0.2]      # o 5 tem a barra de cima reta
    return 5 if max(topo) - min(topo) > 1.7 else 2


def _sem_repetir(curvas):
    """No negrito cada letra é desenhada três vezes: fica o traço mais simples."""
    out = []
    for c in sorted(curvas, key=lambda c: len(c["pts"])):
        if not any(abs(c["x0"] + c["x1"] - o["x0"] - o["x1"]) < 1.6 and abs(c["top"] + c["bottom"] - o["top"] - o["bottom"]) < 1.6
                   for o in out):
            out.append(c)
    return out


def _algarismos(pag):
    letras = _sem_repetir(c for c in pag.curves if 4.9 < c["height"] < 5.9 and 1.5 < c["width"] < 4.4)
    miudos = _sem_repetir(c for c in pag.curves if 1.2 < c["height"] < 3 and 0.8 < c["width"] < 2.6)
    saida = []
    for c in letras:
        furos = [f for f in miudos if f["x0"] > c["x0"] and f["x1"] < c["x1"] and f["top"] > c["top"] and f["bottom"] < c["bottom"]]
        saida.append(((c["x0"] + c["x1"]) / 2, (c["top"] + c["bottom"]) / 2, _algarismo(c, furos)))
    return saida


def _numeros(alg):
    """Junta algarismos vizinhos: [(centro do último, valor)]"""
    out = []
    for x, _, d in sorted(alg):
        if out and x - out[-1][0] < 5.6:
            out[-1] = (x, out[-1][1] * 10 + d)
        else:
            out.append((x, d))
    return out


def _colunas(alg):
    v = [0] * 16
    for x, n in _numeros([a for a in alg if a[0] > 308]):
        col = min(COLUNAS, key=lambda k: abs(COLUNAS[k] - x))
        if abs(COLUNAS[col] - x) > 5:
            raise ValueError(f"número fora de coluna em {x:.0f}")
        v[col] = n
    return v


def ler(pag):
    alg = _algarismos(pag)
    faixas = sorted({round(r["top"], 1): r for r in pag.rects if r["width"] > 500 and 10.5 < r["height"] < 12.5}.values(),
                    key=lambda r: r["top"])
    grupos, fim = [], None
    negrito = [c for c in pag.curves if c["x0"] > 308 and 5.4 < c["height"] < 5.9 and c["width"] > 3.65]
    for f in faixas:
        if sum(f["top"] < (c["top"] + c["bottom"]) / 2 < f["bottom"] for c in negrito) > 8:      # linha de totais
            continue
        lin = [a for a in alg if f["top"] < a[1] < f["bottom"]]
        num = _numeros([a for a in lin if a[0] < 37])
        if len([a for a in lin if a[0] < 37]) != 2 or len(num) != 1:
            continue
        if fim is None or f["top"] - fim > 5:
            grupos.append([[], None])
        fim = grupos[-1][1] = f["bottom"]
        zonas, sets = [0] * 5, set()
        for x, n in _numeros([a for a in lin if 165 < a[0] < 224]):
            zonas[min(4, round((x - 171) / 11.35))] = n
        for r in pag.rects + pag.curves:
            if 9 < r["width"] < 10.8 and 160 < r["x0"] < 225 and f["top"] < (r["top"] + r["bottom"]) / 2 < f["bottom"]:
                sets.add(round((r["x0"] - 166) / 11.35))
        libero = any(37.5 < o["x0"] < 43.5 and o["height"] > 4 and o["x1"] < 45 and f["top"] < (o["top"] + o["bottom"]) / 2 < f["bottom"]
                     for o in pag.curves + pag.rects)
        grupos[-1][0].append((_colunas(lin), dict(zonas=zonas, sets=len(sets), id=None, numero=num[0][1], nome="", libero=libero)))
    if len(grupos) != 2:
        return None
    for js, base in grupos:
        total = _colunas([a for a in alg if base < a[1] < base + 11.5])
        soma = [sum(v[i] for v, _ in js) for i in range(16)]
        if [soma[i] for i in CONFERIR] != [total[i] for i in CONFERIR]:
            raise ValueError(f"as somas não batem com o total do relatório: {soma[3:]} e {total[3:]}")
        for i in (8, 9):            # porcentagens de recepção: o arredondamento permite pequena diferença
            if abs(sum(round(v[i] * v[6] / 100) for v, _ in js) - total[i] * total[6] / 100) > 3:
                raise ValueError("as porcentagens de recepção não batem com o total do relatório")
    return [[do_bloco16(v, **k) for v, k in js] for js, _ in grupos]
