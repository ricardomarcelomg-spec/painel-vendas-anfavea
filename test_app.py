import json
from types import SimpleNamespace as NS

import pytest

import metrics as m
from data import carregar_dados
from llm import ErroChat, responder
from tools import executar_ferramenta

df = carregar_dados()


def test_dados_limpos():
    assert df["DATA"].min().year == 1957
    assert df["DATA"].max().strftime("%Y-%m") == "2026-11"  # dez/2026 zerado foi descartado
    assert set(df["GRUPO"]) == set(m.GRUPOS)


def test_anual_vendas_total_2025():
    a = m.vendas_anuais_por_grupo(df, "AUTOVEÍCULOS TOTAL", "vendas", 2025, 2025)
    assert a.iloc[0]["valor"] == 2_689_634 and a.iloc[0]["meses"] == 12


def test_anual_producao_caminhoes_2025():
    a = m.vendas_anuais_por_grupo(df, "caminhoes", "producao", 2025, 2025)
    assert a.iloc[0]["valor"] == 124_116


def test_mensal_primeiro_mes():
    r = m.vendas_mensais_por_grupo(df, "AUTOVEÍCULOS TOTAL", "vendas", 1957, 1957)
    assert len(r) == 12 and r.iloc[0]["valor"] == 2009


def test_percentual_2025():
    p = m.percentual_caminhoes_sobre_autoveiculos(df, "anual", "vendas", 2025, 2025)
    assert p.iloc[0]["percentual"] == round(113_479 / 2_689_634 * 100, 2)


def test_percentual_mensal_tem_12_linhas():
    p = m.percentual_caminhoes_sobre_autoveiculos(df, "mensal", "vendas", 2024, 2024)
    assert len(p) == 12 and (p["percentual"] < 100).all()


def test_erros_voltam_como_dict():
    assert "erro" in executar_ferramenta(df, "nao_existe", "{}")
    assert "erro" in executar_ferramenta(df, "vendas_anuais_por_grupo", '{"grupo": "MOTOS"}')
    assert "erro" in executar_ferramenta(df, "vendas_mensais_por_grupo", '{"grupo": "CAMINHÕES"}')
    assert "erro" in executar_ferramenta(
        df, "vendas_mensais_por_grupo", '{"grupo": "CAMINHÕES", "ano_inicio": 2000, "ano_fim": 2020}'
    )


class FakeClient:
    """Primeiro pede uma ferramenta, depois responde com o resultado."""

    def __init__(self):
        self.chamadas = 0
        self.ultimas_msgs = None
        self.chat = NS(completions=NS(create=self.create))

    def create(self, model, messages, tools, tool_choice):
        self.chamadas += 1
        self.ultimas_msgs = messages
        if self.chamadas == 1:
            tc = NS(
                id="call_1",
                function=NS(
                    name="percentual_caminhoes_sobre_autoveiculos",
                    arguments=json.dumps({"periodo": "anual", "ano_inicio": 2025, "ano_fim": 2025}),
                ),
            )
            msg = NS(content=None, tool_calls=[tc])
        else:
            msg = NS(content="Em 2025, caminhões foram 4,22% do total.", tool_calls=None)
        return NS(choices=[NS(message=msg)])


def test_laco_de_ferramentas():
    cli = FakeClient()
    texto, chamadas = responder(df, [{"role": "user", "content": "% de caminhões em 2025?"}], cli, "x")
    assert "4,22%" in texto
    assert chamadas[0]["nome"] == "percentual_caminhoes_sobre_autoveiculos"
    assert chamadas[0]["resultado"]["resultado"][0]["percentual"] == 4.22
    # o resultado da função foi devolvido ao modelo como mensagem 'tool'
    assert cli.ultimas_msgs[-1]["role"] == "tool"


def test_resposta_vazia_vira_erro_amigavel():
    cli = FakeClient()
    cli.create = lambda **k: NS(choices=[NS(message=NS(content="", tool_calls=None))])
    cli.chat = NS(completions=NS(create=cli.create))
    with pytest.raises(ErroChat):
        responder(df, [{"role": "user", "content": "oi"}], cli, "x")
