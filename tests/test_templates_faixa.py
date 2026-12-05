# -*- coding: utf-8 -*-
"""Q22/Q27/Q29 contam só a faixa da carga (<FAIXA_INI>..<FAIXA_FIM>), nunca a MI inteira."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

SQL = Path(__file__).resolve().parent.parent / "templates" / "sql"
TEMPLATES = {
    "Q22_TCD2_validar.sql": "T2",
    "Q27_TCD3_validar.sql": "T3",
    "Q29_TCD5_validar.sql": "T5",
}
MI_TEMPLATES = ("Q27_TCD3_validar.sql", "Q29_TCD5_validar.sql")


def render(nome: str, ini: int, fim: int) -> str:
    s = (SQL / nome).read_text(encoding="utf-8")
    return s.replace("<FAIXA_INI>", str(ini)).replace("<FAIXA_FIM>", str(fim))


def selects(sql: str) -> list[str]:
    """Blocos SELECT ... FROM, separados por UNION ALL ou ';'."""
    corpo = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    partes = re.split(r"UNION ALL|;", corpo)
    return [p for p in partes if re.search(r"\bSELECT\b", p)]


class TestFaixa(unittest.TestCase):
    def test_render_substitui_placeholders_e_filtra_faixa(self):
        for nome, alias in TEMPLATES.items():
            with self.subTest(nome):
                out = render(nome, 1001, 1500)
                self.assertNotIn("<FAIXA_", out)
                self.assertIn(f'{alias}."AbsId" BETWEEN 1001 AND 1500', out)

    def test_todo_select_tem_o_filtro(self):
        for nome, alias in TEMPLATES.items():
            with self.subTest(nome):
                blocos = selects(render(nome, 1, 9))
                self.assertGreaterEqual(len(blocos), 2)
                for b in blocos:
                    self.assertIn(f'{alias}."AbsId" BETWEEN 1 AND 9', b)

    def test_template_cru_tem_os_placeholders(self):
        for nome in TEMPLATES:
            s = (SQL / nome).read_text(encoding="utf-8")
            self.assertIn("<FAIXA_INI>", s)
            self.assertIn("<FAIXA_FIM>", s)

    def test_select_de_q27_q29_filtra_mi(self):
        for nome in MI_TEMPLATES:
            with self.subTest(nome):
                blocos = selects(render(nome, 1, 9))
                self.assertGreaterEqual(len(blocos), 3)
                for b in blocos:
                    if "TCD5_sem_TCD3" in b:
                        continue  # órfão não tem cadeia até OTCD: o tipo não é filtrável (Q29 linha 4)
                    self.assertIn("\"TcdType\" = 'MI'", b)

    def test_tcd3_e_tcd5_nao_usam_tcdid(self):
        for nome in MI_TEMPLATES:
            with self.subTest(nome):
                self.assertNotRegex(render(nome, 1, 9), r'T[35]\."TcdId"')

    def test_q27_compara_efctto_com_timestamp_literal(self):
        s = render("Q27_TCD3_validar.sql", 1, 9)
        self.assertIn('"EfctTo" = TIMESTAMP \'2099-12-31 00:00:00\'', s)
        self.assertIsNone(re.search(r'"EfctTo"\s*=\s*\'', s))

    def test_orfao_usa_left_join_e_nao_some(self):
        blocos = [b for b in selects(render("Q29_TCD5_validar.sql", 1, 9)) if "TCD5_sem_TCD3" in b]
        self.assertEqual(len(blocos), 1)
        self.assertIn("LEFT JOIN TCD3", blocos[0])
        self.assertIn('T3."AbsId" IS NULL', blocos[0])
        self.assertNotIn("INNER JOIN", blocos[0])

    def test_orfao_sem_joins_mortos(self):
        """TCD2/TCD1/OTCD depois de um órfão são sempre NULL: JOIN sem efeito, não volta."""
        blocos = [b for b in selects(render("Q29_TCD5_validar.sql", 1, 9)) if "TCD5_sem_TCD3" in b]
        self.assertEqual(len(blocos), 1)
        for tab in ("TCD2", "TCD1", "OTCD"):
            self.assertNotIn(f"JOIN {tab} ", blocos[0])


if __name__ == "__main__":
    unittest.main()
