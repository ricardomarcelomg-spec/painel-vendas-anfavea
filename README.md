https://painel-vendas-anfavea-oudsya2lwe5nycwqkynnfb.streamlit.app/

# Painel de Vendas ANFAVEA + Conversa com os Dados

Aplicação em Python (Streamlit) com dois menus:

1. **Painel**: produção total anual, ano a ano, filtrável por `GRUPO`, com cards e gráficos Plotly (anual e mensal).
2. **Conversa com os dados**: você pergunta em português e um agente de IA responde. O modelo escolhe sozinho qual função chamar.

> **A regra que segura tudo: o Python calcula, a IA só explica.**
> O modelo nunca faz conta. Ele recebe uma lista de ferramentas (funções pandas), pede a que precisa, o código executa e devolve os números, e o modelo apenas redige a resposta. Por isso um modelo gratuito serve, e ele não inventa número.

## Estrutura

```
├── app.py                         # Streamlit: menus, painel e chat
├── data.py                        # leitura e limpeza do CSV (pandas)
├── metrics.py                     # as funções de métrica (onde os números nascem)
├── tools.py                       # descrição das funções para o LLM + despacho pelo nome
├── llm.py                         # cliente OpenRouter e laço de chamada de ferramentas
├── test_app.py                    # testes (métricas e laço do chat, sem rede)
├── VENDAS_VEICULOS_ANFAVEA.csv    # base de dados
├── .env.example                   # modelo das variáveis de ambiente
└── requirements.txt
```

## Como rodar

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # Windows: copy .env.example .env
# edite o .env e coloque sua chave do OpenRouter

streamlit run app.py
```

Importante: use `streamlit run app.py`, **não** `python app.py`.

### Chave do OpenRouter

1. Crie uma conta em <https://openrouter.ai> e gere uma chave em *Keys*.
2. No `.env`, preencha:
   ```
   OPENROUTER_API_KEY=sk-or-v1-...
   OPENROUTER_MODEL=openrouter/free
   ```
3. O painel funciona sem chave; só o chat precisa dela.
   (No Streamlit Cloud, a chave vai em *Secrets*; veja a seção de publicação abaixo.)

## Os dados

O CSV traz os `GRUPO`s de jan/1957 em diante. Os grupos são lidos **do próprio arquivo**: ao acrescentar um grupo novo no CSV, ele aparece sozinho no filtro do painel e nas ferramentas do chat, sem mexer no código.

- `AUTOVEÍCULOS TOTAL` é obrigatório (é a base do cálculo de porcentagem) e já inclui os demais grupos, então **não** some grupos com ele;
- `CAMINHÕES` é o grupo do desafio; qualquer outro grupo funciona do mesmo jeito.

Tratamentos feitos em `data.py`:

- separador `;`, encoding `cp1252`;
- números no formato brasileiro (`2.009` = 2009) viram inteiros;
- linhas totalmente zeradas (meses ainda não divulgados, como dez/2026) são descartadas, para não aparecerem como "zero vendas";
- o ano em curso (2026) fica **parcial** (jan–nov) e é sinalizado no painel e nas respostas do chat.

"Vendas" = coluna `Emplacamento Total`. O painel usa a coluna `Produção`.

## As funções (metrics.py)

Todas recebem o `GRUPO` como parâmetro (aceita `caminhoes`, `CAMINHÕES` etc.) e uma `metrica`: `vendas` (padrão), `producao` ou `exportacao`.

| Função | O que faz |
|---|---|
| `vendas_anuais_por_grupo` | Total por ano de um grupo, com a contagem de meses de cada ano |
| `vendas_mensais_por_grupo` | Série mês a mês de um grupo |
| `percentual_caminhoes_sobre_autoveiculos` | % de CAMINHÕES sobre AUTOVEÍCULOS TOTAL, anual ou mensal |
| `percentual_grupo_sobre_autoveiculos` | O mesmo para qualquer grupo do CSV |

## Como o chat usa ferramentas (llm.py + tools.py)

1. `tools.py` descreve cada função com **nome, descrição e parâmetros** (formato JSON Schema de *function calling*).
2. `llm.py` envia a pergunta + essa lista ao modelo no OpenRouter.
3. Se o modelo pedir uma ferramenta, o código a executa **pelo nome** (`executar_ferramenta`) e devolve o resultado como mensagem `tool`.
4. O laço repete (até 5 rodadas) até o modelo responder em texto.
5. A interface mostra, em *Funções chamadas*, qual função rodou e com quais argumentos, para você auditar cada número.

Erros de uma ferramenta (grupo inválido, período grande demais) voltam ao modelo como `{"erro": ...}` para ele se corrigir. Consultas mensais são limitadas a 3 anos por chamada para não estourar o contexto.

### Limitações do modelo gratuito

- Tem limite de uso e velocidade variável: a chamada é refeita até 3 vezes e, se falhar, o app mostra uma mensagem amigável.
- Se trocar `OPENROUTER_MODEL`, confira no OpenRouter se o modelo **suporta chamada de ferramentas** (*tools*). Sem isso, ele responde sem consultar os dados.

## Publicar no Streamlit Community Cloud (gratuito)

1. Suba esta pasta para um repositório no GitHub (o `.env` já está no `.gitignore`).
2. Em <https://share.streamlit.io>, crie um app apontando para o repositório, branch `main`, arquivo `app.py`.
3. Em *Advanced settings → Secrets*, cole (a chave **nunca** vai no repositório):
   ```toml
   OPENROUTER_API_KEY = "sk-or-v1-..."
   OPENROUTER_MODEL = "openrouter/free"
   ```
   O app lê esses valores de `st.secrets` automaticamente.

## Testes

```bash
pip install pytest
pytest -q
```

Cobrem os valores das métricas (conferidos contra o CSV), a limpeza dos dados e o laço de ferramentas com um cliente simulado, sem usar rede nem chave.

## Exemplos de perguntas

- "Quantos veículos foram vendidos em 2024 no total?"
- "Qual a produção anual de caminhões nos últimos 5 anos?"
- "Mostre as vendas mês a mês de caminhões em 2025."
- "Qual a porcentagem de caminhões sobre o total em 2023?"
