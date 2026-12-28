"""python -m coletor.main            coleta e recalcula
   python -m coletor.main --sem-coleta   só recalcula com o que já está em dados/"""
import csv, json, sys, traceback
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from . import brasil, italia, turquia, russia, eua, china
from .comum import RAIZ, CONFIG, chave
from .posicoes import deduzir
from .ranking import calcular

LEITORES = {"BR": brasil, "IT": italia, "TR": turquia, "RU": russia, "US": eua, "CN": china}
DADOS = RAIZ / "dados"


def ler(nome, padrao):
    p = DADOS / nome
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def gravar(nome, obj):
    DADOS.mkdir(exist_ok=True)
    (DADOS / nome).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def ler_csv(nome):
    with open(RAIZ / nome, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def coletar(liga):
    jogos = ler(f"{liga}.json", [])
    feitos = {j["id"] for j in jogos}
    novos = 0
    try:
        for jogo in LEITORES[liga].coletar(feitos):
            jogos.append(jogo)
            novos += 1
            print(f"  {liga} {jogo['data']} {jogo['times'][0]['time']} x {jogo['times'][1]['time']}", flush=True)
            if novos % 10 == 0:
                gravar(f"{liga}.json", jogos)
        if liga in ("TR", "US", "CN"):
            pub = eua.posicoes(jogos) if liga == "US" else LEITORES[liga].posicoes()
            pos, nomes = pub if isinstance(pub, tuple) else (pub, {})
            antigo = ler(f"{liga}_elenco.json", {"pos": {}, "nomes": {}})
            gravar(f"{liga}_elenco.json", {"pos": {**antigo["pos"], **pos}, "nomes": {**antigo["nomes"], **nomes}})
        estado = "ok"
    except Exception as e:                  # uma liga com problema não derruba as outras
        traceback.print_exc()
        estado = str(e)[:200]
    gravar(f"{liga}.json", jogos)
    print(f"{liga}: {novos} jogos novos, {len(jogos)} no total, situação: {estado}", flush=True)
    return estado


def preparar():
    """Junta as ligas em uma lista de aparições com chave, nome e posição definidos."""
    nomes_man = {(l["liga"], chave(l["nome_na_fonte"])): l["nome_no_site"] for l in ler_csv("nomes_manuais.csv")}
    pos_man = {(l["liga"], chave(l["time"]), chave(l["jogadora"])): l["posicao"].strip().upper()
               for l in ler_csv("posicoes_manuais.csv")}
    aps, sem_pos = [], []
    for liga in CONFIG["ligas"]:
        jogos = ler(f"{liga}.json", [])
        elenco = ler(f"{liga}_elenco.json", {"pos": {}, "nomes": {}})
        contagem_nomes = defaultdict(Counter)
        for jogo in jogos:
            for t in jogo["times"]:
                for j in t["jogadoras"]:
                    ident = j["id"] or (f"{chave(t['time'])}-{j['numero']}" if j.get("numero") is not None
                                        else f"{chave(t['time'])}-{chave(j['nome'])}")
                    j["chave"] = f"{liga}:{ident}"
                    if j["nome"]:           # relatórios impressos só trazem o número da camisa
                        contagem_nomes[j["chave"]][j["nome"]] += 1
        deduzidas = deduzir(jogos)
        carga = Counter()
        for jogo in jogos:
            for i, t in enumerate(jogo["times"]):
                adv = jogo["times"][1 - i]["time"]
                js = t["jogadoras"]
                ti_tot = sum(j["at_tot"] for j in js)
                ti_sal = sum(j["at_pts"] - j["at_err"] - j["at_blo"] for j in js)
                def posicao(j):
                    comuns = contagem_nomes[j["chave"]].most_common(1)
                    nome = comuns[0][0] if comuns else f"Camisa {j.get('numero')}"
                    nome = elenco["nomes"].get(j["id"] or "", nome)
                    nome = nomes_man.get((liga, chave(nome)), nome)
                    return nome, (pos_man.get((liga, chave(t["time"]), chave(nome)))
                                  or elenco["pos"].get(j["id"] or "") or deduzidas.get(j["chave"]))
                info = {j["chave"]: posicao(j) for j in js}
                levs = [j for j in js if info[j["chave"]][1] == "V"]
                titular = max(levs, key=lambda j: (j["lev"] or 0, sum(1 for z in j["zonas"] if z), j["sets"], j["sq_tot"]),
                              default=None)
                for j in js:
                    if not (j["sets"] or j["sq_tot"] or j["rc_tot"] or j["at_tot"]):
                        continue
                    nome, pos = info[j["chave"]]
                    carga[j["chave"]] += j["at_tot"] + j["rc_tot"]
                    if not pos:
                        sem_pos.append((liga, t["time"], nome, j["chave"]))
                    a = {k: v for k, v in j.items() if k not in ("zonas", "id", "numero", "libero", "lev")}
                    a.update(liga=liga, nome=nome, pos=pos, time=t["time"], adv=adv, data=jogo["data"], url=jogo["url"],
                             ti_tot=ti_tot if j is titular else 0, ti_sal=ti_sal if j is titular else 0)
                    aps.append(a)
    faltam = sorted({x for x in sem_pos if carga[x[3]] >= 30}, key=lambda x: -carga[x[3]])
    return aps, [list(x[:3]) for x in faltam]


def ultimo_domingo(d=None):
    d = d or datetime.now(timezone(timedelta(hours=-3))).date()
    return d - timedelta(days=d.weekday() + 1)


def main():
    estados = ler("estados.json", {})
    if "--sem-coleta" not in sys.argv:
        for liga in CONFIG["ligas"]:
            print(f"== {CONFIG['ligas'][liga]['nome']}", flush=True)
            estados[liga] = {"situacao": coletar(liga), "em": date.today().isoformat()}
        gravar("estados.json", estados)
    aps, faltam = preparar()
    saida = calcular(aps, ultimo_domingo())
    if not saida:
        print("Ainda não há partidas suficientes; o site atual foi mantido.")
        return 1
    planilha = saida.pop("_planilha")
    if planilha:
        campos = list(dict.fromkeys(c for l in planilha for c in l))
        with open(RAIZ / "docs" / "numeros.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, campos, delimiter=";")
            w.writeheader()
            w.writerows({c: str(v).replace(".", ",") if isinstance(v, float) else v for c, v in l.items()} for l in planilha)
    saida["atualizado"] = datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec="minutes")
    saida["config"] = {k: CONFIG[k] for k in ("nome_site", "temporada", "ligas", "pesos", "minimo_semanal", "minimo_de_semanas",
                                              "mundial_de_clubes")}
    saida["situacao"] = {}
    for liga in CONFIG["ligas"]:
        jogos = ler(f"{liga}.json", [])
        saida["situacao"][liga] = {"jogos": len(jogos), "ultimo": max((j["data"] for j in jogos), default=None),
                                   "ok": estados.get(liga, {}).get("situacao") == "ok"}
    (RAIZ / "docs" / "dados.json").write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if faltam:
        print("Sem posição definida (preencha em posicoes_manuais.csv):")
        for l in faltam:
            print("  " + ",".join(l))
    print("Site atualizado:", saida["semana"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
