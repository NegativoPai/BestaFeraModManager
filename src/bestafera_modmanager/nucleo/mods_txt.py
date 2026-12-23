"""A lista de mods ligados de um carregador (o `Mods/mods.txt` do UE4SS).

O UE4SS só carrega o mod que estiver nessa lista com valor 1. Quem instala à mão tem de abrir o
arquivo e escrever a linha; quando esquece, o mod simplesmente não acontece e nada explica por quê.

O arquivo é de terceiro (vem com o UE4SS e a pessoa pode ter mexido nele), então aqui vale a regra
mais cuidadosa do app: só a linha do mod que está entrando ou saindo muda. Nenhuma outra linha,
comentário, espaço, acento, fim de linha ou marca de início de arquivo é reescrito. Por isso o
`mods.txt` que vem dentro de um mod nunca vai para o jogo (`seguranca.e_lista_de_mods`): ele
apagaria as linhas dos outros mods.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from ..dominio.modelos import JogoInstalado
from ..infra import arquivos as fs
from .destino import pasta_dos_mods

log = logging.getLogger(__name__)

# "BPModLoaderMod : 1", "InfiniteAmmo:0", com espaço antes e depois à vontade.
_ENTRADAS = frozenset({"scripts/main.lua", "dlls/main.dll"})  # por onde o UE4SS começa um mod
_LINHA = re.compile(r"^(\s*)([^;:\s][^;:]*?)(\s*:\s*)([01])(\s*)$")


def arquivo(jogo: JogoInstalado) -> Path | None:
    """O arquivo da lista deste jogo, se o jogo tem um e ele existe (quem o traz é o carregador)."""
    if not jogo.definicao.lista_de_mods:
        return None
    pasta, nome = jogo.definicao.lista_de_mods
    caminho = fs.juntar_seguro(pasta_dos_mods(jogo), pasta + nome)
    return caminho if caminho.is_file() and not fs.e_link(caminho) else None


def nomes_dos_mods(jogo: JogoInstalado, caminhos: list[str]) -> list[str]:
    """Nomes que este pacote tem na lista: as pastas dele dentro da pasta de mods do carregador.

    Com uma pasta só, é ela. Com várias, entram as que o UE4SS sabe rodar (`_ENTRADAS`): uma pasta
    de apoio, como a `shared` das bibliotecas em Lua, não é mod e não vai para a lista."""
    if not jogo.definicao.lista_de_mods:
        return []
    pasta = jogo.definicao.lista_de_mods[0]
    pastas: dict[str, str] = {}  # em minúsculas -> como o pacote escreve
    rodam: set[str] = set()
    for caminho in caminhos:
        nome, barra, dentro = caminho[len(pasta) :].partition("/")
        if not caminho.lower().startswith(pasta) or not barra:
            continue
        pastas.setdefault(nome.lower(), nome)
        if dentro.lower() in _ENTRADAS:
            rodam.add(nome.lower())
    return [nome for chave, nome in pastas.items() if len(pastas) == 1 or chave in rodam]


def _partes(caminho: Path) -> tuple[str, list[str], str]:
    """(marca de início de arquivo, linhas sem o fim de linha, fim de linha usado)."""
    bruto = caminho.read_bytes().decode("utf-8-sig", errors="strict")
    marca = "\ufeff" if caminho.read_bytes().startswith(b"\xef\xbb\xbf") else ""
    fim = "\r\n" if "\r\n" in bruto else "\n"
    return marca, bruto.split(fim), fim


def _gravar(caminho: Path, marca: str, linhas: list[str], fim: str) -> str:
    fs.gravar_texto_atomico(caminho, marca + fim.join(linhas))
    return fs.hash_arquivo(caminho)


def ligar(jogo: JogoInstalado, nome: str) -> str:
    """Põe (ou liga) a linha deste mod. Devolve o novo SHA-256 do arquivo, ou "" se nada mudou."""
    caminho = arquivo(jogo)
    if caminho is None or not nome:
        return ""
    marca, linhas, fim = _partes(caminho)
    for i, linha in enumerate(linhas):
        achado = _LINHA.match(linha)
        if achado and achado.group(2).strip().lower() == nome.lower():
            if achado.group(4) == "1":
                return ""  # já estava ligado: não reescreve o arquivo à toa
            linhas[i] = "%s%s%s1%s" % (achado.group(1), achado.group(2), achado.group(3), achado.group(5))
            log.info("mods.txt: %s ligado", nome)
            return _gravar(caminho, marca, linhas, fim)
    # Antes do primeiro comentário: o UE4SS deixa no fim um aviso para não mexer no que vem depois.
    onde = next((i for i, linha in enumerate(linhas) if linha.lstrip().startswith(";")), len(linhas))
    if onde == len(linhas) and not linhas[-1]:
        onde -= 1  # o arquivo termina com quebra de linha: entra antes dela, sem deixar linha em branco
    linhas.insert(onde, "%s : 1" % nome)
    log.info("mods.txt: %s acrescentado", nome)
    return _gravar(caminho, marca, linhas, fim)


def tirar(jogo: JogoInstalado, nome: str) -> str:
    """Tira a linha deste mod da lista. Devolve o novo SHA-256, ou "" se não havia nada para tirar."""
    caminho = arquivo(jogo)
    if caminho is None or not nome:
        return ""
    marca, linhas, fim = _partes(caminho)
    sobram = [
        linha
        for linha in linhas
        if not ((achado := _LINHA.match(linha)) and achado.group(2).strip().lower() == nome.lower())
    ]
    if len(sobram) == len(linhas):
        return ""
    log.info("mods.txt: %s tirado", nome)
    return _gravar(caminho, marca, sobram, fim)
