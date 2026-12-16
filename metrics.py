"""Métricas: é aqui que os números são calculados. A IA nunca calcula nada."""
import unicodedata

import pandas as pd

GRUPO_TOTAL = "AUTOVEÍCULOS TOTAL"
GRUPO_CAMINHOES = "CAMINHÕES"

# nome amigável -> coluna do CSV. "vendas" = emplacamentos.
METRICAS = {
    "vendas": "Emplacamento Total",
    "producao": "Produção",
    "exportacao": "Exportação",
}


def _norm(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore")
    return sem_acento.decode().strip().lower()


def grupos_disponiveis(df) -> list[str]:
    """Grupos presentes no CSV (AUTOVEÍCULOS TOTAL primeiro, depois alfabético)."""
    grupos = sorted(df["GRUPO"].unique())
    return sorted(grupos, key=lambda g: (g != GRUPO_TOTAL, g))


def normalizar_grupo(df, grupo: str) -> str:
    """Aceita o nome sem acento/caixa ('caminhoes', 'onibus'...) e devolve o nome
    exatamente como está no CSV. Erra com a lista de grupos válidos."""
    grupos = grupos_disponiveis(df)
    n = _norm(grupo)
    por_nome = {_norm(g): g for g in grupos}
    if n in por_nome:
        return por_nome[n]
    parecidos = [g for k, g in por_nome.items() if k.startswith(n) or n.startswith(k)]
    if len(parecidos) == 1 and n:
        return parecidos[0]
    raise ValueError(f"Grupo inválido: {grupo!r}. Use um de {grupos}.")


def _coluna(metrica: str) -> str:
    chave = _norm(metrica)
    if chave not in METRICAS:
        raise ValueError(f"Métrica inválida: {metrica!r}. Use uma de {list(METRICAS)}.")
    return METRICAS[chave]


def _filtrar(df, grupo, ano_inicio=None, ano_fim=None):
    d = df[df["GRUPO"] == normalizar_grupo(df, grupo)]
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


def percentual_grupo_sobre_autoveiculos(
    df, grupo, periodo="anual", metrica="vendas", ano_inicio=None, ano_fim=None
):
    """% de um GRUPO sobre AUTOVEÍCULOS TOTAL, por ano ou por mês.

    Colunas: ANO (e MES se mensal), grupo_valor, autoveiculos_total, percentual.
    """
    if periodo not in ("anual", "mensal"):
        raise ValueError("periodo deve ser 'anual' ou 'mensal'.")
    func = vendas_anuais_por_grupo if periodo == "anual" else vendas_mensais_por_grupo
    chaves = ["ANO"] if periodo == "anual" else ["ANO", "MES"]

    g = func(df, grupo, metrica, ano_inicio, ano_fim)
    tot = func(df, GRUPO_TOTAL, metrica, ano_inicio, ano_fim)
    m = g[chaves + ["valor"]].merge(
        tot[chaves + ["valor"]], on=chaves, suffixes=("_grupo", "_tot")
    )
    m = m.rename(columns={"valor_grupo": "grupo_valor", "valor_tot": "autoveiculos_total"})
    m["percentual"] = (m["grupo_valor"] / m["autoveiculos_total"] * 100).round(2)
    return m


def percentual_caminhoes_sobre_autoveiculos(
    df, periodo="anual", metrica="vendas", ano_inicio=None, ano_fim=None
):
    """% de CAMINHÕES sobre AUTOVEÍCULOS TOTAL (caso pedido no desafio)."""
    out = percentual_grupo_sobre_autoveiculos(
        df, GRUPO_CAMINHOES, periodo, metrica, ano_inicio, ano_fim
    )
    return out.rename(columns={"grupo_valor": "caminhoes"})
