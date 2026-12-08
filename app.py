"""Interface web (Streamlit) da análise de nomes do IBGE."""
import pandas as pd
import plotly.express as px
import streamlit as st

import IBGE as api

st.set_page_config(page_title="Nomes no Brasil", page_icon="📊", layout="wide")

# ---------- Cores ----------
COR_PRINCIPAL = "#4C78A8"
CORES_NOMES = ["#4C78A8", "#F58518", "#54A24B", "#B279A2"]
CORES_SEXO = {"Masculino": "#4C78A8", "Feminino": "#E45756"}
CORES_REGIAO = {"Norte": "#54A24B", "Nordeste": "#F58518", "Centro-Oeste": "#EECA3B",
                "Sudeste": "#4C78A8", "Sul": "#B279A2"}


# ---------- Consultas com cache ----------
# O Streamlit reexecuta o script a cada clique; o cache evita repetir
# requisições iguais à API (guarda o resultado por 1 hora).
@st.cache_data(ttl=3600, show_spinner=False)
def obter_decadas(nome):
    return api.buscar_decadas(nome)


@st.cache_data(ttl=3600, show_spinner=False)
def obter_por_sexo(nome):
    return api.buscar_por_sexo(nome)


@st.cache_data(ttl=3600, show_spinner=False)
def obter_estados():
    return api.buscar_estados()


@st.cache_data(ttl=3600, show_spinner=False)
def obter_por_estado(nome):
    return api.buscar_por_estado(nome, obter_estados())


# ---------- Gráficos (Plotly) ----------
def exibir(fig, altura=380):
    """Padrão visual aplicado a todos os gráficos."""
    fig.update_layout(
        separators=",.",                 # números no formato brasileiro: 1.234,5
        height=altura,
        margin=dict(l=10, r=10, t=50, b=10),
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=-0.2),  # legenda embaixo: melhor no celular
    )
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.2)")
    st.plotly_chart(fig, width="stretch")


def grafico_linha_decadas(decadas, titulo):
    """Linha suave com área preenchida: mostra a evolução por década."""
    ordem = api.ordenar_decadas(decadas)
    df = pd.DataFrame({"Década": ordem, "Pessoas": [decadas[d] for d in ordem]})
    fig = px.area(df, x="Década", y="Pessoas", title=titulo, markers=True)
    fig.update_traces(line_shape="spline", line_color=COR_PRINCIPAL,
                      fillcolor="rgba(76,120,168,0.15)",
                      hovertemplate="%{x}<br><b>%{y:,d}</b> pessoas<extra></extra>")
    fig.update_xaxes(title="Década de nascimento")
    exibir(fig)


def grafico_sexo(por_sexo):
    """Rosca com o total por sexo + linhas por década para cada sexo."""
    totais = {s: api.total(d) for s, d in por_sexo.items()}

    # Uma legenda só, acima dos dois gráficos (vale para a rosca e para as linhas)
    legenda = " &nbsp;&nbsp; ".join(
        f"<span style='color:{cor}; font-size:1.2em'>■</span> {sexo}"
        for sexo, cor in CORES_SEXO.items())
    st.markdown(legenda, unsafe_allow_html=True)

    col1, col2 = st.columns([1, 2])  # em telas pequenas as colunas empilham
    with col1:
        fig = px.pie(names=list(totais), values=list(totais.values()), hole=0.55,
                     color=list(totais), color_discrete_map=CORES_SEXO,
                     title="Total por sexo")
        fig.update_traces(textinfo="percent",
                          hovertemplate="%{label}: <b>%{value:,d}</b> pessoas<extra></extra>")
        fig.update_layout(showlegend=False)
        exibir(fig)
    with col2:
        decadas = api.ordenar_decadas({d for s in por_sexo.values() for d in s})
        linhas = [{"Década": d, "Sexo": s, "Pessoas": v.get(d, 0)}  # sem dado = 0
                  for s, v in por_sexo.items() for d in decadas]
        fig = px.line(pd.DataFrame(linhas), x="Década", y="Pessoas", color="Sexo",
                      markers=True, line_shape="spline",
                      color_discrete_map=CORES_SEXO, title="Por sexo e década")
        # Ao passar o mouse em qualquer ponto da década, mostra os dois sexos juntos,
        # só com o nome do sexo e o número de pessoas
        fig.update_traces(hovertemplate="%{fullData.name}: <b>%{y:,d}</b> pessoas<extra></extra>")
        fig.update_layout(hovermode="x unified", showlegend=False)
        exibir(fig)


