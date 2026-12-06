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
    """Gráfico de linhas a partir de {nome: {década: frequência}}."""
    decadas = api.ordenar_decadas({d for s in series.values() for d in s})
    linhas = [
        {"Década": d, "Nome": n.title(), "Pessoas": s.get(d, 0)}  # sem dado = 0
        for n, s in series.items()
        for d in decadas
    ]
    fig = px.line(pd.DataFrame(linhas), x="Década", y="Pessoas", color="Nome",
                  markers=True, title="Comparação por década")
    fig.update_xaxes(categoryorder="array", categoryarray=decadas)
    st.plotly_chart(fig, width="stretch")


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
    # Um campo para cada nome, lado a lado (no celular empilham sozinhos)
    campo1, campo2 = st.columns(2)
    texto1 = campo1.text_input("Primeiro nome", key="comparar1", placeholder="Ex.: Ana")
    texto2 = campo2.text_input("Segundo nome", key="comparar2", placeholder="Ex.: Maria")
    if not texto1 or not texto2:
        st.info("Preencha os dois nomes para comparar.")
        return
    try:
        nomes = [api.normalizar_nome(texto1), api.normalizar_nome(texto2)]
        if nomes[0] == nomes[1]:
            st.warning("Informe dois nomes diferentes.")
            return

        series = {}
        for nome in nomes:
            decadas = obter_decadas(nome)
            if decadas:
                series[nome] = decadas
            else:
                st.warning(f"“{nome.title()}” não encontrado ou sem dados.")
        if len(series) < 2:
            st.error("É preciso que os dois nomes tenham dados para comparar.")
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