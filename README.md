# 📊 Nomes no Brasil

Web App em Python e Streamlit que consulta a **API de Nomes do IBGE** (Censo Demográfico) e mostra a popularidade de nomes próprios no Brasil.

App publicado: https://ibgenames.streamlit.app/

## Funcionalidades

- Pesquisar nome: total de pessoas no Brasil, década mais popular, sexo predominante, gráfico por década, divisão masculino × feminino, ranking por região e pelos 10 estados com mais registros, tabela com as 27 UFs.
- Comparar nomes: total de cada nome e gráfico de linhas com os dois nomes por década.
- Tratamento de erros: nome não encontrado, texto inválido, falha de conexão, demora ou erro da API.

## Estrutura

```
├── app.py            # interface Streamlit: abas, gráficos Plotly, mensagens
├── IBGE.py           # camada de dados: requisições HTTP, JSON, cálculos
├── requirements.txt  # dependências
└── README.md
```

O `IBGE.py` não usa Streamlit: ele só busca e trata os dados. O `app.py` recebe os dados prontos e desenha a tela.

## Endpoints utilizados

Base: `https://servicodados.ibge.gov.br` (APIs públicas, sem chave).

| Endpoint | Parâmetro | Uso no app |
| --- | --- | --- |
| `GET /api/v2/censos/nomes/{nome}` | — | Frequência por década no Brasil |
| `GET /api/v2/censos/nomes/{nome}` | `sexo=M` / `sexo=F` | Frequência por sexo |
| `GET /api/v2/censos/nomes/{nome}` | `groupBy=UF` | Total em cada estado numa única requisição |
| `GET /api/v2/censos/nomes/{nome}` | `localidade={código UF}` | Alternativa: um estado por vez |
| `GET /api/v1/localidades/estados` | — | Sigla, nome e região das 27 UFs |

Documentação oficial: [API de Nomes](https://servicodados.ibge.gov.br/api/docs/nomes?versao=2) · [API de Localidades](https://servicodados.ibge.gov.br/api/docs/localidades)

## Como funciona

1. O nome digitado é normalizado (sem espaços e sem acentos), pois a base do IBGE não tem acentos.
2. A função `requisitar_json` faz o GET com `requests`, com tempo limite de 15 s, e converte cada falha em uma mensagem em português.
3. O JSON é convertido em dicionários, como `{"1930-1939": 2000, ...}`.
4. O `app.py` guarda as respostas em cache por 1 hora (`st.cache_data`) e desenha os gráficos com Plotly.

Observação: o IBGE omite nomes com poucas ocorrências.

## Como rodar localmente

```bash
pip install -r requirements.txt
streamlit run app.py
```
