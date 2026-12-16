"""Gráficos do chat.

Quem desenha é o Python, a partir dos números que as funções já devolveram.
A IA nunca fornece valores para o gráfico, então ele não pode mostrar número inventado.
"""
import json

import pandas as pd
import plotly.express as px

NOMES_METRICA = {
    "vendas": "Vendas (emplacamentos)",
    "producao": "Produção",
    "exportacao": "Exportação",
}


def _args(chamada) -> dict:
    a = chamada.get("argumentos")
    if isinstance(a, dict):
        return a
    try:
        return json.loads(a) if a else {}
    except (TypeError, ValueError):
        return {}


def _tabela(chamada) -> pd.DataFrame | None:
    """Converte o resultado da função em tabela; None se deu erro ou veio vazio."""
    res = chamada.get("resultado") or {}
    if "erro" in res or not res.get("resultado"):
        return None
    return pd.DataFrame(res["resultado"])


def _rotulo_mes(df: pd.DataFrame) -> pd.Series:
    """Cria o texto 'AAAA-MM' quando a tabela tem ANO e MES separados."""
    return df["ANO"].astype(int).astype(str) + "-" + df["MES"].astype(int).astype(str).str.zfill(2)


def grafico_da_chamada(chamada):
    """Devolve uma figura Plotly para a chamada de função, ou None se não houver gráfico."""
    df = _tabela(chamada)
    if df is None:
        return None

    nome, args = chamada["nome"], _args(chamada)
    metrica = NOMES_METRICA.get(args.get("metrica", "vendas"), "Vendas (emplacamentos)")

    if nome == "vendas_anuais_por_grupo":
        fig = px.bar(
            df, x="ANO", y="valor",
            title=f"{metrica} por ano: {args.get('grupo', '')}",
            labels={"valor": metrica, "ANO": "Ano"},
        )
    elif nome == "vendas_mensais_por_grupo":
        fig = px.line(
            df, x="DATA", y="valor", markers=True,
            title=f"{metrica} por mês: {args.get('grupo', '')}",
            labels={"valor": metrica, "DATA": "Mês"},
        )
    elif nome in ("percentual_caminhoes_sobre_autoveiculos", "percentual_grupo_sobre_autoveiculos"):
        grupo = args.get("grupo", "CAMINHÕES")
        titulo = f"{grupo} sobre AUTOVEÍCULOS TOTAL (%): {metrica.lower()}"
        if "MES" in df.columns:
            df["Mês"] = _rotulo_mes(df)
            fig = px.line(df, x="Mês", y="percentual", markers=True, title=titulo,
                          labels={"percentual": "%"})
        else:
            fig = px.bar(df, x="ANO", y="percentual", title=titulo,
                         labels={"percentual": "%", "ANO": "Ano"})
    else:
        return None

    fig.update_layout(separators=",.", margin=dict(t=60, b=20))
    return fig
