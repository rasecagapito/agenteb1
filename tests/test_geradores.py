# -*- coding: utf-8 -*-
"""Testes dos geradores TCD. Só stdlib + pandas/yaml (já exigidos pelos scripts).

    python -m unittest discover -s tests -v
"""
from __future__ import annotations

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
NOME = "CARGA_TESTE"
COLS3 = ["AbsId", "TcdId", "Tcd2Id", "EfctFrom", "EfctTo", "TaxCode"]
COLS5 = ["AbsId", "TcdId", "Tcd3Id", "UsageCode", "TaxCode", "ExpTaxCode", "PurTaxCode"]


def grade(linhas):
    return pd.DataFrame(linhas)


class Base(unittest.TestCase):
    def montar(self, df: pd.DataFrame, **over) -> Path:
        self.tmp = Path(tempfile.mkdtemp(prefix="tcd_"))
        d = self.tmp / "saida" / NOME / "TCD2"
        d.mkdir(parents=True)
        df.to_excel(d / "TCD2_CARGA.xlsx", index=False)
        cfg = {
            "projeto": {"nome": NOME, "tcd_type": "MI"},
            "otcd": {"abs_id": 7},
            "saida": "saida",
            "skip_prioridades": [],
            "tcd3": {"modo_teste": True, "test_from": "2026-01-01"},
            "hana": {"batch_size": 500},
            "offset": {"tcd2": 0, "tcd3": 0, "tcd5": 0},
            "colunas": {"tcd3": COLS3, "tcd5": COLS5},
        }
        cfg.update(over)
        p = self.tmp / "config.yaml"
        p.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        return p

    def rodar(self, script: str, cfg: Path):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / script), "--config", str(cfg)],
            cwd=self.tmp, capture_output=True, text=True,
        )

    def inserts(self, camada: str, stem: str):
        d = self.tmp / "saida" / NOME / camada
        arquivos = sorted(d.glob(f"{stem}_p*.sql")) or [d / f"{stem}.sql"]
        linhas = []
        for f in arquivos:
            linhas += [l for l in f.read_text(encoding="utf-8").splitlines()
                       if l.strip().upper().startswith("INSERT")]
        return linhas


class TestSkipAlinhaCamadas(Base):
    """skip_prioridades tem de valer igual na TCD2 e na TCD3.

    Sem isso a TCD3 aponta Tcd2Id para AbsId que nunca entrou na TCD2 — e o
    erro só aparece no Q27, depois do INSERT no HANA.
    """

    def setUp(self):
        self.cfg = self.montar(
            grade([
                {"Prioridade": p, "AbsId_TCD1": 100 + p, "DispOrder": d,
                 "KeyFld_1_V": f"V{p}{d}", "KeyFld_2_V": None, "KeyFld_3_V": None,
                 "KeyFld_4_V": None, "KeyFld_5_V": None}
                for p in (1, 2, 3) for d in (1, 2)
            ]),
            skip_prioridades=[2],
        )

    def test_contagens_batem(self):
        r2 = self.rodar("gerar_tcd2.py", self.cfg)
        r3 = self.rodar("gerar_tcd3.py", self.cfg)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(r3.returncode, 0, r3.stderr)
        tcd2 = self.inserts("TCD2", "TCD2_INSERT")
        tcd3 = self.inserts("TCD3", "TCD3_INSERT")
        self.assertEqual(len(tcd2), 4, "6 linhas menos a prioridade 2")
        self.assertEqual(len(tcd3), len(tcd2), "TCD3 tem de seguir o filtro da TCD2")

    def test_tcd2id_nao_ultrapassa_tcd2(self):
        self.rodar("gerar_tcd2.py", self.cfg)
        self.rodar("gerar_tcd3.py", self.cfg)
        tcd2 = self.inserts("TCD2", "TCD2_INSERT")
        ids = [int(re.search(r"VALUES \((\d+),\d+,(\d+),", l).group(2))
               for l in self.inserts("TCD3", "TCD3_INSERT")]
        self.assertEqual(max(ids), len(tcd2))
        self.assertEqual(sorted(ids), list(range(1, len(tcd2) + 1)))

    def test_prioridade_skipada_nao_gera_linha(self):
        self.rodar("gerar_tcd2.py", self.cfg)
        self.assertFalse([l for l in self.inserts("TCD2", "TCD2_INSERT") if "'V2" in l])

    def test_slot_vazio_vira_null(self):
        self.rodar("gerar_tcd2.py", self.cfg)
        primeira = self.inserts("TCD2", "TCD2_INSERT")[0]
        self.assertIn("NULL,NULL,NULL,NULL);", primeira)
        self.assertNotIn(",'0',", primeira)


