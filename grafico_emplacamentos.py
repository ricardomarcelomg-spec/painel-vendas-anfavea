"""Comparativo anual de emplacamentos nacionais e importados.

Os valores são calculados a partir do DataFrame carregado pelo aplicativo.
A figura é devolvida para o Streamlit exibir com ``st.pyplot``; este módulo não
chama ``plt.show()`` para funcionar também em servidores sem interface gráfica.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator
import pandas as pd
import seaborn as sns

import metrics as m

COLUNAS_EMPLACAMENTO = ["Emplacamento Nacionais", "Emplacamento Importados"]


def dados_emplacamentos(
    df: pd.DataFrame,
    grupo: str = m.GRUPO_TOTAL,
    somente_anos_completos: bool = True,
) -> pd.DataFrame:
    """Soma nacionais e importados por ano para um único ``GRUPO``.

    Filtrar o grupo antes de agrupar evita somar categorias que já estão
    incluídas em ``AUTOVEÍCULOS TOTAL``. Por padrão, anos com menos de 12 meses
    ficam de fora para não serem comparados como se fossem anos completos.
    """
    grupo_normalizado = m.normalizar_grupo(df, grupo)
    colunas = ["ANO", "MES", *COLUNAS_EMPLACAMENTO]
    dados = df.loc[df["GRUPO"] == grupo_normalizado, colunas].copy()

    if somente_anos_completos and not dados.empty:
        meses_por_ano = dados.groupby("ANO")["MES"].nunique()
        anos_completos = meses_por_ano[meses_por_ano == 12].index
        dados = dados[dados["ANO"].isin(anos_completos)]

    comparativo = (
        dados.groupby("ANO", as_index=False)[COLUNAS_EMPLACAMENTO]
        .sum()
        .sort_values("ANO")
        .reset_index(drop=True)
    )
    comparativo["ANO"] = comparativo["ANO"].astype(int)
    return comparativo


def figura_emplacamentos(
    df: pd.DataFrame,
    grupo: str = m.GRUPO_TOTAL,
    somente_anos_completos: bool = True,
):
    """Cria o gráfico de linhas; devolve ``None`` quando não há dados."""
    comparativo = dados_emplacamentos(df, grupo, somente_anos_completos)
    if comparativo.empty:
        return None

    with sns.axes_style("whitegrid"):
        fig, ax = plt.subplots(figsize=(14, 6))
        series = [
            ("Emplacamento Nacionais", "Nacionais", "#1f77b4"),
            ("Emplacamento Importados", "Importados", "#ff7f0e"),
        ]
        for coluna, rotulo, cor in series:
            sns.lineplot(
                data=comparativo,
                x="ANO",
                y=coluna,
                color=cor,
                linewidth=2.5,
                label=rotulo,
                ax=ax,
            )

        ax.set_title(
            "Comparativo de Emplacamentos: Veículos Nacionais vs. Importados (ANFAVEA)",
            fontsize=14,
            fontweight="bold",
            pad=15,
        )
        ax.set_xlabel("Ano", fontsize=12)
        ax.set_ylabel("Total de Emplacamentos (por Ano)", fontsize=12)
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend(fontsize=12)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda valor, _: f"{int(valor)}"))
        ax.yaxis.set_major_formatter(
            FuncFormatter(lambda valor, _: f"{valor:,.0f}".replace(",", "."))
        )
        fig.tight_layout()

    return fig
