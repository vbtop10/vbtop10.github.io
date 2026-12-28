"""Brasil: relatórios em PDF publicados pela CBV na página de súmulas"""
import io, logging, re
import pdfplumber
from bs4 import BeautifulSoup
from . import brasil_impresso
from .comum import baixar, tentar, limpo, titulo, do_bloco16, hoje, CONFIG

logging.getLogger("pdfminer").setLevel(logging.ERROR)
TIMES = {"GMT": "Minas", "DPC": "Praia Clube", "SRJ": "Sesc Flamengo", "OVC": "Osasco", "SVB": "Sesi Bauru",
         "FFC": "Fluminense", "ECP": "Pinheiros", "MEC": "Mackenzie", "BVC": "Barueri", "BRB": "Brasília",
         "SSV": "Maringá", "BRU": "Brusque"}


def ler_pdf(conteudo):
    """Devolve as duas listas de jogadoras, na ordem do relatório (mandante, visitante)."""
    grupos = [[]]
    with pdfplumber.open(io.BytesIO(conteudo)) as pdf:
        pag = pdf.pages[0]
        if not pag.chars:                       # relatório impresso: as letras viraram desenhos
            return brasil_impresso.ler(pag)
        caixas = [r for r in pag.rects if 9 < r["width"] < 10.5 and 160 < r["x0"] < 225]
        linhas = {}
        for w in pag.extract_words():
            linhas.setdefault(next((y for y in linhas if abs(y - w["top"]) < 3), w["top"]), []).append(w)
        for y in sorted(linhas):
            ws = sorted(linhas[y], key=lambda w: w["x0"])
            if ws[0]["text"].lower().endswith("otal"):
                grupos.append([])
                continue
            esq = [w["text"] for w in ws if w["x0"] < 160]
            dirt = [w["text"] for w in ws if w["x0"] > 226]
            if len(dirt) != 17 or not esq or not re.fullmatch(r"\d{1,2}", esq[0]):
                continue
            libero = len(esq) > 2 and esq[1] == "L"
            zonas = [0] * 5
            for w in ws:
                if 160 < w["x0"] < 226 and w["text"].isdigit():
                    zonas[min(4, round((w["x0"] - 169) / 11.35))] = int(w["text"])
            sets = {round((c["x0"] - 166) / 11.35) for c in caixas if abs(c["top"] - y) < 6}
            grupos[-1].append(do_bloco16(dirt[1:], zonas, sets=len(sets), id=None, numero=int(esq[0]),
                                         nome=titulo(" ".join(esq[2 if libero else 1:])), libero=libero))
    grupos = [g for g in grupos if g]
    return grupos if len(grupos) == 2 else None


def lista_jogos(html):
    for li in BeautifulSoup(html, "lxml").find_all("li"):
        a = next((x for x in li.select('a[href$=".pdf"]')
                  if re.search(r"/\d{4}-\d\d-\d\d-[^/]+\.pdf$", x["href"])), None)
        m = re.search(r"(\d\d)/(\d\d)/(\d{4})", li.get_text(" "))
        if not a or not m or li.find("li"):
            continue
        siglas = [limpo(s.get_text()) for s in li.find_all("span") if not s.find("span")]
        siglas = [s for s in siglas if re.fullmatch(r"[A-Z]{3}", s)]
        jid = re.search(r"/matches/(\d+)", a["href"]).group(1)
        yield jid, f"{m[3]}-{m[2]}-{m[1]}", a["href"], siglas[:2]


def coletar(feitos):
    for jid, data, url, siglas in lista_jogos(baixar(CONFIG["ligas"]["BR"]["fonte"])):
        if jid in feitos or data >= hoje() or len(siglas) != 2:
            continue
        g = tentar(url, lambda: ler_pdf(baixar(url, binario=True)))
        if not g:
            print(f"  relatório não lido: {url}", flush=True)
        else:
            yield {"id": jid, "data": data, "url": url,
                   "times": [{"time": TIMES.get(s, s), "jogadoras": js} for s, js in zip(siglas, g)]}


def posicoes():
    return {}