def grafico_barras_horizontais(rotulos, valores, titulo, eixo, cores=None, formato=",d"):
    """Barras horizontais ordenadas (maior em cima), com o valor escrito na barra."""
    df = pd.DataFrame({eixo: rotulos, "Valor": valores})
    fig = px.bar(df, x="Valor", y=eixo, orientation="h", title=titulo,
                 text_auto=formato, color=eixo if cores else None,
                 color_discrete_map=cores or {})
    if not cores:
        fig.update_traces(marker_color=COR_PRINCIPAL)
    fig.update_layout(showlegend=False, yaxis={"categoryorder": "total ascending"})
    fig.update_xaxes(title=None)
    exibir(fig, altura=max(300, 32 * len(rotulos) + 80))


def grafico_barras_verticais(rotulos, valores, titulo, eixo, formato=",d"):
    """Barras em pé, na ordem recebida (do maior para o menor), com o valor no topo."""
    df = pd.DataFrame({eixo: rotulos, "Valor": valores})
    fig = px.bar(df, x=eixo, y="Valor", title=titulo, text_auto=formato)
    fig.update_traces(marker_color=COR_PRINCIPAL, textposition="outside",
                      cliponaxis=False)
    fig.update_xaxes(title=None, categoryorder="array", categoryarray=rotulos)
    fig.update_yaxes(title=None)
    exibir(fig)


def grafico_comparacao(series):
    """Gráfico de linhas a partir de {nome: {década: frequência}}."""
    decadas = api.ordenar_decadas({d for s in series.values() for d in s})
    linhas = [
        {"Década": d, "Nome": n.title(), "Pessoas": s.get(d, 0)}  # sem dado = 0
        for n, s in series.items()
        for d in decadas
    ]
    fig = px.line(pd.DataFrame(linhas), x="Década", y="Pessoas", color="Nome",
                  markers=True, line_shape="spline",
                  color_discrete_sequence=CORES_NOMES, title="Comparação por década")
    fig.update_xaxes(categoryorder="array", categoryarray=decadas)
    # Ao passar o mouse na década, mostra os dois nomes juntos,
    # só com o nome e o número de pessoas
    fig.update_traces(hovertemplate="%{fullData.name}: <b>%{y:,d}</b> pessoas<extra></extra>")
    fig.update_layout(hovermode="x unified")
    exibir(fig)


# ---------- Seções da aba de pesquisa ----------
def secao_geografica(nome):
    """Total de pessoas por região e por estado."""
    with st.spinner("Consultando os estados..."):
        por_estado = obter_por_estado(nome)  # já vem ordenado do maior para o menor
    df = pd.DataFrame(por_estado)

    aba_regiao, aba_uf = st.tabs(["Regiões", "Estados"])
    with aba_regiao:
        regioes = api.agrupar_por_regiao(por_estado)
        grafico_barras_horizontais(list(regioes), list(regioes.values()),
                                   "Total de pessoas por região", "Região",
                                   cores=CORES_REGIAO)
    with aba_uf:
        top = df.head(10)
        grafico_barras_verticais(top["sigla"].tolist(), top["pessoas"].tolist(),
                                 "10 estados com mais registros", "UF")

    with st.expander("Ver tabela de dados"):
        tabela = df.rename(columns={"sigla": "UF", "estado": "Estado",
                                    "regiao": "Região", "pessoas": "Pessoas"})
        st.dataframe(tabela[["UF", "Estado", "Região", "Pessoas"]],
                     width="stretch", hide_index=True)


# ---------- Abas ----------
def aba_pesquisa():
    nome_digitado = st.text_input("Digite um nome próprio", key="busca",
                                  placeholder="Ex.: Maria, João, Ariel")
    if not nome_digitado:
        st.info("Digite um nome para ver as estatísticas.")
        return
    try:
        nome = api.normalizar_nome(nome_digitado)
        decadas = obter_decadas(nome)
        if not decadas:
            st.warning(f"Nome “{nome_digitado}” não encontrado ou sem dados na API.")
            return
        por_sexo = obter_por_sexo(nome)
        sexo, porcentagem = api.sexo_predominante(por_sexo)

        # Indicadores principais
        col1, col2, col3 = st.columns(3)  # em telas pequenas as colunas empilham
        col1.metric("Total no Brasil", api.formatar_numero(api.total(decadas)))
        col2.metric("Década mais popular", max(decadas, key=decadas.get))
        col3.metric("Sexo predominante", sexo,
                    f"{porcentagem:.1f}%".replace(".", ","), delta_color="off")

        st.subheader("Distribuição por década")
        grafico_linha_decadas(decadas, f"Nascimentos de {nome.title()} por década")

        st.subheader("Masculino × Feminino")
        grafico_sexo(por_sexo)

        st.subheader("Distribuição geográfica")
        secao_geografica(nome)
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