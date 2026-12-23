"""Pastas do jogo que servem o conteúdo original por cima dos mods.

No Days Gone o .pak do mod é carregado, mas o jogo continua lendo os mesmos arquivos de
BendGame/Content/sfpaks e o resultado é o mod e o original ao mesmo tempo. A solução que a
comunidade usa é renomear a pasta; os gerenciadores de mod fazem isso por quem joga.

Aqui a regra é a mesma do resto do app: nada é apagado, nada é copiado, só o nome da pasta muda,
sempre com um sufixo nosso. Quem põe o nome de volta é o próprio app, quando sai o último mod, e
a prévia diz antes o que vai acontecer.
"""

from __future__ import annotations

import logging
from pathlib import Path

from ..dominio.erros import ModManagerErro
from ..dominio.modelos import JogoInstalado
from ..i18n import t
from ..infra import arquivos as fs

log = logging.getLogger(__name__)

SUFIXO = ".desligada-pelo-mod-manager"


def _pastas(jogo: JogoInstalado) -> list[Path]:
    return [fs.juntar_seguro(jogo.pasta, p.rstrip("/")) for p in jogo.definicao.pastas_que_escondem_mods]


def escondendo_mods(jogo: JogoInstalado) -> list[str]:
    """Nomes das pastas que existem com o nome original e, por isso, escondem os mods."""
    return [p.name for p in _pastas(jogo) if p.is_dir()]


def desligar(jogo: JogoInstalado) -> list[str]:
    """Renomeia as pastas que escondem os mods. Devolve os nomes mexidos, na ordem."""
    feitos = []
    for pasta in _pastas(jogo):
        if not pasta.is_dir():
            continue
        destino = Path(str(pasta) + SUFIXO)
        if destino.exists():  # sobra de uma tentativa anterior: não é nosso lugar decidir qual fica
            raise ModManagerErro(t("A pasta {nome} já existe no jogo. Nada foi mexido.", nome=destino.name))
        pasta.rename(destino)
        log.info("conteudo original desligado: %s", destino.name)
        feitos.append(pasta.name)
    return feitos


def religar(jogo: JogoInstalado) -> list[str]:
    """Devolve o nome original às pastas que este app desligou. Melhor esforço: uma pasta que não
    dá para renomear não impede as outras, porque isso roda no fim de uma desinstalação."""
    feitos = []
    for pasta in _pastas(jogo):
        desligada = Path(str(pasta) + SUFIXO)
        if not desligada.is_dir() or pasta.exists():
            continue
        try:
            desligada.rename(pasta)
        except OSError as erro:
            log.warning("nao deu para religar %s: %s", pasta.name, erro)
            continue
        feitos.append(pasta.name)
    return feitos
