"""Funções usadas por todos os leitores."""
import json, re, time, unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import requests

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
AGENTE = "RankingVoleiFas/1.0 (projeto de fa, sem fins lucrativos)"
_s = requests.Session()
_s.headers["User-Agent"] = AGENTE
_robots = {}

CAMPOS = ["sq_tot", "sq_err", "sq_pts", "rc_tot", "rc_err", "rc_pos", "rc_perf",
          "at_tot", "at_err", "at_blo", "at_pts", "bk"]


class Bloqueado(Exception):
    pass


def _permitido(url):
    """Respeita o robots.txt de cada site."""
    p = urlparse(url)
    if p.netloc not in _robots:
        rp = RobotFileParser()
        try:
            r = _s.get(f"{p.scheme}://{p.netloc}/robots.txt", timeout=30)
        except requests.RequestException as e:
            raise RuntimeError(f"não consegui ler o robots.txt de {p.netloc}: {e}")
        if r.status_code >= 500:
            raise RuntimeError(f"robots.txt de {p.netloc} fora do ar ({r.status_code})")
        rp.parse(r.text.splitlines() if r.ok else [])
        _robots[p.netloc] = rp
    return _robots[p.netloc].can_fetch(AGENTE, url)


def baixar(url, binario=False, codificacao=None, dados=None):
    if not _permitido(url):
        raise Bloqueado(f"robots.txt não permite: {url}")
    erro = None
    for tentativa in range(3):
        time.sleep(CONFIG["pausa_segundos"] * (1 + 3 * tentativa))
        try:
            r = _s.get(url, timeout=45) if dados is None else _s.post(url, json=dados, timeout=45)
        except requests.RequestException as e:
            erro = e
            continue
        if r.status_code in (401, 403, 429):
            raise Bloqueado(f"o site recusou o acesso ({r.status_code}): {url}")
        if r.status_code >= 500:
            erro = f"erro {r.status_code}"
            continue
        r.raise_for_status()
        if binario:
            return r.content
        r.encoding = codificacao or r.encoding or "utf-8"
        return r.text
    raise RuntimeError(f"falha ao abrir {url}: {erro}")


_seguidas = 0


def tentar(rotulo, funcao):
    """Lê uma partida. Se só ela tiver problema, pula e tenta de novo na próxima semana."""
    global _seguidas
    try:
        r = funcao()
    except Bloqueado:
        raise
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            return None                     # página ainda não existe
        erro = e
    except Exception as e:
        erro = e
    else:
        _seguidas = 0
        return r
    _seguidas += 1
    print(f"  partida pulada ({rotulo}): {type(erro).__name__}: {str(erro)[:150]}", flush=True)
    if _seguidas >= 5:                      # não é uma partida, é o site
        _seguidas = 0
        raise RuntimeError(f"5 partidas seguidas com erro, a última: {erro}")
    return None


def num(t):
    t = re.sub(r"[%()+\s]", "", str(t or ""))
    if t in ("", ".", "-", "*"):
        return 0
    return int(float(t.replace(",", ".")))


def contagem(pct, total):
    return round(num(pct) * total / 100)


def limpo(t):
    return re.sub(r"\s+", " ", t or "").strip()


def chave(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


MINUSC = {"de", "da", "do", "dos", "das", "e", "di", "del", "van"}
SIGLAS = {"BRB", "F.C.", "E.C.", "RJ", "NTMK", "THY"}


def titulo(t):
    out = []
    for i, p in enumerate(limpo(t).split(" ")):
        if p in SIGLAS:
            out.append(p)
        elif i and p.lower() in MINUSC:
            out.append(p.lower())
        else:
            out.append("-".join(x[:1].upper() + x[1:].lower() for x in p.split("-")))
    return " ".join(out)


def aparicao(**k):
    """Uma jogadora em uma partida. zonas = rotação inicial por set (0 = entrou depois)."""
    base = {c: 0 for c in CAMPOS}
    base.update(libero=False, zonas=[], sets=0, lev=None)
    base.update(k)
    return base


def do_bloco16(v, zonas, **k):
    """Itália, Rússia e Brasil usam a mesma ordem de 16 colunas:
    pontos(3) saque(3) recepção(4) ataque(5) bloqueio(1)"""
    rc = num(v[6])
    a = aparicao(zonas=zonas, sq_tot=num(v[3]), sq_err=num(v[4]), sq_pts=num(v[5]),
                 rc_tot=rc, rc_err=num(v[7]), rc_pos=contagem(v[8], rc), rc_perf=contagem(v[9], rc),
                 at_tot=num(v[10]), at_err=num(v[11]), at_blo=num(v[12]), at_pts=num(v[13]), bk=num(v[15]), **k)
    if not a["sets"] and any(a[c] for c in CAMPOS):
        a["sets"] = 1
    return a


def hoje():
    return date.today().isoformat()
