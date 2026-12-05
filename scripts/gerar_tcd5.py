# -*- coding: utf-8 -*-
"""TCD5: UsageCode = OUSG.ID da extração DESTE projeto. Não inventa ID."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_tcd import (
    arg_config,
    batch_size,
    load_config,
    map_uso,
    nval,
    offset_camada,
    require_projeto,
    saida_camada,
    sql_num,
    sql_str,
    tem_tcdid,
    write_batches,
)

import pandas as pd


def load_ousg(path: Path):
    ext = pd.read_excel(path, sheet_name=0, dtype=object)
    col_id = "ID_Interno" if "ID_Interno" in ext.columns else "OUSG_ID"
    col_uso = "Codigo" if "Codigo" in ext.columns else "Utilizacao"
    by_exact, by_norm = {}, {}
    from lib_tcd import norm_uso

    for _, r in ext.iterrows():
        uso = nval(r.get(col_uso) or r.get("Usage"))
        oid = pd.to_numeric(r.get(col_id) or r.get("ID"), errors="coerce")
        if not uso or pd.isna(oid):
            continue
        oid = int(oid)
        by_exact[uso] = min(oid, by_exact.get(uso, oid))
        n = norm_uso(uso)
        if n not in by_norm or oid < by_norm[n][1]:
            by_norm[n] = (uso, oid)
    return by_exact, by_norm


def faixa_tcd3(cfg: dict) -> tuple[int, int]:
    """Faixa de AbsId da TCD3 desta carga: offset.tcd3+1 .. offset.tcd3+N (N = TCD3 gerados)."""
    off3 = offset_camada(cfg, "tcd3")
    grade3 = saida_camada(cfg, "TCD3") / "TCD3_GRADE.xlsx"
    if not grade3.exists():
        raise SystemExit(
            f"{grade3} não existe. Rode scripts/gerar_tcd3.py antes: a faixa de AbsId_TCD3 "
            "vem das vigências realmente geradas."
        )
    n = len(pd.read_excel(grade3, sheet_name=0))
    return off3 + 1, off3 + n


def absid_tcd3(valor, ini: int, fim: int) -> int:
    """AbsId_TCD3 da planilha tem de cair na faixa desta carga. Fora = para, sem gerar."""
    n = pd.to_numeric(valor, errors="coerce")
    if pd.isna(n) or n != int(n) or not ini <= int(n) <= fim:
        raise SystemExit(
            f"AbsId_TCD3 {valor!r} fora da faixa desta carga {ini}..{fim} "
            "(offset.tcd3 + TCD3 gerados). Use os AbsId de TCD3/TCD3_GRADE.xlsx, não o da planilha antiga."
        )
    return int(n)


def main():
    cfg = load_config(arg_config())
    nome = require_projeto(cfg)
    ousg_path = (cfg.get("ousg") or {}).get("extracao")
    if not ousg_path:
        raise SystemExit("ousg.extracao obrigatório (export Q03 DESTE CompanyDB)")
    src5 = saida_camada(cfg, "TCD5") / "TCD5_CARGA.xlsx"
    if not src5.exists():
        raise SystemExit(
            f"{src5} não existe. Monte TCD5_CARGA deste projeto com "
            "AbsId_TCD3, UsageCode (ou Usage_texto), TaxCode, ExpTaxCode, PurTaxCode."
        )
    com_tcdid = tem_tcdid(cfg, "tcd5")
    off5 = offset_camada(cfg, "tcd5")
    otcd = (cfg.get("otcd") or {}).get("abs_id")
    if com_tcdid:
        if not otcd:
            raise SystemExit("otcd.abs_id obrigatório (Q01 neste CompanyDB).")
        otcd = int(otcd)
    by_exact, by_norm = load_ousg(Path(ousg_path))
    df = pd.read_excel(src5, sheet_name=0)
    ini3, fim3 = faixa_tcd3(cfg)
    inserts, bloqueados = [], []
    batch = batch_size(cfg)
    absid = off5
    for _, r in df.iterrows():
        tcd3 = absid_tcd3(r.get("AbsId_TCD3"), ini3, fim3)
        oid = r.get("UsageCode")
        if pd.isna(oid) or oid == "":
            oid, sap, como = map_uso(nval(r.get("Usage_texto")), by_exact, by_norm)
            if oid is None:
                bloqueados.append({"AbsId_TCD3": tcd3, "motivo": como, "Usage_texto": r.get("Usage_texto")})
                continue
        else:
            oid = int(oid)
        tax, exp, pur = nval(r.get("TaxCode")), nval(r.get("ExpTaxCode")), nval(r.get("PurTaxCode"))
        absid += 1
        cols = '"AbsId","TcdId","Tcd3Id"' if com_tcdid else '"AbsId","Tcd3Id"'
        ids = f"{absid},{otcd},{tcd3}" if com_tcdid else f"{absid},{tcd3}"
        inserts.append(
            "INSERT INTO TCD5 "
            f'({cols},"UsageCode","TaxCode","ExpTaxCode","PurTaxCode") '
            f"VALUES ({ids},{sql_num(oid)},{sql_str(tax)},{sql_str(exp)},{sql_str(pur)});"
        )
    out = saida_camada(cfg, "TCD5")
    header = [
        f"-- TCD5 projeto={nome}. UsageCode=OUSG.ID desta base.",
        f"-- Faixa AbsId {off5 + 1}..{off5 + len(inserts)} (offset {off5}). TcdId: {'sim' if com_tcdid else 'nao'}.",
        f"-- Gerados {len(inserts)}. Bloqueados {len(bloqueados)} (sem OUSG — nao inventar).",
        "",
    ]
    write_batches(inserts, out, "TCD5_INSERT", batch, header)
    if bloqueados:
        pd.DataFrame(bloqueados).to_excel(out / "BLOQUEADOS.xlsx", index=False)
    print(nome, "TCD5", len(inserts), "bloqueados", len(bloqueados))


if __name__ == "__main__":
    main()
