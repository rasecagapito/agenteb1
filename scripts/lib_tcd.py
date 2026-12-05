# -*- coding: utf-8 -*-
"""Funções compartilhadas da carga TCD. Sem CompanyDB, sem cliente fixo."""
from __future__ import annotations

import argparse
import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import yaml

PLACEHOLDERS_NOME = frozenset(
    {"", "NOME_DESTE_CLIENTE", "NOME_DO_PROJETO", "TODO", "xxx", "CHANGEME"}
)


def load_config(path: Path) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("config.yaml inválido")
    return data


def require_projeto(cfg: dict) -> str:
    nome = str((cfg.get("projeto") or {}).get("nome") or "").strip()
    if nome in PLACEHOLDERS_NOME:
        raise SystemExit(
            "projeto.nome obrigatório. Copie config.example.yaml e dê o nome DESTE cliente/carga."
        )
    return nome


def saida_camada(cfg: dict, camada: str) -> Path:
    nome = require_projeto(cfg)
    root = Path(cfg.get("saida") or "saida")
    d = root / nome / camada
    d.mkdir(parents=True, exist_ok=True)
    return d


def nval(v):
    if v is None or pd.isna(v):
        return None
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, date):
        return v.isoformat()
    s = str(v).strip()
    if s.endswith(" 00:00:00"):
        s = s[:10]
    if s in ("nan", "NaT", "None", "#N/A", "#N/D", ""):
        return None
    return s


def sap_val(chave, val, grupo_item_map: dict | None = None):
    v = nval(val)
    if v is None:
        return None
    chave_u = (nval(chave) or "").strip()
    mp = grupo_item_map or {}
    if chave_u == "Grupo de Itens":
        return str(mp.get(v, v))
    if chave_u == "Filial":
        try:
            return str(int(float(v)))
        except Exception:
            return v
    if re.fullmatch(r"-?\d+\.0", v):
        return v[:-2]
    return v


def sql_str(v) -> str:
    if v is None:
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"


