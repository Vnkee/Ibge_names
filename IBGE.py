"""Camada de dados: consulta as APIs do IBGE e trata o JSON.
Não tem nada de interface, então pode ser usada por qualquer front-end."""
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import requests

URL_NOMES = "https://servicodados.ibge.gov.br/api/v2/censos/nomes/{}"
URL_ESTADOS = "https://servicodados.ibge.gov.br/api/v1/localidades/estados"


class ErroConsulta(Exception):
    """Erro com mensagem pronta para mostrar ao usuário."""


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


def buscar_decadas(nome, localidade=None):
    """Devolve {década: frequência}. Dicionário vazio = sem dados."""
    parametros = {"localidade": localidade} if localidade else None
    dados = requisitar_json(URL_NOMES.format(nome), parametros)
    if not dados:  # a API responde [] quando não encontra o nome
        return {}
    return {formatar_periodo(r["periodo"]): r["frequencia"] for r in dados[0]["res"]}


def total(decadas):
    return sum(decadas.values())


def formatar_numero(valor):
    """1234567 -> '1.234.567'."""
    return f"{valor:,}".replace(",", ".")


def buscar_estados():
    return requisitar_json(URL_ESTADOS)


def buscar_por_estado(nome, estados):
    """Consulta o nome em cada UF. Devolve {sigla: (região, total)}."""
    def consultar(estado):
        decadas = buscar_decadas(nome, localidade=estado["id"])
        return estado["sigla"], (estado["regiao"]["nome"], total(decadas))

    with ThreadPoolExecutor(max_workers=5) as executor:
        return dict(executor.map(consultar, estados))


def agrupar_por_regiao(por_estado):
    regioes = {}
    for regiao, quantidade in por_estado.values():
        regioes[regiao] = regioes.get(regiao, 0) + quantidade
    return regioes


def ordenar_decadas(rotulos):
    """Ordem cronológica, com 'Antes de 1930' em primeiro."""
    return sorted(rotulos, key=lambda r: (not r.startswith("Antes"), r))