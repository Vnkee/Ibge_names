"""Interface web (Streamlit) da análise de nomes do IBGE."""
import pandas as pd
import plotly.express as px
import streamlit as st

import IBGE as api

st.set_page_config(page_title="Nomes no Brasil", page_icon="📊", layout="wide")


# ---------- Consultas com cache ----------
# O Streamlit reexecuta o script a cada clique; o cache evita repetir
# requisições iguais à API (guarda o resultado por 1 hora).
@st.cache_data(ttl=3600, show_spinner=False)
def obter_decadas(nome):
    return api.buscar_decadas(nome)


@st.cache_data(ttl=3600, show_spinner=False)
def obter_estados():
    return api.buscar_estados()


@st.cache_data(ttl=3600, show_spinner=False)
def obter_por_estado(nome):
    return api.buscar_por_estado(nome, obter_estados())


# ---------- Gráficos (Plotly) ----------
def grafico_barras(dados, titulo, eixo_x):
    """Gráfico de barras a partir de {rótulo: valor}."""
    df = pd.DataFrame({eixo_x: list(dados.keys()), "Pessoas": list(dados.values())})
    fig = px.bar(df, x=eixo_x, y="Pessoas", title=titulo)
    fig.update_xaxes(categoryorder="array", categoryarray=list(dados.keys()))
    st.plotly_chart(fig, width="stretch")


def grafico_comparacao(series):
    """Um gráfico de linha separado para cada nome, lado a lado
    (em telas pequenas as colunas empilham)."""
    decadas = api.ordenar_decadas({d for s in series.values() for d in s})
    itens = list(series.items())
    for i in range(0, len(itens), 2):  # 2 gráficos por linha
        colunas = st.columns(2)
        for coluna, (nome, serie) in zip(colunas, itens[i:i + 2]):
            df = pd.DataFrame({
                "Década": decadas,
                "Pessoas": [serie.get(d, 0) for d in decadas],  # sem dado = 0
            })
            fig = px.line(df, x="Década", y="Pessoas", markers=True,
                          title=nome.title())
            fig.update_xaxes(categoryorder="array", categoryarray=decadas)
            coluna.plotly_chart(fig, width="stretch")


# ---------- Abas ----------
def aba_pesquisa():
    nome_digitado = st.text_input("Digite um nome próprio", key="busca",
                                  placeholder="Ex.: Maria, João, Ana")
    if not nome_digitado:
        st.info("Digite um nome para ver as estatísticas.")
        return
    try:
        nome = api.normalizar_nome(nome_digitado)
        decadas = obter_decadas(nome)
        if not decadas:
            st.warning(f"Nome “{nome_digitado}” não encontrado ou sem dados na API.")
            return

        melhor = max(decadas, key=decadas.get)
        col1, col2 = st.columns(2)  # em telas pequenas as colunas empilham
        col1.metric("Total no Brasil", api.formatar_numero(api.total(decadas)))
        col2.metric("Década mais popular", melhor)

        st.subheader("Distribuição por década")
        ordem = api.ordenar_decadas(decadas)
        grafico_barras({d: decadas[d] for d in ordem}, f"{nome.title()} por década", "Década")

        st.subheader("Distribuição geográfica")
        with st.spinner("Consultando os 27 estados..."):
            por_estado = obter_por_estado(nome)
        ranking = sorted(por_estado.items(), key=lambda i: i[1][1], reverse=True)
        regioes = api.agrupar_por_regiao(por_estado)

        col_a, col_b = st.columns(2)
        with col_a:
            grafico_barras(dict(sorted(regioes.items(), key=lambda i: i[1], reverse=True)),
                           "Por região", "Região")
        with col_b:
            grafico_barras({s: q for s, (_, q) in ranking}, "Por estado", "UF")

        with st.expander("Ver tabela de dados"):
            st.dataframe(pd.DataFrame(
                [{"UF": s, "Região": r, "Pessoas": q} for s, (r, q) in ranking]),
                width="stretch", hide_index=True)
    except api.ErroConsulta as erro:
        st.error(str(erro))


def aba_comparacao():
    texto = st.text_input("Nomes separados por vírgula", key="comparar",
                          placeholder="Ex.: Ana, Maria, Joana")
    if not texto:
        st.info("Informe pelo menos dois nomes.")
        return
    try:
        # dict.fromkeys remove repetidos mantendo a ordem
        nomes = list(dict.fromkeys(
            api.normalizar_nome(n) for n in texto.split(",") if n.strip()))
        if len(nomes) < 2:
            st.warning("Informe pelo menos dois nomes diferentes.")
            return

        series = {}
        for nome in nomes:
            decadas = obter_decadas(nome)
            if decadas:
                series[nome] = decadas
            else:
                st.warning(f"“{nome.title()}” não encontrado ou sem dados.")
        if len(series) < 2:
            st.error("É preciso ao menos dois nomes com dados para comparar.")
            return

        colunas = st.columns(len(series))
        for coluna, (nome, decadas) in zip(colunas, series.items()):
            coluna.metric(nome.title(), api.formatar_numero(api.total(decadas)))
        grafico_comparacao(series)
    except api.ErroConsulta as erro:
        st.error(str(erro))


def main():
    st.title("📊 Popularidade de nomes no Brasil")
    st.caption("Fonte: API de Nomes do IBGE (Censo Demográfico). "
               "O IBGE omite nomes com poucas ocorrências.")
    aba1, aba2 = st.tabs(["🔍 Pesquisar nome", "⚖️ Comparar nomes"])
    with aba1:
        aba_pesquisa()
    with aba2:
        aba_comparacao()


main()