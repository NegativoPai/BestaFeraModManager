"""Onde os arquivos de um mod são gravados neste jogo.

Quase sempre é a pasta do jogo, e é por isso que o resto do código fala em "caminho relativo à
raiz do jogo". Alguns jogos, porém, não leem mods de lá: o Days Gone carrega os .pak de
`%LOCALAPPDATA%\\BendGame\\Saved`, e a pasta do jogo nem é tocada. Toda gravação, backup,
conferência por hash e desfazer passa por aqui, para que exista um lugar só que decide isso.
"""

from __future__ import annotations

from pathlib import Path

from ..dominio.modelos import JogoInstalado
from ..infra import arquivos as fs


def pasta_dos_mods(jogo: JogoInstalado) -> Path:
    """Pasta base dos mods deste jogo: a do jogo, ou a do perfil do usuário quando é de lá que o
    jogo lê os mods (`DefinicaoJogo.pasta_de_mods_no_perfil`)."""
    sub = jogo.definicao.pasta_de_mods_no_perfil
    if not sub:
        return jogo.pasta
    return fs.pasta_local_do_usuario().joinpath(*sub.split("/"))
