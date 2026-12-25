"""Pasta que recusa gravação no Windows (permissão, antivírus, "Acesso a pastas controladas").

O tempfile do Python repete a tentativa bilhões de vezes nesse caso, e o app ficava preso na aba
Diagnóstico: as abas não voltavam e a janela não fechava. Aqui a recusa é simulada como no Windows, com
um limite de tentativas para o teste falhar em vez de rodar para sempre.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from conftest import esperar

from bestafera_modmanager.dominio.modelos import Gravidade
from bestafera_modmanager.infra import arquivos

_LIMITE = 20


class _ComoNoWindows:
    """O módulo `os` visto pelo tempfile, dizendo que o sistema é o Windows."""

    name = "nt"

    def __getattr__(self, nome: str):
        return getattr(os, nome)


@pytest.fixture
def bloquear(monkeypatch: pytest.MonkeyPatch):
    def _bloquear(pasta: Path) -> list[str]:
        tentativas: list[str] = []
        abrir, criar_pasta = os.open, os.mkdir

        def negar(caminho) -> None:
            if Path(caminho).parent != pasta:
                return
            tentativas.append(str(caminho))
            if len(tentativas) > _LIMITE:
                raise RuntimeError("continuou tentando gravar numa pasta bloqueada")
            raise PermissionError(13, "Permission denied", str(caminho))

        def abrir_negado(caminho, *a, **k):
            negar(caminho)
            return abrir(caminho, *a, **k)

        def criar_pasta_negado(caminho, *a, **k):
            negar(caminho)
            return criar_pasta(caminho, *a, **k)

        monkeypatch.setattr(os, "open", abrir_negado)
        monkeypatch.setattr(os, "mkdir", criar_pasta_negado)
        monkeypatch.setattr(tempfile, "_os", _ComoNoWindows())
        return tentativas

    return _bloquear


def test_pode_escrever_desiste_na_primeira_recusa(tmp_path, bloquear):
    assert arquivos.pode_escrever(tmp_path)
    assert not list(tmp_path.iterdir())  # a prova não deixa nada para trás
    tentativas = bloquear(tmp_path)
    assert not arquivos.pode_escrever(tmp_path)
    assert len(tentativas) == 1


@pytest.mark.parametrize(
    "gravar",
    [
        lambda p: arquivos.gravar_json_atomico(p / "a.json", {}),
        lambda p: arquivos.gravar_texto_atomico(p / "a.txt", "x"),
        lambda p: arquivos.gravar_bytes_atomico(p / "a.bin", b"x"),
        lambda p: arquivos.criar_pasta_temporaria(p, ".lote_"),
    ],
    ids=["json", "texto", "bytes", "pasta"],
)
def test_gravacao_recusada_vira_erro_na_hora(tmp_path, bloquear, gravar):
    tentativas = bloquear(tmp_path)
    with pytest.raises(PermissionError):
        gravar(tmp_path)
    assert len(tentativas) == 1


def test_nome_repetido_ganha_outra_tentativa(tmp_path, monkeypatch):
    nomes = iter(["igual", "igual", "outro", "igual", "nova"])
    monkeypatch.setattr(arquivos.secrets, "token_hex", lambda _n: next(nomes))
    (tmp_path / "x_igual").write_text("de outra pessoa")
    fd, caminho = arquivos._criar_temporario(tmp_path, "x_")
    os.close(fd)
    assert Path(caminho).name == "x_outro"
    assert arquivos.criar_pasta_temporaria(tmp_path, "x_").name == "x_nova"
    assert (tmp_path / "x_igual").read_text() == "de outra pessoa"


def test_diagnostico_de_jogo_bloqueado_termina_e_libera_as_abas(app, mm, jogo, bloquear):
    from bestafera_modmanager.ui.janela import JanelaPrincipal
    from bestafera_modmanager.ui.paginas.diagnostico import PaginaDiagnostico

    config = mm.config()
    config.verificar_atualizacoes = False
    mm.salvar_config(config)
    janela = JanelaPrincipal(mm)
    esperar(app, janela.executor)
    bloquear(jogo.pasta)
    janela.abas.setCurrentWidget(next(p for p in janela.paginas if isinstance(p, PaginaDiagnostico)))
    esperar(app, janela.executor)
    assert not janela.executor.trabalhando and janela.abas.isEnabled()
    gravidades = {v.titulo: v.gravidade for v in mm.verificar(jogo)}
    assert gravidades["A pasta do jogo está bloqueada para escrita"] is Gravidade.ERRO
    janela.close()
