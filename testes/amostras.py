"""Remonta páginas com a mesma estrutura dos sites, usando números de jogos reais."""
import json
from pathlib import Path
A = Path(__file__).parent
L = lambda n: [l.split("|") for l in (A / n).read_text(encoding="utf-8").splitlines() if l]
TD = lambda cs: "".join(f"<td>{c}</td>" for c in cs)


def turquia(lado):
    out = ""
    for i, c in enumerate(L(f"turquia_{lado}.txt")):
        lib = c[1].endswith(" L")
        nome = c[1][:-2] if lib else c[1]
        out += (f"<tr><th>{c[0]}</th><td><a href='/en/players/{lado == 'fora' and 9 or 8}{c[0].zfill(3)}/'> {nome} </a>"
                f"{'<div class=libero>L</div>' if lib else ''}</td>{TD(c[2:])}</tr>")
    return f"<div class='stats-table active'><table><thead><tr><th>x</th></tr></thead>{out}</table></div>"


def italia():
    corpo, tab = "<title>x</title><td>8/11/2026 17:00</td>", ""
    for c in L("italia.txt"):
        if c[0].startswith("#"):
            corpo += tab + ("</table>" if tab else "")
            tab = f"<table class='Tabellino4'><tr><th colspan='2'> {c[0][2:]} </th><th colspan='5'>SET</th></tr><tr><td colspan='2'>c</td><th>1</th></tr>"
        else:
            tab += f"<tr><td>{c[1]}</td><td onclick=\"x('S.asp?Atleta={c[0]}&amp;Anno=1')\">{c[2]}</td>{TD(c[3:])}</tr>"
    return corpo + tab + "</table>"


def russia():
    out = ""
    for c in L("russia.txt"):
        out += ("<tr><th>Динамо</th><th>Партия</th><th>Очки</th><th>Подача</th></tr>" if c[0] == "#" else f"<tr>{TD(c)}</tr>")
    return f"<title>ДИНАМО М VS ДИНАМО-АК БАРС. Трансляция в матч центре.</title><table class='ts-table'>{out}</table>"


def eua():
    n = ["sets_played", "points", "attack_kills", "attack_e", "attack_b", "attack_att", "reception_made", "reception_error",
         "reception_att", "serving_ace", "serving_e", "serving_att", "block_blks", "defense_digs", "setting_assist"]
    m = [{"athlete": {"slug": c[0]}, "opponent": {"name": c[1]}, **dict(zip(n, map(int, c[2:])))} for c in L("eua.txt")]
    t = '19:{"boxScore":' + json.dumps({"mainMatch": m}, separators=(",", ":")) + "}"
    return "<script>self.__next_f.push(" + json.dumps([1, t], separators=(",", ":")) + ")</script>"
