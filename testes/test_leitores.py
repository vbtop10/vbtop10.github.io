import random, unittest
from datetime import date, timedelta
from pathlib import Path
from coletor import brasil, italia, russia, eua, turquia, china
from coletor.comum import CAMPOS, CONFIG
from coletor.posicoes import deduzir
from coletor.ranking import calcular, medir, notas_do_grupo
from . import amostras

V = lambda j, *c: tuple(j[x] for x in c)
AT = ("at_tot", "at_err", "at_blo", "at_pts", "bk")
RC = ("rc_tot", "rc_err", "rc_pos", "rc_perf")


def pos_de(times):
    for i, t in enumerate(times):
        for j in t:
            j["chave"] = f"{i}{j['nome']}"
    p = deduzir([{"times": [{"jogadoras": t} for t in times]}])
    return {k[1:]: v for k, v in p.items()}


class Leitores(unittest.TestCase):
    def achar(self, js, nome):
        return next(j for j in js if j["nome"] == nome)

    def test_brasil(self):
        a, b = brasil.ler_pdf((Path(__file__).parent / "brasil.pdf").read_bytes())
        self.assertEqual([sum(j[c] for j in a) for c in ("sq_tot", "rc_tot", "rc_err", "at_tot", "at_pts", "bk")], [76, 83, 4, 125, 42, 4])
        self.assertEqual([sum(j[c] for j in b) for c in ("sq_tot", "rc_tot", "rc_err", "at_tot", "at_pts", "bk")], [96, 70, 4, 116, 44, 21])
        ac = self.achar(b, "Acosta")
        self.assertEqual(V(ac, *AT), (22, 1, 0, 13, 1)); self.assertEqual(V(ac, *RC), (32, 2, 17, 8))
        p = pos_de([a, b])
        self.assertEqual({n: p[n] for n in ("Acosta", "Sofia Maldonado", "Diana", "Milka", "Dani Lins", "Bruna", "Lel?")},
                         {"Acosta": "P", "Sofia Maldonado": "P", "Diana": "C", "Milka": "C", "Dani Lins": "V", "Bruna": "O", "Lel?": "L"})

    def test_lista_brasil(self):
        h = ('<ul><li><div><p>Jogo 54 · Rodada 9</p><p>22/12/2026 · 18h30</p></div><span><span>BRU</span><span>BRUSQUE VÔLEI</span></span>'
             '<span>1<span>×</span>3</span><span><span>SVB</span><span>SESI VOLEI BAURU</span></span>'
             '<a href="https://x/pls-api/matches/2585046-ee/2026-12-22-BRU-SVB.pdf">Relatório</a>'
             '<a href="https://x/pls-api/matches/2585046-ee/BRU-SVB-scoresheet.pdf">Súmula</a></li></ul>')
        self.assertEqual(list(brasil.lista_jogos(h)), [("2585046", "2026-12-22", "https://x/pls-api/matches/2585046-ee/2026-12-22-BRU-SVB.pdf", ["BRU", "SVB"])])

    def test_turquia(self):
        b = turquia.ler_tabela(amostras.turquia("fora"))
        m = self.achar(b, "Marina Markova")
        self.assertEqual(V(m, *AT), (61, 6, 3, 30, 2)); self.assertEqual(V(m, *RC), (33, 3, 14, 7))
        self.assertEqual(V(m, "sq_tot", "sq_err", "sq_pts", "sets"), (12, 2, 0, 5))
        self.assertTrue(self.achar(b, "Aylin Sarioglu Acar")["libero"])

    def test_brasil_impresso(self):
        a, b = brasil.ler_pdf((Path(__file__).parent / "brasil_impresso.pdf").read_bytes())
        self.assertEqual([sum(j[c] for j in b) for c in ("sq_tot", "rc_tot", "rc_err", "at_tot", "at_pts", "bk")], [67, 68, 5, 104, 40, 6])
        w = next(j for j in a if j["numero"] == 2)
        self.assertEqual(V(w, *AT), (26, 1, 1, 15, 1)); self.assertEqual(V(w, *RC), (19, 0, 6, 4)); self.assertEqual(w["zonas"][:3], [2, 3, 2])
        self.assertEqual([j["numero"] for j in a + b if j["libero"]], [22, 15])

    def test_china(self):
        a, b = china.ler_pdf((Path(__file__).parent / "china.pdf").read_bytes())
        self.assertEqual((len(a), len(b)), (14, 11))
        v = next(j for j in a if j["numero"] == 8)
        self.assertEqual(V(v, *AT), (36, 2, 2, 17, 3)); self.assertEqual(V(v, *RC), (21, 0, 18, 10))
        self.assertEqual((v["zonas"], v["sets"]), ([2, 2, 2, 2, 0], 4))
        self.assertEqual([j["nome"] for j in a + b if j["libero"]], ["Zhu Xingchen", "Ouyang Qianqian", "Zheng Xinyi"])
        self.assertEqual(self.achar(a, "Xu Xiaoting")["sets"], 3)
        p = pos_de([a, b])
        self.assertEqual({n: p[n] for n in ("Zhao Zhexi", "Yang Shuming", "Gao Yi", "Huang Xinyue", "Gao Jiayuan", "Yin Xiaolan")},
                         {"Zhao Zhexi": "P", "Yang Shuming": "O", "Gao Yi": "C", "Huang Xinyue": "V", "Gao Jiayuan": "O", "Yin Xiaolan": "V"})
        a, b = china.ler_pdf((Path(__file__).parent / "china_time.pdf").read_bytes())      # 1 recepção sem dona
        self.assertEqual((sum(j["rc_tot"] for j in a), sum(j["rc_tot"] for j in b)), (78, 67))
        with self.assertRaises(ValueError):
            china.conferir(a[:-1], ["0"] * 16)
        pos, nomes = china.ler_elenco(2, {"athleteInfo": [
            {"number": 8, "name": "IRINA VORONKOVA", "station": "主攻", "isForeignAid": 1}, {"number": 2, "name": "朱星辰（L）", "station": "自由防守队员", "isForeignAid": 0}]})
        self.assertEqual((pos, nomes), ({"2-8": "P", "2-2": "L"}, {"2-8": "Irina Voronkova"}))
        self.assertEqual([china.nome_latino(n) for n in ("吴梦洁（C）", "曾洁雅", "单琳倩")], ["Wu Mengjie", "Zeng Jieya", "Shan Linqian"])

    def test_italia(self):
        j = italia.ler_jogo(amostras.italia())
        self.assertEqual(j["data"], "2026-11-08"); self.assertEqual([t["time"] for t in j["times"]], ["Cuneo", "Novara"])
        t = self.achar(j["times"][1]["jogadoras"], "Tatiana Tolok")
        self.assertEqual(V(t, *AT), (48, 3, 4, 26, 3)); self.assertEqual(V(t, *RC), (27, 6, 15, 9))
        self.achar(j["times"][0]["jogadoras"], "Bianca Gabriela Cucu")
        p = pos_de([t["jogadoras"] for t in j["times"]])
        self.assertEqual([p[n] for n in ("Tatiana Tolok", "Britt Herbots", "Kaja Grobelna", "Carlotta Cambi", "Sara Bonifacio", "Ilenia Moro")],
                         ["P", "P", "O", "V", "C", "L"])

    def test_russia(self):
        j = russia.ler_jogo(amostras.russia())
        self.assertEqual(j["nomes"], ["Dínamo Moscou", "Dínamo Kazan"])
        m = self.achar(j["grupos"][1], "Brayelin Martines")
        self.assertEqual(V(m, *AT), (27, 1, 1, 16, 2)); self.assertEqual(V(m, *RC), (11, 0, 1, 1))
        p = pos_de(j["grupos"])
        self.assertEqual([p[n] for n in ("Irina Kapustina", "Polina Matveeva", "Irina Koroleva", "Mariya Bibina" if "Mariya Bibina" in p else "Maria Bibina")], ["P", "V", "C", "L"])

    def test_eua_elenco(self):
        linha = "<tr><td><a href='/teams/x/athletes/{}'><div>{}</div><div>{}</div></a></td><td>{}</td><td>6-2</td></tr>"
        e = eua.ler_elenco("<table>" + linha.format("khat-bell", 1, "Khat Bell", "Opposite Hitter")
                           + linha.format("jordan-larson", 10, "Jordan Larson</div><div>Founding Athlete", "Outside Hitter") + "</table>")
        self.assertEqual(e, {"khat-bell": ("Khat Bell", "O"), "jordan-larson": ("Jordan Larson", "P")})

    def test_eua(self):
        ts = eua.ler_jogo(amostras.eua())
        neb = next(t for t in ts if t["time"] == "Nebraska")["jogadoras"]
        b = self.achar(neb, "Anne Buijs")
        self.assertEqual(V(b, *AT), (36, 0, 3, 14, 3)); self.assertIsNone(b["rc_perf"])


