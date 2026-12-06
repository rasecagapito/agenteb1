# -*- coding: utf-8 -*-
"""Fluxo inteiro, sem HANA e sem rede: gerar_tcd2 -> gerar_tcd3 -> gerar_tcd5 -> exportar_canonico.

Planilhas sintéticas em diretório temporário. Nenhum dado de cliente.

    python -B -m unittest discover -s tests
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd
import yaml

RAIZ = Path(__file__).resolve().parent.parent
SCRIPTS = RAIZ / "scripts"
NOME = "FLUXO_SINTETICO"
OFF2, OFF3, OFF5 = 1000, 2000, 3000
SKIP = 3
COLS3 = ["AbsId", "TcdId", "Tcd2Id", "EfctFrom", "EfctTo", "TaxCode"]
COLS5 = ["AbsId", "TcdId", "Tcd3Id", "UsageCode", "TaxCode", "ExpTaxCode", "PurTaxCode"]

NULOS = {f"KeyFld_{i}_V": None for i in range(2, 6)}

ESPERADO = {
    "TcdType": "MI",
    "tcd1": {
        "1": {"KeyFld_1": "26", "KeyFld_2": "6", "KeyFld_3": None, "KeyFld_4": None, "KeyFld_5": None},
        "2": {"KeyFld_1": "27", "KeyFld_2": "6", "KeyFld_3": None, "KeyFld_4": None, "KeyFld_5": None},
    },
    "combinacoes": [
        {"Prioridade": 1, "KeyFld_1_V": "A", **NULOS, "vigencias": [
            {"EfctFrom": "2024-01-01", "EfctTo": "2024-12-31", "TaxCode": None, "utilizacoes": [
                {"utilizacao": "Venda", "UsageCode": "10", "TaxCode": "T1", "ExpTaxCode": None, "PurTaxCode": None},
                {"utilizacao": "Compra", "UsageCode": "11", "TaxCode": None, "ExpTaxCode": None, "PurTaxCode": "P1"},
            ]},
            {"EfctFrom": "2025-01-01", "EfctTo": None, "TaxCode": None, "utilizacoes": [
                {"utilizacao": "Venda", "UsageCode": "10", "TaxCode": "T2", "ExpTaxCode": None, "PurTaxCode": None},
            ]},
        ]},
        {"Prioridade": 2, "KeyFld_1_V": "B", **NULOS, "vigencias": [
            {"EfctFrom": "2024-01-01", "EfctTo": None, "TaxCode": None, "utilizacoes": [
                {"utilizacao": "Venda", "UsageCode": "10", "TaxCode": "T3", "ExpTaxCode": None, "PurTaxCode": None},
            ]},
        ]},
        {"Prioridade": 2, "KeyFld_1_V": "C", **NULOS, "vigencias": [
            {"EfctFrom": "2024-06-01", "EfctTo": None, "TaxCode": None, "utilizacoes": [
                {"utilizacao": "Compra", "UsageCode": "11", "TaxCode": None, "ExpTaxCode": None, "PurTaxCode": "P2"},
            ]},
        ]},
    ],
    "usos": {"10": "Venda", "11": "Compra"},
}


# Entrada da TCD3_CARGA: (AbsId_TCD2, EfctFrom, EfctTo). Grade TCD2 deslocada: 1001 (A), 1002 (B), 1003 (C).
ENTRADA3 = [
    (OFF2 + 1, "2024-01-01", "2024-12-31"),
    (OFF2 + 1, "2025-01-01", None),
    (OFF2 + 2, "2024-01-01", None),
    (OFF2 + 3, "2024-06-01", None),
]
# Entrada da TCD5_CARGA: (posição 1-based da TCD3 na ordem do gerador, UsageCode, TaxCode, PurTaxCode).
ENTRADA5 = [(1, 10, "T1", None), (1, 11, None, "P1"), (2, 10, "T2", None),
            (3, 10, "T3", None), (4, 11, None, "P2")]


def _esperado_tcd3():
    """(AbsId TCD3, Tcd2Id, EfctFrom, EfctTo): o gerador ordena por (Tcd2Id, EfctFrom) e numera a partir de OFF3+1."""
    ordem = sorted(ENTRADA3, key=lambda x: (x[0], x[1]))
    return [(OFF3 + i, t2, de, ate) for i, (t2, de, ate) in enumerate(ordem, start=1)]


def _esperado_tcd5():
    """(AbsId TCD5, Tcd3Id): numeração na ordem da entrada a partir de OFF5+1."""
    return [(OFF5 + i, OFF3 + t3) for i, (t3, *_rest) in enumerate(ENTRADA5, start=1)]


def _linha2(prio, disp, k1):
    return {"Prioridade": prio, "AbsId_TCD1": 900 + prio, "DispOrder": disp, "KeyFld_1_V": k1,
            "KeyFld_2_V": None, "KeyFld_3_V": None, "KeyFld_4_V": None, "KeyFld_5_V": None}


class TestFluxoPontaAPonta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory(prefix="fluxo_")
        cls.addClassCleanup(cls._tmpdir.cleanup)
        cls.tmp = Path(cls._tmpdir.name)
        base = cls.tmp / "saida" / NOME
        for d in ("TCD1", "TCD2", "TCD3", "TCD5", "OUSG"):
            (base / d).mkdir(parents=True)
        cls.base = base

        pd.DataFrame([_linha2(1, 1, "A"), _linha2(2, 1, "B"), _linha2(2, 2, "C"), _linha2(SKIP, 1, "Z")]
                     ).to_excel(base / "TCD2" / "TCD2_CARGA.xlsx", index=False)
        pd.DataFrame([
            {"AbsId_TCD1": 900 + n, "Prioridade": n, "KeyFld_1": 25 + n, "KeyFld_2": 6,
             "KeyFld_3": None, "KeyFld_4": None, "KeyFld_5": None, "Descr": f"P{n}"}
            for n in (1, 2, SKIP)]).to_excel(base / "TCD1" / "TCD1_EXTRATO.xlsx", index=False)
        ousg = base / "OUSG" / "OUSG_HANA.xlsx"
        pd.DataFrame([{"OUSG_ID": 10, "Utilizacao": "Venda"},
                      {"OUSG_ID": 11, "Utilizacao": "Compra"}]).to_excel(ousg, index=False)

        # AbsId_TCD2 = grade deslocada: 1001 (A), 1002 (B), 1003 (C). A prioridade skip não existe.
        pd.DataFrame([{"AbsId_TCD2": t2, "EfctFrom": de, "EfctTo": ate} for t2, de, ate in ENTRADA3]
                     ).to_excel(base / "TCD3" / "TCD3_CARGA.xlsx", index=False)

        pd.DataFrame([{"AbsId_TCD3": OFF3 + t3, "UsageCode": cod, "TaxCode": tax,
                       "ExpTaxCode": None, "PurTaxCode": pur} for t3, cod, tax, pur in ENTRADA5]
                     ).to_excel(base / "TCD5" / "TCD5_CARGA.xlsx", index=False)

        cfg = {
            "projeto": {"nome": NOME, "tcd_type": "MI"},
            "otcd": {"abs_id": 7},
            "saida": "saida",
            "skip_prioridades": [SKIP],
            "tcd3": {"modo_teste": False},
            "hana": {"batch_size": 500},
            "offset": {"tcd2": OFF2, "tcd3": OFF3, "tcd5": OFF5},
            # chave = AbsId_TCD1 (901, 902), não o número da prioridade
            "disp_order_max": {901: 50, 902: 70},
            "colunas": {"tcd3": COLS3, "tcd5": COLS5},
            "ousg": {"extracao": str(ousg)},
        }
        cls.cfg = cls.tmp / "config.yaml"
        cls.cfg.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")

        for s in ("gerar_tcd2.py", "gerar_tcd3.py", "gerar_tcd5.py"):
            r = subprocess.run([sys.executable, str(SCRIPTS / s), "--config", str(cls.cfg)],
                               cwd=cls.tmp, capture_output=True, text=True)
            assert r.returncode == 0, f"{s}: {r.stderr or r.stdout}"
        cls.json_out = cls.tmp / "canonico.json"
        r = subprocess.run([sys.executable, str(SCRIPTS / "exportar_canonico.py"), str(base),
                            str(cls.json_out), "--skip", str(SKIP)],
                           cwd=cls.tmp, capture_output=True, text=True)
        assert r.returncode == 0, f"exportar: {r.stderr or r.stdout}"

    def _sql(self, camada):
        d = self.base / camada
        arqs = sorted(d.glob(f"{camada}_INSERT_p*.sql")) or [d / f"{camada}_INSERT.sql"]
        return [l for f in arqs for l in f.read_text(encoding="utf-8").splitlines()
                if l.startswith("INSERT")]

    def _ids(self, camada, n):
        """Primeiros n inteiros do VALUES de cada INSERT."""
        padrao = r"VALUES \(" + ",".join([r"(\d+)"] * n)
        return [tuple(int(x) for x in re.search(padrao, l).groups()) for l in self._sql(camada)]

    def test_json_exportado_igual_ao_esperado(self):
        self.assertEqual(json.loads(self.json_out.read_text(encoding="utf-8")), ESPERADO)

    def test_skip_fora_do_json_e_do_sql(self):
        txt = self.json_out.read_text(encoding="utf-8")
        self.assertNotIn('"Prioridade": %d' % SKIP, txt)
        self.assertNotIn("'Z'", "\n".join(self._sql("TCD2")))

    def test_absid_nas_faixas_do_offset(self):
        t2 = [a for a, _, _ in self._ids("TCD2", 3)]
        t3 = [a for a, _, _ in self._ids("TCD3", 3)]
        t5 = [a for a, _, _ in self._ids("TCD5", 3)]
        self.assertEqual(t2, list(range(OFF2 + 1, OFF2 + 4)))
        self.assertEqual(t3, list(range(OFF3 + 1, OFF3 + 5)))
        self.assertEqual(t5, list(range(OFF5 + 1, OFF5 + 6)))

    def test_tcd3_aponta_para_tcd2_da_grade(self):
        grade2 = set(pd.read_excel(self.base / "TCD2" / "TCD2_GRADE.xlsx")["AbsId"])
        self.assertEqual(grade2, {OFF2 + 1, OFF2 + 2, OFF2 + 3})
        pares = sorted((a, t2) for a, _, t2 in self._ids("TCD3", 3))
        self.assertEqual(pares, [(a, t2) for a, t2, _, _ in _esperado_tcd3()])

    def test_tcd5_aponta_para_tcd3_da_grade(self):
        grade3 = set(pd.read_excel(self.base / "TCD3" / "TCD3_GRADE.xlsx")["AbsId"])
        self.assertEqual(grade3, {a for a, *_ in _esperado_tcd3()})
        pares = sorted((a, t3) for a, _, t3 in self._ids("TCD5", 3))
        self.assertEqual(pares, _esperado_tcd5())

    def test_tcd3_sql_vigencia_taxcode_e_tcdid(self):
        """Formato de scripts/gerar_tcd3.py::_insert: VALUES (AbsId,TcdId,Tcd2Id,'from',EfctTo,NULL)."""
        padrao = re.compile(r"VALUES \((\d+),(\d+),(\d+),'([\d-]+)',(NULL|'[\d-]+'),(\w+)\);$")
        linhas = self._sql("TCD3")
        lidas = []
        for l in linhas:
            self.assertIn('("AbsId","TcdId","Tcd2Id","EfctFrom","EfctTo","TaxCode")', l)
            m = padrao.search(l)
            self.assertIsNotNone(m, l)
            absid, tcdid, tcd2, de, ate, tax = m.groups()
            self.assertEqual(tcdid, "7", l)
            self.assertEqual(tax, "NULL", l)
            lidas.append((int(absid), int(tcd2), de, None if ate == "NULL" else ate.strip("'")))
        self.assertEqual(sorted(lidas), _esperado_tcd3())
        self.assertNotIn("2099", "\n".join(linhas))

    def test_disp_order_usa_chave_abs_id_tcd1(self):
        disp = {(a, d) for a, _, d in self._ids("TCD2", 3)}
        self.assertEqual(disp, {(OFF2 + 1, 51), (OFF2 + 2, 71), (OFF2 + 3, 72)})


if __name__ == "__main__":
    unittest.main()
