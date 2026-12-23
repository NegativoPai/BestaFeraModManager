"""Fixtures: um jogo falso (RE2 Game Pass) e um Mod Manager com dados numa pasta temporaria."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from bestafera_modmanager.aplicacao import ModManager
from bestafera_modmanager.dominio import catalogo
from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja
from bestafera_modmanager.infra import instancia
from bestafera_modmanager.infra.armazenamento import Armazenamento


@pytest.fixture(autouse=True)
def _sem_marca_de_app_aberto():
    """Nenhum teste deixa presa a marca de "app aberto".

    A marca é um mutex com nome, que vale para o processo inteiro: um teste que faça o app se
    marcar de novo (o caminho de erro de `abrir_desinstalador`) faria todos os testes seguintes
    acharem que o app está rodando. Só acontece no Windows; fora dele é no-op.
    """
    yield
    instancia.soltar()


@pytest.fixture(autouse=True)
def _cores_de_fabrica():
    """O tema e a cor valem para o processo inteiro: cada teste começa com os de fábrica."""
    from bestafera_modmanager.ui import tema

    tema.definir(tema.TEMA_PADRAO, tema.DESTAQUE_PADRAO)


@pytest.fixture
def pasta_jogo(tmp_path: Path) -> Path:
    content = tmp_path / "XboxGames" / "RESIDENT EVIL 2" / "Content"
    content.mkdir(parents=True)
    (content / "re2.exe").write_bytes(b"exe v1")
    (content / "appxmanifest.xml").write_text("<Package/>")
    return content


@pytest.fixture
def jogo(pasta_jogo: Path) -> JogoInstalado:
    return JogoInstalado(catalogo.por_id("re2"), pasta_jogo, Loja.GAME_PASS)


@pytest.fixture
def arm(tmp_path: Path, jogo: JogoInstalado) -> Armazenamento:
    a = Armazenamento(tmp_path / "dados")
    a.salvar_jogos([jogo])
    return a


@pytest.fixture
def mm(arm: Armazenamento) -> ModManager:
    return ModManager(arm)


@pytest.fixture(scope="session")
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def esperar(app, executor):
    """Deixa as tarefas em segundo plano terminarem e os sinais chegarem."""
    for _ in range(100):
        executor._pool.waitForDone(100)
        app.processEvents()
        if not executor.trabalhando:
            break
    app.processEvents()


def chave_do_mod(mm, jogo, nome: str = "p") -> str:
    return {s.addon.nome: s.chave for s in mm.situacao(jogo)}[nome]


def criar_zip(destino: Path, arquivos: dict[str, bytes | str]) -> Path:
    with zipfile.ZipFile(destino, "w") as z:
        for nome, conteudo in arquivos.items():
            z.writestr(nome, conteudo)
    return destino


@pytest.fixture
def zip_modinfo(tmp_path: Path) -> Path:
    """Pacote com modinfo.ini: base + 2 addons opcionais."""
    return criar_zip(
        tmp_path / "BESTA FERA SCRIPT v9.zip",
        {
            "BESTA FERA SCRIPT/modinfo.ini": "name = BESTA FERA SCRIPT\nauthor = NegativoPai\nversion = v9\n",
            "BESTA FERA SCRIPT/screenshot.jpg": b"jpg",
            "BESTA FERA SCRIPT/reframework/autorun/besta_0_base.lua": "-- base",
            "BF - Hitkill/modinfo.ini": "name = Hitkill\nAddonFor = BESTA FERA SCRIPT\n",
            "BF - Hitkill/reframework/autorun/besta_hitkill.lua": "-- hitkill",
            "BF - Textura/modinfo.ini": "name = Textura\nAddonFor = BESTA FERA SCRIPT\n",
            "BF - Textura/natives/STM/tex/x.tex": b"tex",
        },
    )
