"""Leitura e preparo do CSV da ANFAVEA."""
from pathlib import Path

import pandas as pd

CSV_PATH = Path(__file__).parent / "VENDAS_VEICULOS_ANFAVEA.csv"

COLUNAS_NUMERICAS = [
    "Emplacamento Total",
    "Emplacamento Nacionais",
    "Emplacamento Importados",
    "Produção",
    "Exportação",
]


def carregar_dados(caminho: Path | str = CSV_PATH) -> pd.DataFrame:
    """Lê o CSV e devolve um DataFrame limpo.

    - separador ';' e encoding cp1252;
    - números no formato brasileiro (ponto = milhar) viram inteiros;
    - DATA vira datetime e ganha as colunas ANO e MES;
    - linhas com todas as métricas zeradas (meses ainda não divulgados,
      como dez/2026) são descartadas, para não parecerem vendas "zero".
    """
    df = pd.read_csv(caminho, sep=";", encoding="cp1252", dtype=str)
    df.columns = [c.strip() for c in df.columns]
    df["GRUPO"] = df["GRUPO"].str.strip()

    for col in COLUNAS_NUMERICAS:
        df[col] = (
            df[col].str.replace(".", "", regex=False).str.strip().astype("int64")
        )

    df["DATA"] = pd.to_datetime(df["DATA"], format="%d/%m/%Y")
    df["ANO"] = df["DATA"].dt.year
    df["MES"] = df["DATA"].dt.month

    df = df[(df[COLUNAS_NUMERICAS] != 0).any(axis=1)]
    return df.sort_values(["GRUPO", "DATA"]).reset_index(drop=True)
