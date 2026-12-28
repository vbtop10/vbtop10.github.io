"""China: site oficial da liga (league.volleyballchina.com), jogos, elencos e relatórios em PDF"""
import io, json, logging, re
from urllib.parse import quote
import pdfplumber
from pypinyin import lazy_pinyin
from .comum import baixar, tentar, limpo, titulo, do_bloco16, num, hoje, CONFIG

logging.getLogger("pdfminer").setLevel(logging.ERROR)
API = "https://league.volleyballchina.com/lsweb-website"
TIMES = {1: "Jiangsu", 2: "Xangai", 4: "Tianjin", 5: "Pequim", 6: "Shandong", 7: "Fujian", 8: "Henan", 18: "Zhejiang"}
FASES = ("常规赛", "季后赛")                                # fase regular e playoffs
POS = {"主攻": "P", "接应": "O", "副攻": "C", "二传": "V", "自由防守队员": "L", "自由人": "L"}
# sobrenomes que se leem de um jeito diferente do som comum da letra
SOBRENOMES = {"单": "shan", "解": "xie", "曾": "zeng", "仇": "qiu", "查": "zha", "朴": "piao", "任": "ren",
              "华": "hua", "盖": "ge", "尉": "yu", "区": "ou", "乐": "yue"}
COMPOSTOS = ("欧阳", "司徒", "上官", "诸葛", "司马", "夏侯", "慕容", "皇甫", "尉迟")


def nome_latino(n):
    """'吴梦洁' -> 'Wu Mengjie' (sobrenome primeiro, como Zhu Ting)"""
    n = re.sub(r"[（(].*?[）)]|\s", "", n or "")
    if not re.search(r"[\u4e00-\u9fff]", n):
        return titulo(n)
    corte = 2 if n[:2] in COMPOSTOS else 1
    som = lambda t: "".join(lazy_pinyin(t, v_to_u=True)).replace("ü", "yu")
    sobre = SOBRENOMES.get(n[:corte]) or som(n[:corte])
    return " ".join(p.capitalize() for p in (sobre, som(n[corte:])) if p)


def ler_pdf(conteudo):
    """As duas listas de jogadoras (mandante, visitante). A soma tem de bater com a linha de totais."""
    grupos, atual = [], []
    with pdfplumber.open(io.BytesIO(conteudo)) as pdf:
        pag = pdf.pages[0]
        caixas = [r for r in pag.rects if 8 < r["width"] < 9 and 135 < r["x0"] < 190]
        linhas = {}
        for w in pag.extract_words():
            linhas.setdefault(next((y for y in linhas if abs(y - w["top"]) < 3), w["top"]), []).append(w)
        for y in sorted(linhas):
            ws = sorted(linhas[y], key=lambda w: w["x0"])
            dirt = [re.sub(r"[﴾﴿()]", "", w["text"]).replace("‐", "-") for w in ws if w["x0"] > 200]
            dirt = [t for t in dirt if t]
            if ws[0]["text"] == "全队合计":
                if len(dirt) != 16:
                    raise ValueError("linha de totais em formato desconhecido")
                conferir(atual, dirt)
                grupos.append(atual)
                atual = []
                continue
            if len(dirt) != 17 or len(grupos) == 2 or not re.fullmatch(r"\d{1,2}", ws[0]["text"]) or ws[0]["x0"] > 40:
                continue
            letras = [w["text"] for w in ws[1:] if w["x0"] < 43]
            zonas = [0] * 5
            for w in ws:
                if 135 < w["x0"] < 200 and re.fullmatch(r"[1-6]", w["text"]):
                    zonas[min(4, round((w["x0"] - 142) / 11.33))] = int(w["text"])
            sets = {round((c["x0"] - 138.9) / 11.33) for c in caixas if abs(c["top"] - y) < 6}
            atual.append(do_bloco16(dirt[1:], zonas, sets=len(sets), numero=int(ws[0]["text"]), libero="L" in letras,
                                    nome=nome_latino("".join(w["text"] for w in ws if 43 <= w["x0"] < 135))))
    if len(grupos) != 2:
        raise ValueError("relatório em formato desconhecido")
    return grupos


def conferir(js, tot):
    for campo, col in (("sq_tot", 3), ("sq_err", 4), ("sq_pts", 5), ("rc_tot", 6), ("rc_err", 7),
                       ("at_tot", 10), ("at_err", 11), ("at_blo", 12), ("at_pts", 13), ("bk", 15)):
        falta = num(tot[col]) - sum(j[campo] for j in js)
        # um saque que cai entre duas jogadoras conta só para o time: até 2 recepções podem ficar sem dona
        if falta and not (campo in ("rc_tot", "rc_err") and 0 < falta <= 2):
            raise ValueError(f"soma de {campo} não bate com o total do time")


def lista_jogos():
    c = CONFIG["ligas"]["CN"]
    for fase in FASES:
        r = json.loads(baixar(f"{API}/match/vis/queryMatchInfo", dados={
            "startDate": c["inicio"], "endDate": c["fim"], "teamId": "", "isPagination": False,
            "teamSex": "woman", "stageName": fase, "groupId": ""}))
        if r.get("code") != 200:
            raise RuntimeError(f"a lista de jogos não abriu: {r.get('msg')}")
        for j in (r.get("data") or {}).get("records") or []:
            if j["homeTeamId"] in TIMES and j["awayTeamId"] in TIMES and j["matchStatus"] == "end" and j["reportFile"]:
                yield j["matchKey"], j["matchTime"][:10], quote(j["reportFile"], safe=":/%"), (j["homeTeamId"], j["awayTeamId"])


def coletar(feitos):
    for jid, data, url, ids in lista_jogos():
        if jid in feitos or data >= hoje():
            continue
        g = tentar(url, lambda: ler_pdf(baixar(url, binario=True)))
        if not g:
            continue
        for tid, js in zip(ids, g):
            for j in js:
                j["id"] = f"{tid}-{j['numero']}"
        yield {"id": jid, "data": data, "url": url,
               "times": [{"time": TIMES[t], "jogadoras": js} for t, js in zip(ids, g)]}


def ler_elenco(tid, dados):
    pos, nomes = {}, {}
    for a in dados.get("athleteInfo") or []:
        k = f"{tid}-{a['number']}"
        if POS.get(limpo(a["station"])):
            pos[k] = POS[limpo(a["station"])]
        if a["isForeignAid"]:
            nomes[k] = titulo(a["name"])                    # nome original da estrangeira
    return pos, nomes


def posicoes():
    pos, nomes = {}, {}
    for tid in TIMES:
        p, n = ler_elenco(tid, json.loads(baixar(f"{API}/team/queryTeamDetails/{tid}"))["data"])
        pos.update(p)
        nomes.update(n)
    return pos, nomes