class TestTcd3Producao(Base):
    LINHAS = [
        {"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": 1, "KeyFld_1_V": "A",
         "EfctFrom": "2026-01-01", "EfctTo": "2026-06-30"},
        {"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": 2, "KeyFld_1_V": "B",
         "EfctFrom": "2026-07-01", "EfctTo": None},
        {"Prioridade": 2, "AbsId_TCD1": 102, "DispOrder": 1, "KeyFld_1_V": "C",
         "EfctFrom": "2026-02-01", "EfctTo": "2099-12-31"},
    ]

    def test_usa_datas_da_grade(self):
        cfg = self.montar(grade(self.LINHAS), tcd3={"modo_teste": False})
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        linhas = self.inserts("TCD3", "TCD3_INSERT")
        self.assertEqual(len(linhas), 3)
        self.assertIn("'2026-01-01','2026-06-30',NULL", linhas[0])

    def test_efctto_aberto_e_2099_viram_null(self):
        cfg = self.montar(grade(self.LINHAS), tcd3={"modo_teste": False})
        self.rodar("gerar_tcd3.py", cfg)
        linhas = self.inserts("TCD3", "TCD3_INSERT")
        self.assertTrue(linhas[1].endswith("'2026-07-01',NULL,NULL);"), linhas[1])
        self.assertTrue(linhas[2].endswith("'2026-02-01',NULL,NULL);"), linhas[2])

    def test_taxcode_sempre_null_no_mi(self):
        cfg = self.montar(grade(self.LINHAS), tcd3={"modo_teste": False})
        self.rodar("gerar_tcd3.py", cfg)
        for l in self.inserts("TCD3", "TCD3_INSERT"):
            self.assertTrue(l.rstrip().endswith(",NULL);"))

    def test_sem_coluna_efctfrom_para_com_mensagem(self):
        cfg = self.montar(
            grade([{"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": 1, "KeyFld_1_V": "A"}]),
            tcd3={"modo_teste": False},
        )
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("EfctFrom", r.stderr)

    def test_data_vazia_nao_gera_parcial(self):
        linhas = [dict(self.LINHAS[0]), dict(self.LINHAS[1])]
        linhas[1]["EfctFrom"] = None
        cfg = self.montar(grade(linhas), tcd3={"modo_teste": False})
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("EfctFrom vazio", r.stderr)


class TestLotes(Base):
    def test_fatia_no_batch_size(self):
        cfg = self.montar(
            grade([{"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": i, "KeyFld_1_V": f"V{i}"}
                   for i in range(1, 6)]),
            hana={"batch_size": 2},
        )
        self.rodar("gerar_tcd2.py", cfg)
        d = self.tmp / "saida" / NOME / "TCD2"
        self.assertEqual(len(list(d.glob("TCD2_INSERT_p*.sql"))), 3)
        self.assertEqual(len(self.inserts("TCD2", "TCD2_INSERT")), 5)


