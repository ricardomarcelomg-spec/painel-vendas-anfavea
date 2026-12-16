"""Gráfico: Produção de Ônibus nos últimos 5 anos (matplotlib).

Os números vêm do CSV (via metrics.py), não são digitados aqui.
"""
import matplotlib

matplotlib.use("Agg")  # modo sem janela, necessário em servidor
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

import metrics as m

N_ANOS = 5


def dados_onibus(df, n_anos: int = N_ANOS):
    """Devolve (nome_do_grupo, tabela ANO/valor) dos últimos n anos COMPLETOS.
    Se o CSV não tiver o grupo, devolve (None, None)."""
    try:
        grupo = m.normalizar_grupo(df, "onibus")  # acha ÔNIBUS, ONIBUS, Ônibus...
    except ValueError:
        return None, None
    anual = m.vendas_anuais_por_grupo(df, grupo, metrica="producao")
    completos = anual[anual["meses"] == 12]  # ano parcial distorceria a linha
    return grupo, completos.tail(n_anos)


def figura_onibus(df):
    """Monta a figura. Devolve None se o grupo de ônibus não existir ou não tiver dados."""
    grupo, tabela = dados_onibus(df)
    if tabela is None or tabela.empty:
        return None

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(tabela["ANO"], tabela["valor"], marker="o", color="steelblue")
    ax.set_title(f"Produção de Ônibus ({grupo}) – Últimos {len(tabela)} Anos")
    ax.set_xlabel("Ano")
    ax.set_ylabel("Produção (unidades)")
    ax.grid(True)
    ax.set_xticks(tabela["ANO"])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", ".")))
    fig.tight_layout()
    return fig
