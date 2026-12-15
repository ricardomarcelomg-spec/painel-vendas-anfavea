"""Métricas: é aqui que os números são calculados. A IA nunca calcula nada."""
import unicodedata

import pandas as pd

GRUPO_TOTAL = "AUTOVEÍCULOS TOTAL"
GRUPO_CAMINHOES = "CAMINHÕES"
GRUPOS = [GRUPO_TOTAL, GRUPO_CAMINHOES]

# nome amigável -> coluna do CSV. "vendas" = emplacamentos.
METRICAS = {
    "vendas": "Emplacamento Total",
    "producao": "Produção",
    "exportacao": "Exportação",
}


def _norm(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore")
    return sem_acento.decode().strip().lower()


def normalizar_grupo(grupo: str) -> str:
    """Aceita 'caminhoes', 'Caminhões', 'autoveiculos'... e devolve o nome oficial."""
    n = _norm(grupo)
    if n.startswith("caminh"):
        return GRUPO_CAMINHOES
    if n.startswith("autoveic"):
        return GRUPO_TOTAL
    raise ValueError(f"Grupo inválido: {grupo!r}. Use um de {GRUPOS}.")


def _coluna(metrica: str) -> str:
    chave = _norm(metrica)
    if chave not in METRICAS:
        raise ValueError(f"Métrica inválida: {metrica!r}. Use uma de {list(METRICAS)}.")
    return METRICAS[chave]


def _filtrar(df, grupo, ano_inicio=None, ano_fim=None):
    d = df[df["GRUPO"] == normalizar_grupo(grupo)]
    if ano_inicio is not None:
        d = d[d["ANO"] >= int(ano_inicio)]
    if ano_fim is not None:
        d = d[d["ANO"] <= int(ano_fim)]
    return d


def vendas_anuais_por_grupo(df, grupo, metrica="vendas", ano_inicio=None, ano_fim=None):
    """Total anual de um GRUPO. Colunas: ANO, valor, meses (meses com dado no ano)."""
    col = _coluna(metrica)
    d = _filtrar(df, grupo, ano_inicio, ano_fim)
    out = d.groupby("ANO").agg(valor=(col, "sum"), meses=("MES", "nunique"))
    return out.reset_index()


def vendas_mensais_por_grupo(df, grupo, metrica="vendas", ano_inicio=None, ano_fim=None):
    """Série mensal de um GRUPO. Colunas: DATA, ANO, MES, valor."""
    col = _coluna(metrica)
    d = _filtrar(df, grupo, ano_inicio, ano_fim)
    out = d[["DATA", "ANO", "MES", col]].rename(columns={col: "valor"})
    return out.reset_index(drop=True)


def percentual_caminhoes_sobre_autoveiculos(
    df, periodo="anual", metrica="vendas", ano_inicio=None, ano_fim=None
):
    """% de CAMINHÕES sobre AUTOVEÍCULOS TOTAL, por ano ou por mês.

    Colunas: ANO (e MES se mensal), caminhoes, autoveiculos_total, percentual.
    """
    if periodo not in ("anual", "mensal"):
        raise ValueError("periodo deve ser 'anual' ou 'mensal'.")
    func = vendas_anuais_por_grupo if periodo == "anual" else vendas_mensais_por_grupo
    chaves = ["ANO"] if periodo == "anual" else ["ANO", "MES"]

    cam = func(df, GRUPO_CAMINHOES, metrica, ano_inicio, ano_fim)
    tot = func(df, GRUPO_TOTAL, metrica, ano_inicio, ano_fim)
    m = cam[chaves + ["valor"]].merge(
        tot[chaves + ["valor"]], on=chaves, suffixes=("_cam", "_tot")
    )
    m = m.rename(columns={"valor_cam": "caminhoes", "valor_tot": "autoveiculos_total"})
    m["percentual"] = (m["caminhoes"] / m["autoveiculos_total"] * 100).round(2)
    return m