class TestTcd3MultiPeriodo(Base):
    """N vigências por TCD2, via TCD3_CARGA.xlsx."""

    GRADE2 = [
        {"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": 1, "KeyFld_1_V": "A"},
        {"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": 2, "KeyFld_1_V": "B"},
    ]

    def com_periodos(self, periodos, **over):
        cfg = self.montar(grade(self.GRADE2), **over)
        d = self.tmp / "saida" / NOME / "TCD3"
        d.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(periodos).to_excel(d / "TCD3_CARGA.xlsx", index=False)
        return cfg

    def test_varias_vigencias_por_tcd2(self):
        cfg = self.com_periodos([
            {"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": "2026-06-30"},
            {"AbsId_TCD2": 1, "EfctFrom": "2026-07-01", "EfctTo": "2026-12-31"},
            {"AbsId_TCD2": 1, "EfctFrom": "2027-01-01", "EfctTo": None},
            {"AbsId_TCD2": 2, "EfctFrom": "2026-01-01", "EfctTo": None},
        ])
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        linhas = self.inserts("TCD3", "TCD3_INSERT")
        self.assertEqual(len(linhas), 4)
        absid = [int(re.search(r"VALUES \((\d+),", l).group(1)) for l in linhas]
        tcd2 = [int(re.search(r"VALUES \(\d+,\d+,(\d+),", l).group(1)) for l in linhas]
        self.assertEqual(absid, [1, 2, 3, 4], "AbsId da TCD3 é sequencial próprio")
        self.assertEqual(tcd2, [1, 1, 1, 2], "Tcd2Id repete na mesma combinação")

    def test_grade_tcd3_exportada_para_a_tcd5(self):
        cfg = self.com_periodos([
            {"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": None},
            {"AbsId_TCD2": 2, "EfctFrom": "2026-01-01", "EfctTo": None},
        ])
        self.rodar("gerar_tcd3.py", cfg)
        g = pd.read_excel(self.tmp / "saida" / NOME / "TCD3" / "TCD3_GRADE.xlsx")
        self.assertEqual(list(g["AbsId"]), [1, 2])
        self.assertEqual(list(g["AbsId_TCD2"]), [1, 2])

    def test_periodos_sobrepostos_param(self):
        cfg = self.com_periodos([
            {"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": "2026-08-31"},
            {"AbsId_TCD2": 1, "EfctFrom": "2026-06-01", "EfctTo": None},
            {"AbsId_TCD2": 2, "EfctFrom": "2026-01-01", "EfctTo": None},
        ])
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("sobrepostos", r.stderr)

    def test_dois_periodos_abertos_na_mesma_tcd2(self):
        cfg = self.com_periodos([
            {"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": None},
            {"AbsId_TCD2": 1, "EfctFrom": "2026-07-01", "EfctTo": None},
            {"AbsId_TCD2": 2, "EfctFrom": "2026-01-01", "EfctTo": None},
        ])
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("período aberto", r.stderr)

    def test_absid_tcd2_de_prioridade_skipada(self):
        cfg = self.com_periodos(
            [{"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": None},
             {"AbsId_TCD2": 2, "EfctFrom": "2026-01-01", "EfctTo": None},
             {"AbsId_TCD2": 9, "EfctFrom": "2026-01-01", "EfctTo": None}],
        )
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("AbsId_TCD2 inexistente", r.stderr)

    def test_tcd2_sem_vigencia_para(self):
        cfg = self.com_periodos([{"AbsId_TCD2": 1, "EfctFrom": "2026-01-01", "EfctTo": None}])
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("sem nenhuma vigência", r.stderr)


class TestGradeExportada(Base):
    def test_tcd2_grade_numerada_pos_skip(self):
        cfg = self.montar(
            grade([{"Prioridade": p, "AbsId_TCD1": 100 + p, "DispOrder": 1, "KeyFld_1_V": f"V{p}"}
                   for p in (1, 2, 3)]),
            skip_prioridades=[2],
        )
        self.rodar("gerar_tcd2.py", cfg)
        g = pd.read_excel(self.tmp / "saida" / NOME / "TCD2" / "TCD2_GRADE.xlsx")
        self.assertEqual(list(g["AbsId"]), [1, 2])
        self.assertEqual(list(g["Prioridade"]), [1, 3])


