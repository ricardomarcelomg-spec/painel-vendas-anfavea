"""Descrição das funções para o LLM (tool calling) e despacho pelo nome."""
import json

import metrics as m

MAX_ANOS_MENSAL = 3  # limita o tamanho da resposta mensal enviada ao modelo

def _prop_grupo(grupos):
    return {
        "type": "string",
        "enum": list(grupos),
        "description": "GRUPO do CSV. AUTOVEÍCULOS TOTAL já inclui os demais grupos.",
    }


_PROP_METRICA = {
    "type": "string",
    "enum": list(m.METRICAS),
    "description": "vendas = emplacamentos (padrão), producao ou exportacao.",
}
_PROP_INICIO = {"type": "integer", "description": "Ano inicial (opcional)."}
_PROP_FIM = {"type": "integer", "description": "Ano final (opcional)."}

def montar_tools(grupos) -> list[dict]:
    """Descrição das ferramentas; os GRUPOS vêm do CSV, então grupos novos entram sozinhos."""
    pg = _prop_grupo(grupos)
    return [
        {
            "type": "function",
            "function": {
                "name": "vendas_anuais_por_grupo",
                "description": (
                    "Total anual (soma dos meses) de vendas, produção ou exportação "
                    "de um GRUPO. Use para perguntas ano a ano. O campo 'meses' indica "
                    "quantos meses o ano tem; ano com menos de 12 está incompleto."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "grupo": pg,
                        "metrica": _PROP_METRICA,
                        "ano_inicio": _PROP_INICIO,
                        "ano_fim": _PROP_FIM,
                    },
                    "required": ["grupo"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "vendas_mensais_por_grupo",
                "description": (
                    "Valores mês a mês de vendas, produção ou exportação de um GRUPO. "
                    f"Use para perguntas sobre meses. Máximo de {MAX_ANOS_MENSAL} anos "
                    "por chamada."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "grupo": pg,
                        "metrica": _PROP_METRICA,
                        "ano_inicio": _PROP_INICIO,
                        "ano_fim": _PROP_FIM,
                    },
                    "required": ["grupo", "ano_inicio"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "percentual_caminhoes_sobre_autoveiculos",
                "description": (
                    "Porcentagem do GRUPO CAMINHÕES sobre AUTOVEÍCULOS TOTAL, por ano "
                    "ou por mês. Devolve caminhões, total e o percentual já calculado."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "periodo": {"type": "string", "enum": ["anual", "mensal"]},
                        "metrica": _PROP_METRICA,
                        "ano_inicio": _PROP_INICIO,
                        "ano_fim": _PROP_FIM,
                    },
                    "required": ["periodo"],
                },
            },
        },
    
        {
            "type": "function",
            "function": {
                "name": "percentual_grupo_sobre_autoveiculos",
                "description": (
                    "Porcentagem de QUALQUER GRUPO sobre AUTOVEÍCULOS TOTAL, por ano "
                    "ou por mês. Para caminhões também serve; devolve o valor do grupo, "
                    "o total e o percentual já calculado."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "grupo": pg,
                        "periodo": {"type": "string", "enum": ["anual", "mensal"]},
                        "metrica": _PROP_METRICA,
                        "ano_inicio": _PROP_INICIO,
                        "ano_fim": _PROP_FIM,
                    },
                    "required": ["grupo", "periodo"],
                },
            },
        },
    ]


def _registros(df) -> list[dict]:
    df = df.copy()
    if "DATA" in df.columns:
        df["DATA"] = df["DATA"].dt.strftime("%Y-%m")
    return json.loads(df.to_json(orient="records"))


def _checar_janela_mensal(args: dict) -> None:
    ini, fim = args.get("ano_inicio"), args.get("ano_fim")
    if ini is None:
        raise ValueError("Informe ano_inicio para consultas mensais.")
    if fim is not None and int(fim) - int(ini) + 1 > MAX_ANOS_MENSAL:
        raise ValueError(f"Consulta mensal limitada a {MAX_ANOS_MENSAL} anos.")


def executar_ferramenta(df, nome: str, argumentos: str | dict | None) -> dict:
    """Executa a função pedida pelo modelo, pelo nome. Nunca levanta exceção:
    erros voltam como {"erro": ...} para o modelo poder se corrigir."""
    try:
        args = json.loads(argumentos) if isinstance(argumentos, str) and argumentos else (argumentos or {})
        if nome == "vendas_anuais_por_grupo":
            res = m.vendas_anuais_por_grupo(df, **args)
        elif nome == "vendas_mensais_por_grupo":
            _checar_janela_mensal(args)
            res = m.vendas_mensais_por_grupo(df, **args)
        elif nome == "percentual_grupo_sobre_autoveiculos":
            if args.get("periodo") == "mensal":
                _checar_janela_mensal(args)
            res = m.percentual_grupo_sobre_autoveiculos(df, **args)
        elif nome == "percentual_caminhoes_sobre_autoveiculos":
            if args.get("periodo") == "mensal":
                _checar_janela_mensal(args)
            res = m.percentual_caminhoes_sobre_autoveiculos(df, **args)
        else:
            return {"erro": f"Ferramenta desconhecida: {nome}"}
        return {"resultado": _registros(res)}
    except Exception as e:  # noqa: BLE001 - devolvido ao modelo de propósito
        return {"erro": str(e)}
