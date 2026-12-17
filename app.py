"""Painel de vendas ANFAVEA + conversa com os dados.

Rode com:  streamlit run app.py
"""
import plotly.express as px
import streamlit as st

import metrics as m
from data import carregar_dados
from charts import grafico_da_chamada
from grafico_emplacamentos import figura_emplacamentos
from grafico_onibus import figura_onibus
from llm import ErroChat, responder

st.set_page_config(page_title="Painel ANFAVEA", page_icon="🚚", layout="wide")


@st.cache_data
def get_df():
    return carregar_dados()


def fmt(n) -> str:
    """1234567 -> '1.234.567' (padrão brasileiro)."""
    return f"{int(n):,}".replace(",", ".")


def mostrar_tempo_de_historia(dados):
    """Exibe quantos anos de histórico estão representados na base de dados."""
    anos = dados["ANO"].dropna().astype(int)
    if not anos.empty:
        total_anos = anos.max() - anos.min()
        ano_incial = anos.min()
        st.markdown(
    f"""
    <p style="
        font-size: 22px;
        color: red;
        font-weight: bold;
        margin-top: 0px;
        margin-bottom: 15px;
    ">
        Este relatório conta com {total_anos} anos de História do setor Automotivo, iniciando a produção no Ano de {ano_incial}.
    </p>
    """,
    unsafe_allow_html=True
)
        


df = get_df()

menu = st.sidebar.radio("Menu", ["📊 Painel", "💬 Conversa com os dados"])
st.sidebar.caption(
    "O Python calcula todos os números; a IA apenas explica o que as funções devolveram."
)

# ----------------------------------------------------------------- PAINEL
if menu.startswith("📊"):
    st.title("Produção de veículos — ANFAVEA")
    mostrar_tempo_de_historia(df)
    grupo = st.selectbox("GRUPO", m.grupos_disponiveis(df))

    anual = m.vendas_anuais_por_grupo(df, grupo, metrica="producao")
    completos = anual[anual["meses"] == 12]
    melhor = anual.loc[anual["valor"].idxmax()]
    parcial = anual.iloc[-1]

    c1, c2, c3, c4 = st.columns(4)
    if len(completos) >= 2:
        ultimo, anterior = completos.iloc[-1], completos.iloc[-2]
        var = (ultimo["valor"] / anterior["valor"] - 1) * 100
        c1.metric(f"Produção {int(ultimo['ANO'])}", fmt(ultimo["valor"]), f"{var:+.1f}% vs {int(anterior['ANO'])}")
    elif len(completos) == 1:
        c1.metric(f"Produção {int(completos.iloc[-1]['ANO'])}", fmt(completos.iloc[-1]["valor"]))
    else:
        c1.metric("Produção (último ano)", "sem ano completo")
    c2.metric("Melhor ano histórico", int(melhor["ANO"]), fmt(melhor["valor"]), delta_color="off")
    c3.metric(f"Acumulado {int(anual['ANO'].min())}–hoje", fmt(anual["valor"].sum()))
    if parcial["meses"] < 12:
        c4.metric(f"{int(parcial['ANO'])} (parcial, {int(parcial['meses'])} meses)", fmt(parcial["valor"]))
    else:
        c4.metric("Anos na base", len(anual))

    st.subheader("Produção total anual")
    anual["Situação"] = anual["meses"].map(lambda x: "Completo" if x == 12 else "Parcial")
    fig = px.bar(
        anual, x="ANO", y="valor", color="Situação",
        color_discrete_map={"Completo": "#1f77b4", "Parcial": "#ff7f0e"},
        labels={"valor": "Produção (unidades)", "ANO": "Ano"},
    )
    fig.update_layout(separators=",.", legend_title_text="")
    st.plotly_chart(fig, width="stretch")

    st.subheader("Produção mensal")
    ano_min, ano_max = int(anual["ANO"].min()), int(anual["ANO"].max())
    if ano_min < ano_max:
        ini, fim = st.slider("Período", ano_min, ano_max, (max(ano_min, ano_max - 9), ano_max))
    else:  # grupo com dados de um único ano: o seletor não se aplica
        ini = fim = ano_min
    mensal = m.vendas_mensais_por_grupo(df, grupo, "producao", ini, fim)
    fig2 = px.line(mensal, x="DATA", y="valor", labels={"valor": "Produção (unidades)", "DATA": "Mês"})
    fig2.update_layout(separators=",.")
    st.plotly_chart(fig2, width="stretch")

    st.subheader("Emplacamentos: Nacionais x Importados")
    fig_emplacamentos = figura_emplacamentos(df, grupo)
    if fig_emplacamentos is not None:
        st.pyplot(fig_emplacamentos)
        st.caption(
            f"Grupo: {grupo}. Somente anos com os 12 meses divulgados entram no comparativo."
        )
    else:
        st.info(f"Não há anos completos de emplacamentos para o grupo {grupo}.")

    st.subheader("Produção de Ônibus – últimos 5 anos")
    fig_onibus = figura_onibus(df)
    if fig_onibus is not None:
        st.pyplot(fig_onibus)
    else:
        st.info("Não há grupo de ônibus no CSV (procurei um GRUPO com 'ÔNIBUS' no nome).")

    st.caption(
        "Meses sem divulgação (ex.: dez/2026) ficam de fora; o ano em curso aparece como parcial."
    )

# ------------------------------------------------------------------- CHAT
else:
    st.title("Converse com os dados")
    st.caption(
        "Pergunte em português, por exemplo: *Qual a porcentagem de caminhões sobre o total em 2024?* "
        "ou *Quantos veículos foram vendidos mês a mês em 2025?*"
    )
    if "mensagens" not in st.session_state:
        st.session_state.mensagens = []

    def mostrar_chamadas(chamadas, chave):
        """Desenha um gráfico por função chamada e, abaixo, o quadro de auditoria."""
        for j, c in enumerate(chamadas):
            fig = grafico_da_chamada(c)
            if fig is not None:
                st.plotly_chart(fig, width="stretch", key=f"graf_{chave}_{j}")
        if chamadas:
            with st.expander("Funções chamadas"):
                for c in chamadas:
                    st.code(f"{c['nome']}({c['argumentos']})", language="python")
                    st.json(c["resultado"], expanded=False)

    for i, msg in enumerate(st.session_state.mensagens):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            mostrar_chamadas(msg.get("chamadas", []), i)

    pergunta = st.chat_input("Pergunte sobre vendas, produção ou exportação...")
    if pergunta:
        st.session_state.mensagens.append({"role": "user", "content": pergunta})
        with st.chat_message("user"):
            st.markdown(pergunta)
        with st.chat_message("assistant"):
            with st.spinner("Consultando os dados..."):
                historico = [
                    {"role": x["role"], "content": x["content"]}
                    for x in st.session_state.mensagens
                ]
                try:
                    texto, chamadas = responder(df, historico)
                except ErroChat as e:
                    texto, chamadas = f"⚠️ {e}", []
            st.markdown(texto)
            mostrar_chamadas(chamadas, len(st.session_state.mensagens))
        st.session_state.mensagens.append(
            {"role": "assistant", "content": texto, "chamadas": chamadas}
        )
