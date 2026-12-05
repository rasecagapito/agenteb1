# -*- coding: utf-8 -*-
"""Exporta as grades TCD já produzidas para um JSON canônico N5 (um objeto MI).

Uso:
    python scripts/exportar_canonico.py <pasta_saida_do_projeto> <arquivo_saida.json> [--skip 21,22]

`<pasta_saida_do_projeto>` contém TCD2/TCD2_CARGA.xlsx, TCD3/TCD3_CARGA.xlsx (opcional)
e TCD5/TCD5_CARGA.xlsx, mais dois extratos deste CompanyDB:
- TCD1/TCD1_EXTRATO.xlsx (resultado de templates/sql/Q02_TCD1.sql): KeyFld por prioridade.
- OUSG/OUSG_HANA.xlsx (prioridade) ou OUSG/OUSG_SQL.xlsx (fallback), colunas OUSG_ID e
  Utilizacao (Q03_OUSG.sql): descrição de cada UsageCode. Nenhum dos dois -> erro.
Nada de SAP, nada de config.yaml, nada de SQL.

Saída: mapa com chaves nomeadas: TcdType, tcd1 (prioridade -> KeyFld_1..5),
combinacoes (aninhado: vigencias -> utilizacoes) e usos (UsageCode -> descrição).

O JSON não tem AbsId. Identidade: prioridade + valores de chave (combinação),
EfctFrom (vigência), utilização (UsageCode e/ou nome). Os AbsId das grades
(AbsId_TCD2 na TCD3, AbsId_TCD3 na TCD5) só servem aqui dentro para ligar as
camadas; são recalculados com a mesma regra dos geradores e descartados.

Erra (com linha e motivo) em vez de gerar período aberto por engano.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_tcd import nval  # noqa: E402

SENTINELAS_ABERTO = ("2099-12-31", "9999-12-31")
CHAVES = [f"KeyFld_{i}_V" for i in range(1, 6)]


class ErroExportacao(Exception):
    """Erro de validação da grade. Mensagem já traz arquivo, linha e motivo."""


def _data(v, *, aberto_ok: bool):
    """Data estrita. Vazio -> None só se aberto_ok. Texto inválido -> erro, nunca None.

    Devolve (date|None, motivo|None).
    """
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        s = None
    elif isinstance(v, (datetime, pd.Timestamp)):
        return v.date(), None
    elif isinstance(v, date):
        return v, None
    else:
        s = nval(v)
    if s is None:
        return (None, None) if aberto_ok else (None, "data vazia")
    if s[:10] in SENTINELAS_ABERTO:
        return (None, None) if aberto_ok else (None, f"{s[:10]} não é início válido")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}( 00:00:00)?", s):
        return None, f"data inválida '{s}' (esperado AAAA-MM-DD)"
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").date(), None
    except ValueError:
        return None, f"data inválida '{s}'"


def _chave(v):
    """Slot de chave: vazio -> None. ID vindo do Excel como '12.0' -> '12'. '0' é valor, não vazio."""
    s = nval(v)
    if s is None:
        return None
    if re.fullmatch(r"-?\d+\.0", s):
        s = s[:-2]
    return s


def _int(v):
    n = pd.to_numeric(v, errors="coerce")
    return None if pd.isna(n) else int(n)


def _ler(pasta: Path, camada: str, obrigatorio: bool):
    src = pasta / camada / f"{camada}_CARGA.xlsx"
    if not src.exists():
        if obrigatorio:
            raise ErroExportacao(f"{src} não existe.")
        return None, src
    return pd.read_excel(src, sheet_name=0), src


def _ler_extrato(pasta: Path, rel: str):
    src = pasta / rel
    if not src.exists():
        return None, src
    return pd.read_excel(src, sheet_name=0), src


def _carregar_tcd1(pasta: Path):
    """Extrato Q02 -> ({prioridade: {...}}, {AbsId_TCD1: prioridade})."""
    df, src = _ler_extrato(pasta, "TCD1/TCD1_EXTRATO.xlsx")
    if df is None:
        raise ErroExportacao(
            f"{src} não existe. Rode templates/sql/Q02_TCD1.sql neste CompanyDB e salve o resultado "
            "como TCD1/TCD1_EXTRATO.xlsx na pasta de saída do projeto."
        )
    _exigir_colunas(df, src, ["AbsId_TCD1", "Prioridade"] + [f"KeyFld_{i}" for i in range(1, 6)])
    por_prio: dict[int, dict] = {}
    por_abs: dict[int, int] = {}
    for k, r in df.iterrows():
        prio = _int(r["Prioridade"])
        if prio is None:
            raise ErroExportacao(f"{src.name} linha {k + 2}: Prioridade vazia ou inválida.")
        if prio in por_prio:
            raise ErroExportacao(f"{src.name} linha {k + 2}: prioridade {prio} repetida no extrato.")
        por_prio[prio] = {f"KeyFld_{i}": _chave(r.get(f"KeyFld_{i}")) for i in range(1, 6)}
        ab = _int(r["AbsId_TCD1"])
        if ab is not None:
            por_abs[ab] = prio
    return por_prio, por_abs


def _carregar_ousg(pasta: Path) -> dict[str, str]:
    """HANA primeiro, SQL como fallback. Nenhum -> erro. Devolve {OUSG_ID: descrição}."""
    df, src = _ler_extrato(pasta, "OUSG/OUSG_HANA.xlsx")
    if df is None:
        df, src = _ler_extrato(pasta, "OUSG/OUSG_SQL.xlsx")
    if df is None:
        raise ErroExportacao(
            f"Extrato de utilização ausente: nem {pasta / 'OUSG' / 'OUSG_HANA.xlsx'} "
            f"nem {pasta / 'OUSG' / 'OUSG_SQL.xlsx'}. Rode templates/sql/Q03_OUSG.sql neste "
            "CompanyDB (HANA de preferência) e salve com as colunas OUSG_ID e Utilizacao."
        )
    _exigir_colunas(df, src, ["OUSG_ID", "Utilizacao"])
    mapa: dict[str, str] = {}
    for k, r in df.iterrows():
        cod = _chave(r["OUSG_ID"])
        desc = nval(r["Utilizacao"])
        if cod is None:
            continue
        if desc is None:
            raise ErroExportacao(f"{src.name} linha {k + 2}: OUSG_ID {cod} sem descrição.")
        mapa[cod] = desc
    return mapa


def _exigir_colunas(df, src, cols):
    falta = [c for c in cols if c not in df.columns]
    if falta:
        raise ErroExportacao(f"{src.name}: faltam colunas {falta}.")


def _ordem_grade(df: pd.DataFrame, skip: set[int]) -> pd.DataFrame:
    """Mesma ordem dos geradores (skip, Prioridade/DispOrder estável), guardando a linha do Excel."""
    df = df.copy()
    df["_ln"] = df.index + 2
    prio = pd.to_numeric(df["Prioridade"], errors="coerce")
    df = df[~prio.isin(skip)] if skip else df
    ordem = [c for c in ("Prioridade", "DispOrder") if c in df.columns]
    return df.sort_values(ordem, kind="stable").reset_index(drop=True)


def _validar_periodos(rotulo: str, periodos: list[dict], erros: list[str]):
    """periodos: dicts com from (date), to (date|None), ln. Sobreposição e 2º aberto -> erro."""
    seq = sorted(periodos, key=lambda p: p["from"])
    for a, b in zip(seq, seq[1:]):
        if a["to"] is None:
            erros.append(
                f"{rotulo}: período aberto desde {a['from']} (linha {a['ln']}) e outro depois, "
                f"{b['from']} (linha {b['ln']}). Só a última vigência pode ficar aberta."
            )
        elif a["to"] >= b["from"]:
            erros.append(
                f"{rotulo}: períodos sobrepostos {a['from']}..{a['to']} (linha {a['ln']}) "
                f"e {b['from']}.. (linha {b['ln']})."
            )


def exportar(pasta: Path, skip: set[int] | None = None) -> dict:
    pasta = Path(pasta)
    skip = skip or set()
    erros: list[str] = []
    tcd1_prio, tcd1_abs = _carregar_tcd1(pasta)
    ousg = _carregar_ousg(pasta)

    # ---------------- TCD2: prioridades e combinações
    df2, src2 = _ler(pasta, "TCD2", True)
    _exigir_colunas(df2, src2, ["Prioridade"])
    g2 = _ordem_grade(df2, skip)

    combs: list[dict] = []
    por_id: dict[int, dict] = {}  # numeração interna = a dos geradores (linha pós-skip)
    vistas: dict[tuple, int] = {}
    for i, r in g2.iterrows():
        ln = int(r["_ln"])
        prio = _int(r["Prioridade"])
        if prio is None:
            erros.append(f"{src2.name} linha {ln}: Prioridade vazia ou inválida.")
            continue
        vals = [_chave(r.get(c)) for c in CHAVES]
        ident = (prio, tuple(vals))
        if ident in vistas:
            erros.append(
                f"{src2.name} linha {ln}: combinação repetida (igual à linha {vistas[ident]}). "
                "Duas linhas com a mesma prioridade e chaves tornam a vigência ambígua."
            )
            continue
        vistas[ident] = ln
        comb = {"Prioridade": prio, **dict(zip(CHAVES, vals)), "vigencias": [], "_ln": ln,
                "_abs1": _int(r.get("AbsId_TCD1")) if "AbsId_TCD1" in g2.columns else None}
        combs.append(comb)
        por_id[i + 1] = comb

    # ---------------- TCD3: vigências
    df3, src3 = _ler(pasta, "TCD3", False)
    vig_por_id: dict[int, dict] = {}  # AbsId_TCD3 interno -> vigência (para ligar a TCD5)

    def nova_vig(ln, de, ate):
        return {"EfctFrom": de.isoformat(), "EfctTo": ate.isoformat() if ate else None,
                "TaxCode": None, "utilizacoes": [], "_ln": ln, "_from": de, "_to": ate}

    if df3 is not None:
        _exigir_colunas(df3, src3, ["AbsId_TCD2", "EfctFrom"])
        lidas = []  # (tcd2, from, to, ln)
        for k, r in df3.iterrows():
            ln = k + 2
            t2 = _int(r.get("AbsId_TCD2"))
            if t2 is None or t2 not in por_id:
                erros.append(f"{src3.name} linha {ln}: AbsId_TCD2 '{r.get('AbsId_TCD2')}' "
                             "não corresponde a nenhuma linha da TCD2 (pós-skip).")
                continue
            de, m1 = _data(r.get("EfctFrom"), aberto_ok=False)
            ate, m2 = _data(r.get("EfctTo"), aberto_ok=True) if "EfctTo" in df3.columns else (None, None)
            if m1 or m2:
                erros.append(f"{src3.name} linha {ln}: EfctFrom: {m1}" if m1
                             else f"{src3.name} linha {ln}: EfctTo: {m2}")
                continue
            if ate is not None and ate < de:
                erros.append(f"{src3.name} linha {ln}: EfctTo {ate} anterior a EfctFrom {de}.")
                continue
            lidas.append((t2, de, ate, ln))
        # numeração interna da TCD3: ordem (tcd2, from), como o gerador
        lidas.sort(key=lambda x: (x[0], x[1]))
        for n, (t2, de, ate, ln) in enumerate(lidas, start=1):
            v = nova_vig(ln, de, ate)
            por_id[t2]["vigencias"].append(v)
            vig_por_id[n] = v
    else:
        if "EfctFrom" not in g2.columns:
            raise ErroExportacao(
                "Sem TCD3/TCD3_CARGA.xlsx e sem coluna EfctFrom na TCD2_CARGA.xlsx: "
                "não há vigência para exportar (modo teste com test_from fica fora desta fase)."
            )
        for i, r in g2.iterrows():
            if (i + 1) not in por_id:
                continue
            ln = int(r["_ln"])
            de, m1 = _data(r.get("EfctFrom"), aberto_ok=False)
            ate, m2 = _data(r.get("EfctTo"), aberto_ok=True) if "EfctTo" in g2.columns else (None, None)
            if m1 or m2:
                erros.append(f"{src2.name} linha {ln}: EfctFrom: {m1}" if m1
                             else f"{src2.name} linha {ln}: EfctTo: {m2}")
                continue
            if ate is not None and ate < de:
                erros.append(f"{src2.name} linha {ln}: EfctTo {ate} anterior a EfctFrom {de}.")
                continue
            v = nova_vig(ln, de, ate)
            por_id[i + 1]["vigencias"].append(v)
            vig_por_id[i + 1] = v  # 1:1: AbsId_TCD3 = AbsId_TCD2

    tcd1_usadas: dict[int, dict] = {}
    for c in combs:
        p, ab = c["Prioridade"], c["_abs1"]
        if p not in tcd1_prio:
            erros.append(f"Prioridade {p} (linha {c['_ln']} da TCD2) não existe em TCD1_EXTRATO.xlsx.")
        elif ab is not None and ab not in tcd1_abs:
            erros.append(f"AbsId_TCD1 {ab} (linha {c['_ln']} da TCD2) não existe em TCD1_EXTRATO.xlsx.")
        elif ab is not None and tcd1_abs[ab] != p:
            erros.append(f"Linha {c['_ln']} da TCD2: AbsId_TCD1 {ab} é a prioridade {tcd1_abs[ab]} "
                         f"no extrato, mas a linha diz prioridade {p}.")
        else:
            tcd1_usadas[p] = tcd1_prio[p]
    for c in combs:
        rot = f"Prioridade {c['Prioridade']} {[c[k] for k in CHAVES]}"
        if not c["vigencias"]:
            erros.append(f"{rot} (linha {c['_ln']} da TCD2): sem nenhuma vigência.")
        _validar_periodos(rot, [{"from": v["_from"], "to": v["_to"], "ln": v["_ln"]}
                                for v in c["vigencias"]], erros)

    # ---------------- TCD5: utilizações
    usos: dict[str, str] = {}
    df5, src5 = _ler(pasta, "TCD5", True)
    _exigir_colunas(df5, src5, ["AbsId_TCD3"])
    if "UsageCode" not in df5.columns and "Usage_texto" not in df5.columns:
        erros.append(f"{src5.name}: precisa de UsageCode ou Usage_texto.")
    else:
        for k, r in df5.iterrows():
            ln = k + 2
            t3 = _int(r.get("AbsId_TCD3"))
            v = vig_por_id.get(t3) if t3 is not None else None
            if v is None:
                erros.append(f"{src5.name} linha {ln}: AbsId_TCD3 '{r.get('AbsId_TCD3')}' "
                             "não corresponde a nenhuma vigência.")
                continue
            code = _chave(r.get("UsageCode")) if "UsageCode" in df5.columns else None
            nome = nval(r.get("Usage_texto")) if "Usage_texto" in df5.columns else None
            if code is None and nome is None:
                erros.append(f"{src5.name} linha {ln}: utilização vazia (sem UsageCode nem Usage_texto).")
                continue
            ident = code if code is not None else nome
            if any((u["UsageCode"] if u["UsageCode"] is not None else u["utilizacao"]) == ident
                   for u in v["utilizacoes"]):
                erros.append(f"{src5.name} linha {ln}: utilização '{ident}' repetida na mesma vigência.")
                continue
            if code is not None:
                if code not in ousg:
                    erros.append(f"{src5.name} linha {ln}: UsageCode '{code}' não existe no extrato OUSG.")
                    continue
                nome = ousg[code]
                usos[code] = nome
            v["utilizacoes"].append({
                "utilizacao": nome, "UsageCode": code,
                "TaxCode": nval(r.get("TaxCode")), "ExpTaxCode": nval(r.get("ExpTaxCode")),
                "PurTaxCode": nval(r.get("PurTaxCode")),
            })

    if erros:
        raise ErroExportacao(f"{len(erros)} problema(s) nas grades:\n- " + "\n- ".join(erros))

    # ---------------- monta saída sem campos internos
    out_combs = []
    for c in combs:
        vigs = sorted(c["vigencias"], key=lambda v: v["_from"])
        out_combs.append({
            "Prioridade": c["Prioridade"],
            **{k: c[k] for k in CHAVES},
            "vigencias": [{k: v[k] for k in ("EfctFrom", "EfctTo", "TaxCode", "utilizacoes")}
                          for v in vigs],
        })
    return {
        "TcdType": "MI",
        "tcd1": {str(p): tcd1_usadas[p] for p in sorted(tcd1_usadas)},
        "combinacoes": out_combs,
        "usos": dict(sorted(usos.items())),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Exporta grades TCD para JSON canônico N5.")
    ap.add_argument("pasta", help="pasta de saída do projeto (com TCD2/, TCD3/, TCD5/)")
    ap.add_argument("saida", help="arquivo .json de saída")
    ap.add_argument("--skip", default="", help="prioridades a pular, ex.: 21,22 (como skip_prioridades)")
    a = ap.parse_args(argv)
    pasta = Path(a.pasta)
    if not pasta.is_dir():
        print(f"ERRO: pasta '{pasta}' não existe.", file=sys.stderr)
        return 2
    try:
        skip = {int(x) for x in a.skip.split(",") if x.strip()}
    except ValueError:
        print("ERRO: --skip deve ser lista de inteiros separados por vírgula.", file=sys.stderr)
        return 2
    try:
        dados = exportar(pasta, skip)
    except ErroExportacao as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 1
    Path(a.saida).write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    n_v = sum(len(c["vigencias"]) for c in dados["combinacoes"])
    print(f"OK {len(dados['tcd1'])} prioridade(s), {len(dados['combinacoes'])} combinação(ões), "
          f"{n_v} vigência(s) -> {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