def temporada(semanas=10, times=8):
    """Temporada inventada: a jogadora 't0' é claramente a melhor e a 't7' a pior."""
    r = random.Random(7)
    aps = []
    for s in range(semanas):
        d = date(2026, 10, 5) + timedelta(weeks=s, days=2)
        for i in range(times):
            for n in (0, 1):
                ap = max(.15, .52 - .04 * i + r.uniform(-.05, .05))
                a = {c: 0 for c in CAMPOS}
                a.update(liga="BR", chave=f"BR:t{i}-{n}", nome=f"t{i}-{n}", pos="P", time=f"T{i}", adv=f"T{(i + s) % times if s % times else (i + 1) % times}",
                         data=d.isoformat(), url="", sets=4, sq_tot=14, sq_err=1, sq_pts=1, rc_tot=25, rc_err=1 + i // 3, rc_pos=15 - i // 2,
                         rc_perf=8 - i // 3, at_tot=35, at_err=3, at_blo=2, at_pts=round(35 * ap), bk=1, ti_tot=0, ti_sal=0)
                aps.append(a)
    return aps, date(2026, 10, 11) + timedelta(weeks=semanas - 1)


class Ranking(unittest.TestCase):
    def ids(self, s, per="temporada", pos="P"):
        return [x["k"] for x in s["listas"][per]["BR"][pos]]

    def test_ordem(self):
        s = calcular(*temporada())
        top = s["listas"]["temporada"]["BR"]["P"]
        self.assertEqual(len(top), 10); self.assertTrue(top[0]["k"].startswith("BR:t0"))
        self.assertEqual([x["nota"] for x in top], sorted((x["nota"] for x in top), reverse=True))
        self.assertTrue(all(x["antes"] for x in top))
        self.assertEqual(self.ids(s), self.ids(s, pos="T"))

    def test_media_da_liga_vale_50(self):
        b = lambda pts, tot: {**dict.fromkeys(CAMPOS, 0), "sets": 10, "ti_sal": 0, "ti_tot": 0, "at_pts": pts, "at_tot": tot}
        js = {"media": b(75, 300), "acima": b(120, 300), "baixo": b(30, 300), "outra": b(80, 300)}
        n, _ = notas_do_grupo(js, {"ef_at": 100}, medir(b(250, 1000), js.values(), {"ef_at": 100}))
        self.assertEqual(n["media"], 50); self.assertGreater(n["acima"], 50); self.assertLess(n["baixo"], 50)

    def test_todas_so_tem_atacantes(self):
        aps, fim = temporada()
        for a in aps:
            if a["chave"] == "BR:t0-0":
                a["pos"] = "L"
        s = calcular(aps, fim)
        self.assertNotIn("BR:t0-0", self.ids(s, pos="T"))

    def test_minimo(self):
        aps, fim = temporada(3)
        for a in aps:
            if a["chave"] == "BR:t0-0":
                a["rc_tot"] = 4
        s = calcular(aps, fim)
        self.assertNotIn("BR:t0-0", self.ids(s)); self.assertNotIn("BR:t0-0", self.ids(s, "semana"))

    def test_lesionada_perde_lugar_com_o_tempo(self):
        aps, fim = temporada(10)
        s = calcular([a for a in aps if a["chave"] != "BR:t0-0" or a["data"] < "2026-10-20"], fim)
        self.assertNotIn("BR:t0-0", self.ids(s))

    def test_semana_sem_rodada(self):
        aps, fim = temporada(5)
        s = calcular(aps, fim + timedelta(days=7))
        self.assertEqual(self.ids(s, "semana"), []); self.assertEqual(len(self.ids(s)), 10)


if __name__ == "__main__":
    unittest.main()
