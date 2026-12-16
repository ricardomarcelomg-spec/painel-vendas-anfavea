"""Chat com o OpenRouter usando chamada de ferramentas (tool calling)."""
import json
import os
import time

from dotenv import load_dotenv
from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError

from metrics import grupos_disponiveis
from tools import executar_ferramenta, montar_tools

load_dotenv()

BASE_URL = "https://openrouter.ai/api/v1"
MAX_RODADAS = 5
TENTATIVAS = 3

SYSTEM_PROMPT = """Você é um assistente de análise de vendas de veículos (dados ANFAVEA, 1957 em diante).
Regras:
- Responda sempre em português do Brasil.
- Você NÃO calcula nem lembra números: para qualquer valor, chame uma das ferramentas e use apenas o que ela devolver.
- Se a pergunta não puder ser respondida com as ferramentas, diga isso. Nunca invente números.
- "Vendas" significam emplacamentos. AUTOVEÍCULOS TOTAL já inclui os demais grupos; não some grupos com ele.
- Se um ano tiver menos de 12 meses (campo 'meses'), avise que o ano está incompleto.
- Formate números no padrão brasileiro (ponto como separador de milhar) e seja objetivo."""


class ErroChat(Exception):
    """Falha ao falar com o modelo (mensagem já amigável)."""


def _config(nome: str, padrao: str = "") -> str:
    """Lê de variável de ambiente/.env e, se não houver, dos Secrets do Streamlit
    (usado no Streamlit Community Cloud)."""
    valor = os.getenv(nome, "").strip()
    if valor:
        return valor
    try:
        import streamlit as st

        return str(st.secrets.get(nome, padrao)).strip()
    except Exception:  # sem streamlit ou sem secrets.toml
        return padrao


def criar_cliente() -> OpenAI:
    chave = _config("OPENROUTER_API_KEY")
    if not chave:
        raise ErroChat("OPENROUTER_API_KEY não encontrada. Copie .env.example para .env e preencha.")
    return OpenAI(base_url=BASE_URL, api_key=chave)


def _chamar_modelo(cliente, modelo, mensagens, tools):
    """Uma chamada com retentativas: o modelo gratuito falha de vez em quando."""
    ultimo = None
    for i in range(TENTATIVAS):
        try:
            resp = cliente.chat.completions.create(
                model=modelo, messages=mensagens, tools=tools, tool_choice="auto"
            )
            if resp.choices:
                return resp.choices[0].message
            ultimo = "resposta vazia"
        except RateLimitError:
            ultimo = "limite de uso do modelo gratuito atingido"
        except APIConnectionError:
            ultimo = "falha de conexão com o OpenRouter"
        except APIStatusError as e:
            if e.status_code in (401, 403):
                raise ErroChat("Chave do OpenRouter inválida ou sem permissão.") from e
            if e.status_code == 404:
                raise ErroChat(
                    f"O modelo '{modelo}' não foi encontrado ou não suporta ferramentas."
                ) from e
            ultimo = f"erro {e.status_code} do provedor"
        time.sleep(2**i)
    raise ErroChat(f"Não consegui resposta do modelo ({ultimo}). Tente de novo em instantes.")


def responder(df, historico: list[dict], cliente=None, modelo=None):
    """Roda o laço de ferramentas.

    historico: lista de {"role": "user"|"assistant", "content": str}.
    Devolve (texto_final, chamadas) onde chamadas = [{"nome", "argumentos", "resultado"}].
    """
    cliente = cliente or criar_cliente()
    modelo = modelo or _config("OPENROUTER_MODEL", "openrouter/free")
    mensagens = [{"role": "system", "content": SYSTEM_PROMPT}] + list(historico)
    chamadas = []
    tools = montar_tools(grupos_disponiveis(df))

    for _ in range(MAX_RODADAS):
        msg = _chamar_modelo(cliente, modelo, mensagens, tools)
        if not msg.tool_calls:
            texto = (msg.content or "").strip()
            if not texto:
                raise ErroChat("O modelo devolveu uma resposta vazia. Tente reformular.")
            return texto, chamadas

        mensagens.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in msg.tool_calls
                ],
            }
        )
        for tc in msg.tool_calls:
            resultado = executar_ferramenta(df, tc.function.name, tc.function.arguments)
            chamadas.append(
                {"nome": tc.function.name, "argumentos": tc.function.arguments, "resultado": resultado}
            )
            mensagens.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(resultado, ensure_ascii=False),
                }
            )

    raise ErroChat("O modelo chamou ferramentas demais sem concluir. Tente uma pergunta mais simples.")
