# -*- coding: utf-8 -*-
"""Testes do exportador canônico N5. Dados sintéticos, sem cliente.

    python -B -m unittest discover -s tests
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPTS = RAIZ / "scripts"
sys.path.insert(0, str(SCRIPTS))
from exportar_canonico import ErroExportacao, exportar  # noqa: E402


def comb(prio=1, disp=1, k1="A", **extra):
    r = {"Prioridade": prio, "AbsId_TCD1": 900 + prio, "DispOrder": disp,
         "KeyFld_1_V": k1, "KeyFld_2_V": None, "KeyFld_3_V": None,
         "KeyFld_4_V": None, "KeyFld_5_V": None}
    r.update(extra)
    return r


class Base(unittest.TestCase):
    def pasta(self, tcd2, tcd5, tcd3=None, tcd1="auto", ousg="hana") -> Path:
        """tcd1: 'auto' gera extrato Q02 p/ as prioridades 1..3 (AbsId 901..903), None = ausente.
        ousg: 'hana', 'sql', 'ambos' ou None. Dados sintéticos."""
        p = Path(tempfile.mkdtemp(prefix="exp_"))
        if tcd1 == "auto":
            tcd1 = [{"AbsId_TCD1": 900 + n, "Prioridade": n, "KeyFld_1": 25 + n, "KeyFld_2": 6,
                     "KeyFld_3": None, "KeyFld_4": None, "KeyFld_5": None, "Descr": f"P{n}"}
                    for n in (1, 2, 3)]
        if tcd1 is not None:
            (p / "TCD1").mkdir()
            pd.DataFrame(tcd1).to_excel(p / "TCD1" / "TCD1_EXTRATO.xlsx", index=False)
        nomes = {"hana": ["OUSG_HANA"], "sql": ["OUSG_SQL"], "ambos": ["OUSG_HANA", "OUSG_SQL"], None: []}[ousg]
        for nome in nomes:
            (p / "OUSG").mkdir(exist_ok=True)
            desc = "Venda HANA" if nome == "OUSG_HANA" else "Venda SQL"
            pd.DataFrame([{"OUSG_ID": 10, "Utilizacao": desc},
                          {"OUSG_ID": 11, "Utilizacao": "Compra"}]).to_excel(
                p / "OUSG" / f"{nome}.xlsx", index=False)
        for camada, linhas in (("TCD2", tcd2), ("TCD3", tcd3), ("TCD5", tcd5)):
            if linhas is None:
                continue
            (p / camada).mkdir()
            pd.DataFrame(linhas).to_excel(p / camada / f"{camada}_CARGA.xlsx", index=False)
        return p

    @staticmethod
    def uso(t3=1, code=10, **extra):
        r = {"AbsId_TCD3": t3, "UsageCode": code, "Usage_texto": "Venda",
             "TaxCode": "T1", "ExpTaxCode": None, "PurTaxCode": None}
        r.update(extra)
        return r


class TestExportar(Base):
    def test_uma_vigencia(self):
        p = self.pasta([comb(EfctFrom="2026-01-01", EfctTo="2026-12-31")], [self.uso()])
        d = exportar(p)
        self.assertEqual(d["TcdType"], "MI")
        self.assertEqual(list(d), ["TcdType", "tcd1", "combinacoes", "usos"])
        self.assertEqual(d["tcd1"], {"1": {"KeyFld_1": "26", "KeyFld_2": "6", "KeyFld_3": None,
                                           "KeyFld_4": None, "KeyFld_5": None}})
        self.assertEqual(d["usos"], {"10": "Venda HANA"})
        self.assertEqual(len(d["combinacoes"]), 1)
        c = d["combinacoes"][0]
        self.assertEqual(c["KeyFld_1_V"], "A")
        self.assertEqual(c["vigencias"][0]["EfctFrom"], "2026-01-01")
        self.assertEqual(c["vigencias"][0]["EfctTo"], "2026-12-31")
        u = c["vigencias"][0]["utilizacoes"][0]
        self.assertEqual((u["UsageCode"], u["TaxCode"]), ("10", "T1"))
        self.assertEqual(u["utilizacao"], "Venda HANA")

    def test_n_para_1_duas_vigencias(self):
        p = self.pasta(
            [comb()],
            [self.uso(1, 10), self.uso(2, 10, TaxCode="T2")],
            tcd3=[{"AbsId_TCD2": 1, "EfctFrom": "2026-07-01", "EfctTo": None},
                  {"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": "2026-06-30"}],
        )
        d = exportar(p)
        self.assertEqual(len(d["combinacoes"]), 1)
        v = d["combinacoes"][0]["vigencias"]
        self.assertEqual([x["EfctFrom"] for x in v], ["2026-01-01", "2026-07-01"])
        # TCD3 numerada por (tcd2, from): 1 = 2026-01-01, 2 = 2026-07-01
        self.assertEqual(v[0]["utilizacoes"][0]["TaxCode"], "T1")
        self.assertEqual(v[1]["utilizacoes"][0]["TaxCode"], "T2")

    def test_vigencia_aberta_vira_null(self):
        d = exportar(self.pasta([comb(EfctFrom="2026-01-01")], [self.uso()]))
        self.assertIsNone(d["combinacoes"][0]["vigencias"][0]["EfctTo"])

    def test_2099_e_9999_viram_null(self):
        for sent in ("2099-12-31", "9999-12-31"):
            d = exportar(self.pasta([comb(EfctFrom="2026-01-01", EfctTo=sent)], [self.uso()]))
            self.assertIsNone(d["combinacoes"][0]["vigencias"][0]["EfctTo"], sent)

    def test_data_invalida_gera_erro(self):
        p = self.pasta([comb(EfctFrom="2026-01-01", EfctTo="31/12/2026")], [self.uso()])
        with self.assertRaises(ErroExportacao) as cm:
            exportar(p)
        self.assertIn("linha 2", str(cm.exception))
        self.assertIn("inválida", str(cm.exception))

    def test_data_inicio_vazia_gera_erro(self):
        p = self.pasta([comb(EfctFrom=None)], [self.uso()])
        with self.assertRaises(ErroExportacao):
            exportar(p)

    def test_data_invertida_gera_erro(self):
        p = self.pasta([comb(EfctFrom="2026-06-01", EfctTo="2026-01-01")], [self.uso()])
        with self.assertRaises(ErroExportacao) as cm:
            exportar(p)
        self.assertIn("anterior", str(cm.exception))

    def test_vigencias_sobrepostas_geram_erro(self):
        p = self.pasta(
            [comb()], [self.uso(1), self.uso(2)],
            tcd3=[{"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": "2026-06-30"},
                  {"AbsId_TCD2": 1, "EfctFrom": "2026-06-30", "EfctTo": None}],
        )
        with self.assertRaises(ErroExportacao) as cm:
            exportar(p)
        self.assertIn("sobrepostos", str(cm.exception))

    def test_dois_abertos_geram_erro(self):
        p = self.pasta(
            [comb()], [self.uso(1), self.uso(2)],
            tcd3=[{"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": None},
                  {"AbsId_TCD2": 1, "EfctFrom": "2026-07-01", "EfctTo": None}],
        )
        with self.assertRaises(ErroExportacao) as cm:
            exportar(p)
        self.assertIn("aberto", str(cm.exception))

    def test_slot_vazio_vira_null(self):
        d = exportar(self.pasta([comb(EfctFrom="2026-01-01")], [self.uso()]))
        c = d["combinacoes"][0]
        for k in ("KeyFld_2_V", "KeyFld_3_V", "KeyFld_4_V", "KeyFld_5_V"):
            self.assertIsNone(c[k])
            self.assertNotIn(c[k], ("0", ""))

    def test_taxcode_da_vigencia_mi_e_null(self):
        p = self.pasta(
            [comb()], [self.uso()],
            tcd3=[{"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": None, "TaxCode": "X9"}],
        )
        v = exportar(p)["combinacoes"][0]["vigencias"][0]
        self.assertIsNone(v["TaxCode"])

    def test_json_sem_absid(self):
        p = self.pasta([comb(EfctFrom="2026-01-01")], [self.uso()])
        txt = json.dumps(exportar(p))
        self.assertNotIn("AbsId", txt)

    def test_skip_prioridade(self):
        p = self.pasta([comb(1, 1, "A", EfctFrom="2026-01-01"),
                        comb(2, 1, "B", EfctFrom="2026-01-01")], [self.uso(1)])
        d = exportar(p, skip={2})
        self.assertEqual([c["Prioridade"] for c in d["combinacoes"]], [1])

    def test_ousg_hana_tem_prioridade_sobre_sql(self):
        p = self.pasta([comb(EfctFrom="2026-01-01")], [self.uso()], ousg="ambos")
        self.assertEqual(exportar(p)["usos"]["10"], "Venda HANA")

    def test_ousg_fallback_sql(self):
        p = self.pasta([comb(EfctFrom="2026-01-01")], [self.uso()], ousg="sql")
        self.assertEqual(exportar(p)["usos"]["10"], "Venda SQL")

    def test_ousg_ausente_gera_erro(self):
        p = self.pasta([comb(EfctFrom="2026-01-01")], [self.uso()], ousg=None)
        with self.assertRaises(ErroExportacao) as cm:
            exportar(p)
        self.assertIn("OUSG_HANA", str(cm.exception))

    def test_usagecode_fora_do_extrato_gera_erro(self):
        p = self.pasta([comb(EfctFrom="2026-01-01")], [self.uso(code=99)])
        with self.assertRaises(ErroExportacao) as cm:
            exportar(p)
        self.assertIn("'99'", str(cm.exception))

    def test_tcd1_ausente_gera_erro(self):
        p = self.pasta([comb(EfctFrom="2026-01-01")], [self.uso()], tcd1=None)
        with self.assertRaises(ErroExportacao) as cm:
            exportar(p)
        self.assertIn("TCD1_EXTRATO", str(cm.exception))

    def test_prioridade_fora_do_extrato_gera_erro(self):
        p = self.pasta([comb(7, EfctFrom="2026-01-01")], [self.uso()])
        with self.assertRaises(ErroExportacao) as cm:
            exportar(p)
        self.assertIn("Prioridade 7", str(cm.exception))

    def test_absid_tcd1_divergente_gera_erro(self):
        p = self.pasta([comb(1, EfctFrom="2026-01-01", AbsId_TCD1=902)], [self.uso()])
        with self.assertRaises(ErroExportacao) as cm:
            exportar(p)
        self.assertIn("prioridade 2", str(cm.exception))

    def test_sem_absid_tcd1_liga_pela_prioridade(self):
        r = comb(1, EfctFrom="2026-01-01")
        del r["AbsId_TCD1"]
        d = exportar(self.pasta([r], [self.uso()]))
        self.assertEqual(d["tcd1"]["1"]["KeyFld_1"], "26")

    def test_combinacao_repetida_gera_erro(self):
        p = self.pasta([comb(EfctFrom="2026-01-01"), comb(1, 2, EfctFrom="2027-01-01")], [self.uso()])
        with self.assertRaises(ErroExportacao):
            exportar(p)

    def test_cli_erro_claro_e_sucesso(self):
        ok = self.pasta([comb(EfctFrom="2026-01-01")], [self.uso()])
        out = ok / "saida.json"
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "exportar_canonico.py"), str(ok), str(out)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(out.exists())
        ruim = self.pasta([comb(EfctFrom="ontem")], [self.uso()])
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "exportar_canonico.py"), str(ruim),
                            str(ruim / "x.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("ERRO", r.stderr)
        self.assertFalse((ruim / "x.json").exists())


if __name__ == "__main__":
    unittest.main()
