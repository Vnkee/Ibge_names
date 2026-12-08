"""Camada de dados: consulta as APIs do IBGE e trata o JSON.
Não tem nada de interface, então pode ser usada por qualquer front-end."""
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import requests

URL_NOMES = "https://servicodados.ibge.gov.br/api/v2/censos/nomes/{}"
URL_ESTADOS = "https://servicodados.ibge.gov.br/api/v1/localidades/estados"

SEXOS = {"M": "Masculino", "F": "Feminino"}


class ErroConsulta(Exception):
    """Erro com mensagem pronta para mostrar ao usuário."""


#Mensagem de tratamento,de der erro
def requisitar_json(url, parametros=None):
    """Faz um GET e devolve o JSON, tratando falhas."""
    try:
        resposta = requests.get(url, params=parametros, timeout=15)
        resposta.raise_for_status()  # status 4xx/5xx vira exceção
        return resposta.json()
    except requests.exceptions.Timeout:
        raise ErroConsulta("A API demorou demais para responder.")
    except requests.exceptions.ConnectionError:
        raise ErroConsulta("Falha de conexão. Verifique a internet.")
    except requests.exceptions.HTTPError as erro:
        raise ErroConsulta(f"A API retornou o erro {erro.response.status_code}.")
    except (requests.exceptions.RequestException, ValueError):
        raise ErroConsulta("Não foi possível ler a resposta da API.")


#Tratamento de nome digitado para busca
def normalizar_nome(texto):
    """Remove espaços e acentos: ' João ' -> 'joao'."""
    sem_acento = unicodedata.normalize("NFKD", texto.strip().lower())
    nome = "".join(c for c in sem_acento if not unicodedata.combining(c))
    if not nome.isalpha():
        raise ErroConsulta("Informe apenas um primeiro nome, só com letras.")
    return nome


def formatar_periodo(periodo):
    """'1930[' -> 'Antes de 1930'; '[1930,1940[' -> '1930-1939'."""
    anos = periodo.strip("[]").split(",")
    if len(anos) == 1:
        return f"Antes de {anos[0]}"
    return f"{anos[0]}-{int(anos[1]) - 1}"


def formatar_numero(valor):
    """1234567 -> '1.234.567'."""
    return f"{valor:,}".replace(",", ".")


def ordenar_decadas(rotulos):
    """Ordem cronológica, com 'Antes de 1930' em primeiro."""
    return sorted(rotulos, key=lambda r: (not r.startswith("Antes"), r))


#Serve para monta a URL com os parâmetros opcionais, faz a requisição e transforma o JSON em {década: pessoas}.
def buscar_decadas(nome, localidade=None, sexo=None):
    """Devolve {década: frequência}.
    sexo: 'M', 'F'"""
    parametros = {}
    if localidade:
        parametros["localidade"] = localidade
    if sexo:
        parametros["sexo"] = sexo
    dados = requisitar_json(URL_NOMES.format(nome), parametros or None)
    if not dados:  # a API responde [] se não achar
        return {}
    return {formatar_periodo(r["periodo"]): r["frequencia"] for r in dados[0]["res"]}


def total(decadas):
    return sum(decadas.values())


#consulta os dois sexos ao mesmo tempo e calcula qual tem mais registros e a porcentagem.
def buscar_por_sexo(nome):
    """A API não diz se o nome é masculino ou feminino; por isso
    consultamos duas vezes (sexo=M e sexo=F) e comparamos.
    Devolve {'Masculino': {década: freq}, 'Feminino': {década: freq}}."""
    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = executor.map(lambda s: buscar_decadas(nome, sexo=s), SEXOS)
        return dict(zip(SEXOS.values(), resultados))


def sexo_predominante(por_sexo):
    """Devolve ('Feminino', 97.3), ou seja, o sexo com mais registros e sua %."""
    totais = {s: total(d) for s, d in por_sexo.items()}
    soma = sum(totais.values())
    if soma == 0:
        return "Sem dados", 0.0
    sexo = max(totais, key=totais.get)
    return sexo, totais[sexo] / soma * 100


#busca o total de cada estado. Tenta primeiro uma única requisição (groupBy=UF); se der problema, consulta os 27 estados um a um.
def buscar_estados():
    return requisitar_json(URL_ESTADOS)


def _por_estado_agrupado(nome):
    """Uma única requisição com groupBy=UF traz todos os estados de uma vez.
    Devolve {código_uf: pessoas}."""
    dados = requisitar_json(URL_NOMES.format(nome), {"groupBy": "UF"})
    resultado = {}
    for item in dados or []:
        for r in item["res"]:
            codigo = int(r.get("localidade", item.get("localidade")))
            resultado[codigo] = r["frequencia"]
    return resultado


def _por_estado_individual(nome, estados):
    """Plano B: consulta estado por estado (27 requisições em paralelo)."""
    def consultar(estado):
        return estado["id"], total(buscar_decadas(nome, localidade=estado["id"]))

    with ThreadPoolExecutor(max_workers=5) as executor:
        return dict(executor.map(consultar, estados))


def buscar_por_estado(nome, estados):
    """Devolve uma lista de dicionários, um por UF, do maior para o menor:
    {id, sigla, estado, regiao, pessoas}."""
    try:
        pessoas_por_uf = _por_estado_agrupado(nome)
    except (KeyError, TypeError, ValueError):
        # Se o formato do groupBy mudar, usa o método antigo
        pessoas_por_uf = _por_estado_individual(nome, estados)

    linhas = [{
        "id": estado["id"],
        "sigla": estado["sigla"],
        "estado": estado["nome"],
        "regiao": estado["regiao"]["nome"],
        "pessoas": pessoas_por_uf.get(estado["id"], 0),  # sem dado = 0
    } for estado in estados]
    return sorted(linhas, key=lambda l: l["pessoas"], reverse=True)


def agrupar_por_regiao(por_estado):
    """Soma as pessoas dos estados de cada região. Devolve {região: pessoas}."""
    regioes = {}
    for linha in por_estado:
        regioes[linha["regiao"]] = regioes.get(linha["regiao"], 0) + linha["pessoas"]
    return regioes