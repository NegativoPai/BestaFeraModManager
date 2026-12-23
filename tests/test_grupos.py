"""Grupos de jogos da lateral: os que a pessoa cria e o agrupamento automático por série.

Regra pura, sem Qt: a tela só desenha as linhas que `grupos.montar` devolve.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bestafera_modmanager.dominio import catalogo, grupos
from bestafera_modmanager.dominio.modelos import Configuracao, GrupoDeJogos, JogoInstalado, Loja
from bestafera_modmanager.infra.armazenamento import Armazenamento


def _jogo(jogo_id: str, pasta: Path) -> JogoInstalado:
    return JogoInstalado(catalogo.por_id(jogo_id), pasta / jogo_id, Loja.STEAM)


@pytest.fixture
def jogos(tmp_path: Path) -> list[JogoInstalado]:
    """Cinco jogos: três da série Resident Evil e dois de fora (é o bastante para agrupar)."""
    return [_jogo(i, tmp_path) for i in ("re2", "re3", "re4", "cyberpunk2077", "payday2")]


def _cabecalhos(linhas: list[grupos.Linha]) -> list[str]:
    return [linha.grupo or linha.serie or "Outros jogos" for linha in linhas if linha.cabecalho]


def _avisos(linhas: list[grupos.Linha]) -> list[tuple[str, str]]:
    return [(linha.grupo, linha.aviso) for linha in linhas if linha.aviso]


def _nomes(linhas: list[grupos.Linha]) -> list[str]:
    return [linha.jogo.definicao.nome for linha in linhas if linha.jogo is not None]


# ---- agrupamento automático (o de antes) -------------------------------------------------
def test_sem_grupo_nenhum_agrupa_por_serie(jogos):
    linhas = grupos.montar(jogos)
    assert _cabecalhos(linhas) == ["Resident Evil", "PAYDAY", "Outros jogos"]
    assert len(_nomes(linhas)) == len(jogos)


def test_poucos_jogos_nao_ganham_cabecalho(jogos):
    assert _cabecalhos(grupos.montar(jogos[:3])) == []


def test_todos_da_mesma_serie_nao_ganham_cabecalho(tmp_path):
    so_re = [_jogo(i, tmp_path) for i in ("re2", "re3", "re4", "re7", "re8")]
    assert _cabecalhos(grupos.montar(so_re)) == []


# ---- grupos da pessoa --------------------------------------------------------------------
def test_grupo_da_pessoa_vem_primeiro_e_na_ordem_dela(jogos):
    meus = (GrupoDeJogos("Para zerar", (jogos[3].chave, jogos[0].chave)),)
    linhas = grupos.montar(jogos, meus)
    assert _cabecalhos(linhas)[0] == "Para zerar"
    assert _nomes(linhas)[:2] == [jogos[3].definicao.nome, jogos[0].definicao.nome]


def test_jogo_em_grupo_sai_do_agrupamento_automatico(jogos):
    meus = (GrupoDeJogos("Para zerar", (jogos[0].chave,)),)
    linhas = grupos.montar(jogos, meus)
    # o re2 aparece uma vez só, dentro do grupo da pessoa
    assert _nomes(linhas).count(jogos[0].definicao.nome) == 1
    assert _nomes(linhas)[0] == jogos[0].definicao.nome


def test_grupo_sem_jogo_para_mostrar_aparece_com_aviso(jogos):
    """Escondido, o grupo recém-criado parecia não ter sido criado."""
    meus = (GrupoDeJogos("Vazio", ()), GrupoDeJogos("Sumiu", ("re9-steam-00000000",)))
    linhas = grupos.montar(jogos, meus)
    assert _cabecalhos(linhas) == ["Vazio", "Sumiu", *_cabecalhos(grupos.montar(jogos))]
    assert _avisos(linhas) == [("Vazio", grupos.GRUPO_VAZIO), ("Sumiu", grupos.GRUPO_SEM_ENCONTRADOS)]
    assert len(_nomes(linhas)) == len(jogos)


def test_grupo_com_algum_jogo_encontrado_nao_tem_aviso(jogos):
    meus = (GrupoDeJogos("Para zerar", ("re9-steam-00000000", jogos[0].chave)),)
    assert _avisos(grupos.montar(jogos, meus)) == []


def test_grupo_aparece_mesmo_sem_nenhum_jogo_na_lista():
    linhas = grupos.montar([], (GrupoDeJogos("Para zerar", ()),))
    assert _cabecalhos(linhas) == ["Para zerar"]


def test_com_grupo_da_pessoa_o_resto_ganha_cabecalho_mesmo_sem_serie(tmp_path):
    poucos = [_jogo(i, tmp_path) for i in ("re2", "cyberpunk2077")]
    meus = (GrupoDeJogos("Para zerar", (poucos[0].chave,)),)
    assert _cabecalhos(grupos.montar(poucos, meus)) == ["Para zerar", "Outros jogos"]


# ---- apagar um grupo automático -----------------------------------------------------------
def test_serie_apagada_nao_vira_cabecalho(jogos):
    linhas = grupos.montar(jogos, series_ocultas=("Resident Evil",))
    assert "Resident Evil" not in _cabecalhos(linhas)
    assert "Outros jogos" in _cabecalhos(linhas)
    assert len(_nomes(linhas)) == len(jogos)


def test_apagar_todas_as_series_deixa_a_lista_corrida(jogos):
    linhas = grupos.montar(jogos, series_ocultas=("Resident Evil", "PAYDAY"))
    assert _cabecalhos(linhas) == []


# ---- criar, renomear, apagar e mover --------------------------------------------------------
def test_criar_renomear_e_apagar():
    g = grupos.criar((), "  Para zerar  ")
    assert g == (GrupoDeJogos("Para zerar", ()),)
    assert grupos.criar(g, "PARA ZERAR") == g  # mesmo nome, sem olhar maiúsculas
    assert grupos.criar(g, "   ") == g  # nome vazio não cria
    assert grupos.renomear(g, "Para zerar", "Depois")[0].nome == "Depois"
    assert grupos.apagar(g, "Para zerar") == ()
    assert grupos.apagar(g, "Outro") == g


def test_mover_tira_do_grupo_anterior():
    g = (GrupoDeJogos("A", ("x",)), GrupoDeJogos("B", ()))
    movido = grupos.mover(g, "x", "B")
    assert movido[0].jogos == () and movido[1].jogos == ("x",)
    assert grupos.mover(movido, "x", "")[1].jogos == ()  # destino vazio só tira
    assert grupos.mover(g, "x", "C") == g  # grupo que não existe não mexe em nada


def test_renomear_para_nome_que_ja_existe_nao_mexe():
    g = (GrupoDeJogos("A", ()), GrupoDeJogos("B", ()))
    assert grupos.renomear(g, "A", "B") == g


def test_limite_de_grupos():
    g: tuple[GrupoDeJogos, ...] = ()
    for i in range(grupos.MAX_GRUPOS + 5):
        g = grupos.criar(g, "Grupo %d" % i)
    assert len(g) == grupos.MAX_GRUPOS


# ---- arquivo de configuração de fora -----------------------------------------------------
def test_config_mexida_a_mao_nao_derruba_o_app():
    sujo = [
        "não é grupo",
        {"nome": "", "jogos": []},
        {"nome": "A", "jogos": "não é lista"},
        {"nome": "Bom", "jogos": ["x", "x", 7, None]},
        {"nome": " bom ", "jogos": ["y"]},  # repetido, sem olhar maiúsculas nem espaço
        {"nome": "Outro", "jogos": ["x", "z"]},  # o x já está no grupo "Bom"
    ]
    assert grupos.normalizar(sujo) == (GrupoDeJogos("Bom", ("x",)), GrupoDeJogos("Outro", ("z",)))
    assert grupos.normalizar({"nome": "A"}) == ()
    assert grupos.normalizar(None) == ()
    assert grupos.normalizar([{"nome": "N" * 200, "jogos": []}])[0].nome == "N" * grupos.MAX_NOME


def test_serie_que_nao_existe_e_ignorada():
    assert grupos.normalizar_series(["Resident Evil", "Série Inventada", 7]) == ("Resident Evil",)


def test_grupos_sobrevivem_ao_config_json(tmp_path):
    """O config.json guarda dicionário; ao ler de novo tem de voltar como grupo."""
    arm = Armazenamento(tmp_path / "dados")
    arm.salvar_config(Configuracao(grupos_de_jogos=(GrupoDeJogos("Para zerar", ("x",)),), series_ocultas=("PAYDAY",)))
    lida = arm.carregar_config()
    assert lida.grupos_de_jogos == (GrupoDeJogos("Para zerar", ("x",)),)
    assert lida.series_ocultas == ("PAYDAY",)