class TestOffset(Base):
    """Base em uso: AbsId por camada começa em offset+1; DispOrder em max+1 por TCD1."""

    LINHAS = [
        {"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": 5, "KeyFld_1_V": "A"},
        {"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": 7, "KeyFld_1_V": "B"},
        {"Prioridade": 2, "AbsId_TCD1": 102, "DispOrder": 1, "KeyFld_1_V": "C"},
    ]

    def cfg_off(self, linhas=None, **over):
        base = dict(offset={"tcd2": 1000, "tcd3": 2000, "tcd5": 3000},
                    disp_order_max={101: 40, 102: 9})
        base.update(over)
        return self.montar(grade(linhas or self.LINHAS), **base)

    def test_tcd2_faixa_e_disporder(self):
        cfg = self.cfg_off()
        r = self.rodar("gerar_tcd2.py", cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        ls = self.inserts("TCD2", "TCD2_INSERT")
        ids = [int(re.search(r"VALUES \((\d+),", l).group(1)) for l in ls]
        disp = [int(re.search(r"VALUES \(\d+,\d+,(\d+),", l).group(1)) for l in ls]
        self.assertEqual(ids, [1001, 1002, 1003], "faixa offset+1..offset+N")
        self.assertEqual(disp, [41, 43, 10], "max+1, espaçamento relativo mantido")

    def test_tcd3_aponta_tcd2_deslocado(self):
        cfg = self.cfg_off()
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        ls = self.inserts("TCD3", "TCD3_INSERT")
        ids = [int(re.search(r"VALUES \((\d+),", l).group(1)) for l in ls]
        t2 = [int(re.search(r"VALUES \(\d+,\d+,(\d+),", l).group(1)) for l in ls]
        self.assertEqual(ids, [2001, 2002, 2003])
        self.assertEqual(t2, [1001, 1002, 1003])

    def test_tcd3_multiperiodo_usa_absid_tcd2_deslocado(self):
        cfg = self.cfg_off()
        d = self.tmp / "saida" / NOME / "TCD3"
        d.mkdir(parents=True, exist_ok=True)
        pd.DataFrame([{"AbsId_TCD2": 1001, "EfctFrom": "2026-01-01", "EfctTo": "2026-06-30"},
                      {"AbsId_TCD2": 1001, "EfctFrom": "2026-07-01", "EfctTo": None},
                      {"AbsId_TCD2": 1002, "EfctFrom": "2026-01-01", "EfctTo": None},
                      {"AbsId_TCD2": 1003, "EfctFrom": "2026-01-01", "EfctTo": None}]
                     ).to_excel(d / "TCD3_CARGA.xlsx", index=False)
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        ls = self.inserts("TCD3", "TCD3_INSERT")
        ids = [int(re.search(r"VALUES \((\d+),", l).group(1)) for l in ls]
        t2 = [int(re.search(r"VALUES \(\d+,\d+,(\d+),", l).group(1)) for l in ls]
        self.assertEqual(len(ls), 4, "uma linha por vigência")
        self.assertEqual(t2, [1001, 1001, 1002, 1003], "Tcd2Id de cada linha")
        self.assertEqual(ids, list(range(2001, 2001 + len(ls))), "AbsId em offset+1..offset+N")

    def test_tcd5_faixa(self):
        cfg = self.cfg_off()
        g3 = self.rodar("gerar_tcd3.py", cfg)
        self.assertEqual(g3.returncode, 0, g3.stderr)
        d = self.tmp / "saida" / NOME / "TCD5"
        d.mkdir(parents=True)
        pd.DataFrame([{"AbsId_TCD3": 2001, "UsageCode": 1, "TaxCode": "X"},
                      {"AbsId_TCD3": 2002, "UsageCode": 2, "TaxCode": "X"}]
                     ).to_excel(d / "TCD5_CARGA.xlsx", index=False)
        o = self.tmp / "ousg.xlsx"
        pd.DataFrame([{"OUSG_ID": 1, "Utilizacao": "A"}]).to_excel(o, index=False)
        cfg2 = yaml.safe_load(cfg.read_text(encoding="utf-8"))
        cfg2["ousg"] = {"extracao": str(o)}
        cfg.write_text(yaml.safe_dump(cfg2), encoding="utf-8")
        r = self.rodar("gerar_tcd5.py", cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        ids = [int(re.search(r"VALUES \((\d+),", l).group(1))
               for l in self.inserts("TCD5", "TCD5_INSERT")]
        self.assertEqual(ids, [3001, 3002])

    def test_tcd5_absid_tcd3_sem_deslocamento_para(self):
        """AbsId_TCD3 sem o offset (1 em vez de 2001) cai fora da faixa desta carga: para."""
        cfg = self.cfg_off()
        g3 = self.rodar("gerar_tcd3.py", cfg)
        self.assertEqual(g3.returncode, 0, g3.stderr)
        d = self.tmp / "saida" / NOME / "TCD5"
        d.mkdir(parents=True)
        pd.DataFrame([{"AbsId_TCD3": 1, "UsageCode": 1, "TaxCode": "X"}]
                     ).to_excel(d / "TCD5_CARGA.xlsx", index=False)
        o = self.tmp / "ousg.xlsx"
        pd.DataFrame([{"OUSG_ID": 1, "Utilizacao": "A"}]).to_excel(o, index=False)
        cfg2 = yaml.safe_load(cfg.read_text(encoding="utf-8"))
        cfg2["ousg"] = {"extracao": str(o)}
        cfg.write_text(yaml.safe_dump(cfg2), encoding="utf-8")
        r = self.rodar("gerar_tcd5.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("AbsId_TCD3 1", r.stderr)
        self.assertIn("2001", r.stderr)
        self.assertFalse((d.parent / "TCD5" / "TCD5_INSERT.sql").exists())

    def test_disporder_sem_coluna_comeca_em_max_mais_1(self):
        linhas = [{k: v for k, v in l.items() if k != "DispOrder"} for l in self.LINHAS]
        cfg = self.cfg_off(linhas)
        self.rodar("gerar_tcd2.py", cfg)
        disp = [int(re.search(r"VALUES \(\d+,\d+,(\d+),", l).group(1))
                for l in self.inserts("TCD2", "TCD2_INSERT")]
        self.assertEqual(disp, [41, 42, 10])

    def test_sem_offset_para(self):
        cfg = self.montar(grade(self.LINHAS))
        c = yaml.safe_load(cfg.read_text(encoding="utf-8"))
        del c["offset"]
        cfg.write_text(yaml.safe_dump(c), encoding="utf-8")
        r = self.rodar("gerar_tcd2.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("offset.tcd2", r.stderr)

    def test_offset_sem_disp_order_max_para(self):
        cfg = self.montar(grade(self.LINHAS), offset={"tcd2": 10, "tcd3": 0, "tcd5": 0})
        r = self.rodar("gerar_tcd2.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("disp_order_max", r.stderr)


class TestColunaTcdId(Base):
    """TcdId existe só em algumas bases: o gerador lê a lista de colunas do config."""

    LINHAS = [{"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": 1, "KeyFld_1_V": "A"}]

    def _tcd5(self, colunas5):
        cfg = self.montar(grade(self.LINHAS), colunas={"tcd3": COLS3, "tcd5": colunas5})
        g3 = self.rodar("gerar_tcd3.py", cfg)
        self.assertEqual(g3.returncode, 0, g3.stderr)
        d = self.tmp / "saida" / NOME / "TCD5"
        d.mkdir(parents=True)
        pd.DataFrame([{"AbsId_TCD3": 1, "UsageCode": 1, "TaxCode": "X"}]
                     ).to_excel(d / "TCD5_CARGA.xlsx", index=False)
        o = self.tmp / "ousg.xlsx"
        pd.DataFrame([{"OUSG_ID": 1, "Utilizacao": "A"}]).to_excel(o, index=False)
        c = yaml.safe_load(cfg.read_text(encoding="utf-8"))
        c["ousg"] = {"extracao": str(o)}
        cfg.write_text(yaml.safe_dump(c), encoding="utf-8")
        return cfg

    def test_tcd3_com_coluna(self):
        cfg = self.montar(grade(self.LINHAS))
        self.assertEqual(self.rodar("gerar_tcd3.py", cfg).returncode, 0)
        l = self.inserts("TCD3", "TCD3_INSERT")[0]
        self.assertIn('"AbsId","TcdId","Tcd2Id"', l)
        self.assertIn("VALUES (1,7,1,", l)

    def test_tcd3_sem_coluna(self):
        cols = [c for c in COLS3 if c != "TcdId"]
        cfg = self.montar(grade(self.LINHAS), colunas={"tcd3": cols, "tcd5": COLS5})
        self.assertEqual(self.rodar("gerar_tcd3.py", cfg).returncode, 0)
        l = self.inserts("TCD3", "TCD3_INSERT")[0]
        self.assertNotIn("TcdId", l)
        self.assertIn("VALUES (1,1,", l)

    def test_tcd3_sem_coluna_nao_exige_otcd(self):
        cols = [c for c in COLS3 if c != "TcdId"]
        cfg = self.montar(grade(self.LINHAS), otcd={}, colunas={"tcd3": cols, "tcd5": COLS5})
        self.assertEqual(self.rodar("gerar_tcd3.py", cfg).returncode, 0)

    def test_tcd5_com_coluna(self):
        r = self.rodar("gerar_tcd5.py", self._tcd5(COLS5))
        self.assertEqual(r.returncode, 0, r.stderr)
        l = self.inserts("TCD5", "TCD5_INSERT")[0]
        self.assertIn('"AbsId","TcdId","Tcd3Id"', l)

    def test_tcd5_sem_coluna(self):
        r = self.rodar("gerar_tcd5.py", self._tcd5([c for c in COLS5 if c != "TcdId"]))
        self.assertEqual(r.returncode, 0, r.stderr)
        l = self.inserts("TCD5", "TCD5_INSERT")[0]
        self.assertNotIn("TcdId", l)
        self.assertIn('"AbsId","Tcd3Id"', l)

    def test_lista_de_colunas_ausente_para(self):
        cfg = self.montar(grade(self.LINHAS))
        c = yaml.safe_load(cfg.read_text(encoding="utf-8"))
        del c["colunas"]
        cfg.write_text(yaml.safe_dump(c), encoding="utf-8")
        r = self.rodar("gerar_tcd3.py", cfg)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("colunas.tcd3", r.stderr)


class TestConfigExampleOffsetTcd2(Base):
    """Copiar o config.example com offset.tcd2 > 0 sem preencher disp_order_max tem de parar."""

    def test_exemplo_com_offset_tcd2_para_sem_disp_order_max(self):
        ex = yaml.safe_load((RAIZ / "config.example.yaml").read_text(encoding="utf-8"))
        ex["projeto"]["nome"] = NOME
        ex["saida"] = "saida"
        ex["offset"] = {"tcd2": 1, "tcd3": 0, "tcd5": 0}
        cfg = self.montar(
            grade([{"Prioridade": 1, "AbsId_TCD1": 101, "DispOrder": 1, "KeyFld_1_V": "A"}]), **ex
        )
        r = self.rodar("gerar_tcd2.py", cfg)
        self.assertNotEqual(r.returncode, 0, "gerou TCD2 com disp_order_max nulo e offset > 0")
        self.assertIn("disp_order_max obrigatório", r.stderr)
        self.assertFalse((self.tmp / "saida" / NOME / "TCD2" / "TCD2_INSERT.sql").exists())


class TestConfigExample(unittest.TestCase):
    """config.example.yaml traz as chaves de offset, DispOrder e colunas que os geradores exigem."""

    def setUp(self):
        self.texto = (RAIZ / "config.example.yaml").read_text(encoding="utf-8")
        self.cfg = yaml.safe_load(self.texto)

    def test_chaves_novas_existem(self):
        self.assertEqual(self.cfg["offset"], {"tcd2": 0, "tcd3": 0, "tcd5": 0})
        self.assertIsNone(self.cfg["disp_order_max"], "nulo liga a guarda; {} a desliga")
        self.assertEqual(self.cfg["colunas"], {"tcd3": [], "tcd5": []})

    def test_secoes_antigas_continuam_e_nao_duplicam(self):
        self.assertIs(self.cfg["tcd3"]["modo_teste"], True)
        self.assertEqual(self.cfg["tcd5"]["batch_size"], 500)
        for chave in ("tcd3:", "tcd5:"):
            self.assertEqual(sum(1 for l in self.texto.splitlines() if l.startswith(chave)), 1, chave)


if __name__ == "__main__":
    unittest.main()
