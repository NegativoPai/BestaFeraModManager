"""Como a lista de jogos da lateral é montada: primeiro os grupos que a pessoa criou, depois o
agrupamento automático por série.

O agrupamento por série (veja `catalogo.SERIES`) é só uma sugestão: a pessoa pode criar os grupos
dela, pôr os jogos que quiser dentro e apagar um grupo automático que não ache útil. Nada aqui
toca em disco nem em rede: a tela passa os jogos e a configuração e recebe as linhas prontas,
então esta regra é testada sem abrir janela nenhuma.

Jogo é identificado pela `JogoInstalado.chave`, não pelo id do catálogo: o mesmo jogo pode estar
instalado duas vezes (Steam e Game Pass), e cada cópia entra no grupo que a pessoa escolher.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import catalogo
from .modelos import GrupoDeJogos, JogoInstalado

# Tetos de sanidade: o arquivo de configuração é do app, mas pode ter sido editado à mão.
MAX_GRUPOS = 20
MAX_NOME = 40
MAX_JOGOS_POR_GRUPO = 100

# Por que um grupo da pessoa aparece sem jogo nenhum dentro (a tela escolhe o texto de cada um).
GRUPO_VAZIO = "vazio"  # ninguém pôs jogo nele ainda
GRUPO_SEM_ENCONTRADOS = "sem_encontrados"  # tem jogos, mas nenhum deles está na lista agora


@dataclass(frozen=True)
class Linha:
    """Uma linha da lateral: um jogo, um cabeçalho (grupo da pessoa, série ou "Outros jogos") ou o
    aviso que ocupa o lugar dos jogos num grupo da pessoa que não tem nenhum para mostrar."""

    jogo: JogoInstalado | None = None
    grupo: str = ""  # nome do grupo da pessoa (no cabeçalho dele e nos jogos de dentro)
    serie: str = ""  # nome da série, só no cabeçalho automático
    outros: bool = False  # cabeçalho dos jogos sem grupo e sem série
    aviso: str = ""  # GRUPO_VAZIO ou GRUPO_SEM_ENCONTRADOS, só na linha de aviso

    @property
    def cabecalho(self) -> bool:
        return self.jogo is None and not self.aviso


def nome_limpo(nome: str) -> str:
    """Nome de grupo sem espaço sobrando e dentro do limite ("" quando não sobra nada)."""
    return " ".join(nome.split())[:MAX_NOME].strip()


def normalizar(dados: object) -> tuple[GrupoDeJogos, ...]:
    """Grupos vindos do config.json, que pode estar velho ou mexido à mão: o que não for grupo de
    verdade é ignorado, sem derrubar o app. Nome repetido (sem olhar maiúsculas) fica só uma vez,
    e um jogo só entra num grupo."""
    if not isinstance(dados, (list, tuple)):
        return ()
    grupos: list[GrupoDeJogos] = []
    nomes: set[str] = set()
    usados: set[str] = set()
    for item in dados:
        if isinstance(item, GrupoDeJogos):
            nome, jogos = item.nome, item.jogos
        elif isinstance(item, dict):
            nome, jogos = item.get("nome"), item.get("jogos")
        else:
            continue
        if not isinstance(nome, str) or not isinstance(jogos, (list, tuple)):
            continue
        nome = nome_limpo(nome)
        if not nome or nome.casefold() in nomes:
            continue
        chaves = []
        for chave in jogos:
            if isinstance(chave, str) and chave and chave not in usados and len(chaves) < MAX_JOGOS_POR_GRUPO:
                usados.add(chave)
                chaves.append(chave)
        nomes.add(nome.casefold())
        grupos.append(GrupoDeJogos(nome, tuple(chaves)))
        if len(grupos) >= MAX_GRUPOS:
            break
    return tuple(grupos)


def normalizar_series(dados: object) -> tuple[str, ...]:
    """Séries que a pessoa apagou da lateral; só nomes que existem em `catalogo.SERIES`."""
    if not isinstance(dados, (list, tuple)):
        return ()
    conhecidas = {nome for nome, _ in catalogo.SERIES}
    vistas: list[str] = []
    for nome in dados:
        if isinstance(nome, str) and nome in conhecidas and nome not in vistas:
            vistas.append(nome)
    return tuple(vistas)


def criar(grupos: tuple[GrupoDeJogos, ...], nome: str) -> tuple[GrupoDeJogos, ...]:
    """Grupo novo, vazio, no fim da lista. Nome vazio ou repetido não cria nada."""
    nome = nome_limpo(nome)
    if not nome or len(grupos) >= MAX_GRUPOS or _achar(grupos, nome) is not None:
        return grupos
    return (*grupos, GrupoDeJogos(nome, ()))


def renomear(grupos: tuple[GrupoDeJogos, ...], antigo: str, novo: str) -> tuple[GrupoDeJogos, ...]:
    """Troca o nome de um grupo, mantendo o lugar dele e os jogos de dentro."""
    novo = nome_limpo(novo)
    i = _achar(grupos, antigo)
    if i is None or not novo:
        return grupos
    outro = _achar(grupos, novo)
    if outro is not None and outro != i:
        return grupos
    return (*grupos[:i], GrupoDeJogos(novo, grupos[i].jogos), *grupos[i + 1 :])


def apagar(grupos: tuple[GrupoDeJogos, ...], nome: str) -> tuple[GrupoDeJogos, ...]:
    """Apaga o grupo. Os jogos dele voltam para o agrupamento automático; nenhum jogo é mexido."""
    i = _achar(grupos, nome)
    return grupos if i is None else (*grupos[:i], *grupos[i + 1 :])


def mover(grupos: tuple[GrupoDeJogos, ...], chave: str, destino: str) -> tuple[GrupoDeJogos, ...]:
    """Põe o jogo no grupo `destino` (e tira do grupo em que estava). `destino` vazio só tira."""
    if not chave:
        return grupos
    i = _achar(grupos, destino) if destino else None
    if destino and i is None:
        return grupos
    novos = [GrupoDeJogos(g.nome, tuple(c for c in g.jogos if c != chave)) for g in grupos]
    if i is not None and len(novos[i].jogos) < MAX_JOGOS_POR_GRUPO:
        novos[i] = GrupoDeJogos(novos[i].nome, (*novos[i].jogos, chave))
    return tuple(novos)


def montar(
    jogos: list[JogoInstalado],
    grupos: tuple[GrupoDeJogos, ...] = (),
    series_ocultas: tuple[str, ...] = (),
    agrupar_a_partir_de: int = 5,
) -> list[Linha]:
    """As linhas da lateral, na ordem em que aparecem.

    Primeiro todos os grupos da pessoa, na ordem dela e com os jogos na ordem em que ela pôs. Grupo
    sem jogo para mostrar aparece com um aviso no lugar: se sumisse, pareceria que não foi criado,
    e o nome dele continuaria ocupado sem ninguém ver por quê. Depois o resto: agrupado por
    série quando sobra gente bastante para isso valer a pena, senão numa lista só (com o cabeçalho
    "Outros jogos" quando existe algum grupo acima, para a lista não virar uma coisa só). Série
    apagada não vira cabeçalho.
    """
    por_chave = {j.chave: j for j in jogos}
    linhas: list[Linha] = []
    em_grupo: set[str] = set()
    for g in grupos:
        dentro = [por_chave[c] for c in g.jogos if c in por_chave]
        em_grupo.update(j.chave for j in dentro)
        linhas.append(Linha(grupo=g.nome))
        if not dentro:
            linhas.append(Linha(grupo=g.nome, aviso=GRUPO_SEM_ENCONTRADOS if g.jogos else GRUPO_VAZIO))
        linhas.extend(Linha(jogo=j, grupo=g.nome) for j in dentro)
    restantes = [j for j in jogos if j.chave not in em_grupo]

    def serie_visivel(jogo: JogoInstalado) -> str:
        nome = catalogo.serie(jogo.definicao.id)
        return "" if nome in series_ocultas else nome

    series = {serie_visivel(j) for j in restantes}
    agrupar = len(restantes) >= agrupar_a_partir_de and len(series - {""}) > 0 and len(series) > 1
    if agrupar:
        restantes = sorted(
            restantes,
            key=lambda j: (
                len(catalogo.SERIES) if not serie_visivel(j) else catalogo.ordem_da_serie(j.definicao.id),
                j.definicao.nome.casefold(),
            ),
        )
        atual: str | None = None
        for j in restantes:
            nome = serie_visivel(j)
            if nome != atual:
                atual = nome
                linhas.append(Linha(serie=nome) if nome else Linha(outros=True))
            linhas.append(Linha(jogo=j))
    else:
        if restantes and linhas:
            linhas.append(Linha(outros=True))
        linhas.extend(Linha(jogo=j) for j in restantes)
    return linhas


def _achar(grupos: tuple[GrupoDeJogos, ...], nome: str) -> int | None:
    alvo = nome_limpo(nome).casefold()
    return next((i for i, g in enumerate(grupos) if g.nome.casefold() == alvo), None)