def sql_num(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "NULL"
    return str(int(v))


def ktuple(vals) -> tuple:
    return tuple("" if x is None else str(x) for x in vals)


def to_date(v):
    s = nval(v)
    if not s:
        return None
    if s in ("2099-12-31", "9999-12-31"):
        return None
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").date()
    except Exception:
        return None


def covers(dfrom, dto, d) -> bool:
    if dfrom is None or dfrom > d:
        return False
    if dto is None:
        return True
    return dto >= d


def norm_uso(s: str) -> str:
    s = str(s).upper()
    s = s.translate(str.maketrans("ÁÀÃÂÉÊÍÓÔÕÚÜÇ", "AAAAEEIOOOUUC"))
    return re.sub(r"[^A-Z0-9]", "", s)


def map_uso(txt, by_exact: dict, by_norm: dict):
    if not txt:
        return None, None, "SEM_USO"
    if txt in by_exact:
        return by_exact[txt], txt, "EXATO"
    n = norm_uso(txt)
    if n in by_norm:
        sap, oid = by_norm[n]
        return oid, sap, "SINONIMO"
    return None, None, "AUSENTE"


def write_batches(inserts: list[str], out_dir: Path, stem: str, batch_size: int, header: list[str]):
    total = len(inserts)
    nlot = max(1, (total + batch_size - 1) // batch_size) if total else 0
    for old in out_dir.glob(f"{stem}_p*.sql"):
        old.unlink()
    if total == 0:
        (out_dir / f"{stem}.sql").write_text("-- nenhum INSERT\n", encoding="utf-8")
        return
    if total <= batch_size:
        lines = header + inserts + ["", "COMMIT;", ""]
        (out_dir / f"{stem}.sql").write_text("\n".join(lines), encoding="utf-8")
        return
    for i in range(nlot):
        chunk = inserts[i * batch_size : (i + 1) * batch_size]
        a1 = i * batch_size + 1
        a2 = i * batch_size + len(chunk)
        lines = [
            f"-- {stem} lote {i + 1:02d}/{nlot:02d}. linhas {a1}-{a2} de {total}.",
            "-- HANA Studio: um arquivo por vez.",
            "",
            *chunk,
            "",
            "COMMIT;",
            "",
        ]
        (out_dir / f"{stem}_p{i + 1:02d}.sql").write_text("\n".join(lines), encoding="utf-8")
    idx = header + [
        f"-- NAO executar este indice. Use {stem}_p01.sql ... p{nlot:02d}.sql",
        f"-- Total esperado = {total}",
        "",
    ]
    (out_dir / f"{stem}.sql").write_text("\n".join(idx), encoding="utf-8")

def batch_size(cfg: dict) -> int:
    """Lote de INSERT para o HANA Studio. `hana.batch_size` manda; `tcd5.batch_size` é o legado."""
    h = (cfg.get("hana") or {}).get("batch_size")
    t5 = (cfg.get("tcd5") or {}).get("batch_size")
    return int(h or t5 or 500)


def ler_grade_tcd2(cfg: dict) -> pd.DataFrame:
    """Grade TCD2 desta carga: filtrada por `skip_prioridades`, ordenada e numerada.

    Contrato de identidade — TCD2 e TCD3 dependem dele:
        linha i (1-based, DEPOIS do skip)  =>  TCD2.AbsId = offset.tcd2 + i  e  TCD3.Tcd2Id aponta para esse AbsId deslocado

    Todo gerador que precise da grade DEVE chamar esta função. Ler o xlsx direto
    reintroduz o desalinhamento entre camadas quando `skip_prioridades` não é vazio.
    A coluna `AbsId` do retorno é calculada aqui e sobrescreve a do arquivo, se houver.
    """
    src = saida_camada(cfg, "TCD2") / "TCD2_CARGA.xlsx"
    nome = require_projeto(cfg)
    if not src.exists():
        raise SystemExit(
            f"{src} não existe. Monte a grade TCD2 DESTA carga ({nome}) com colunas "
            "Prioridade, AbsId_TCD1, DispOrder, KeyFld_1_V..5_V "
            "(EfctFrom/EfctTo se a TCD3 for de produção)."
        )
    df = pd.read_excel(src, sheet_name=0)
    if "AbsId_TCD1" not in df.columns:
        raise SystemExit(f"{src} sem coluna AbsId_TCD1 (AbsId da TCD1 deste CompanyDB).")
    skip = {int(x) for x in (cfg.get("skip_prioridades") or [])}
    if skip:
        if "Prioridade" not in df.columns:
            raise SystemExit(
                f"skip_prioridades={sorted(skip)} exige coluna Prioridade em {src.name}."
            )
        prio = pd.to_numeric(df["Prioridade"], errors="coerce")
        df = df[~prio.isin(skip)]
    ordem = [c for c in ("Prioridade", "DispOrder") if c in df.columns]
    if ordem:
        df = df.sort_values(ordem, kind="stable")
    df = df.reset_index(drop=True)
    df["AbsId"] = offset_camada(cfg, "tcd2") + df.index + 1
    return df


def offset_camada(cfg: dict, camada: str) -> int:
    """`<OFFSET>` da camada (MAX("AbsId") medido na base de destino). Nunca assume 0.

    Config: `offset: {tcd2: N, tcd3: N, tcd5: N}`. Em base zerada o valor é 0, mas
    tem de estar escrito: omitir não é o mesmo que medir. Ver offset-base-em-uso.md.
    """
    bruto = (cfg.get("offset") or {}).get(camada)
    if bruto is None or str(bruto).strip() == "":
        raise SystemExit(
            f"offset.{camada} obrigatório no config: MAX(\"AbsId\") da {camada.upper()} medido na "
            "base de destino (0 só se a tabela está vazia e isso foi conferido). Não assumir 0."
        )
    try:
        n = int(bruto)
    except (TypeError, ValueError):
        raise SystemExit(f"offset.{camada} inválido: {bruto!r} (esperado inteiro).")
    if n < 0:
        raise SystemExit(f"offset.{camada} não pode ser negativo: {n}.")
    return n


def tem_tcdid(cfg: dict, camada: str) -> bool:
    """A tabela (tcd3/tcd5) tem a coluna TcdId nesta base? Lê `colunas.<camada>` do config.

    A lista vem de SYS.TABLE_COLUMNS (ver colunas-variaveis-tcdid.md). Sem a lista
    o gerador para: assumir a coluna quebra com erro 260 nas bases que não a têm.
    """
    cols = (cfg.get("colunas") or {}).get(camada)
    if not cols or not isinstance(cols, (list, tuple)):
        raise SystemExit(
            f"colunas.{camada} obrigatório no config: lista de colunas da {camada.upper()} desta base "
            "(SELECT COLUMN_NAME FROM SYS.TABLE_COLUMNS ...). Não assumir TcdId."
        )
    return "TcdId" in {str(c).strip() for c in cols}


def calcular_disp_order(df: pd.DataFrame, cfg: dict) -> list[int]:
    """DispOrder da TCD2 (índice único: Tcd1Id, DispOrder).

    - `disp_order_max: {<AbsId_TCD1>: MAX(DispOrder) da base}` presente: por TCD1,
      começa em max+1 e mantém o espaçamento relativo da planilha (ou 1,2,3.. se a
      coluna DispOrder não existe). TCD1 ausente do mapa = sem linhas na base (max 0).
    - Mapa ausente: só vale com offset.tcd2 = 0 (base zerada). DispOrder da grade, ou o AbsId.
      Com offset > 0 e sem o mapa, para: copiar DispOrder em base em uso colide.
    """
    tem_col = "DispOrder" in df.columns
    mx = cfg.get("disp_order_max")
    if mx is None:
        if offset_camada(cfg, "tcd2") != 0:
            raise SystemExit(
                "disp_order_max obrigatório com offset.tcd2 > 0: MAX(DispOrder) por AbsId_TCD1 na base "
                "(índice único Tcd1Id, DispOrder). Não copiar DispOrder em base em uso."
            )
        return [
            int(r["DispOrder"]) if tem_col and not pd.isna(r["DispOrder"]) else int(r["AbsId"])
            for _, r in df.iterrows()
        ]
    mx = {int(k): int(v) for k, v in dict(mx).items()}
    out = [0] * len(df)
    for t1, grupo in df.groupby("AbsId_TCD1", sort=False):
        base = mx.get(int(t1), 0)
        pos = [df.index.get_loc(i) for i in grupo.index]
        if tem_col:
            vals = pd.to_numeric(grupo["DispOrder"], errors="coerce")
            if vals.isna().any():
                raise SystemExit(f"DispOrder vazio ou inválido na TCD1 {int(t1)}: corrigir a grade.")
            minimo = int(vals.min())
            for p, v in zip(pos, vals):
                out[p] = base + 1 + int(v) - minimo
        else:
            for k, p in enumerate(pos):
                out[p] = base + 1 + k
    return out

def exportar_grade(df: pd.DataFrame, out_dir: Path, stem: str) -> Path:
    """Grava a grade já filtrada e numerada, para a camada seguinte referenciar AbsId.

    Sem isto o analista não tem como montar TCD3_CARGA/TCD5_CARGA: os AbsId nascem
    da numeração pós-skip, que não existe no arquivo de entrada.
    """
    dest = out_dir / f"{stem}.xlsx"
    df.to_excel(dest, index=False)
    return dest


def arg_config() -> Path:
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True, help="caminho do config.yaml DESTE projeto")
    return Path(p.parse_args().config)
