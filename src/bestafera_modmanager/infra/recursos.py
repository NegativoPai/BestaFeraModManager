"""Acha recursos/ e as capas dos jogos tanto rodando do código quanto do .exe do PyInstaller."""

from __future__ import annotations

import sys
from pathlib import Path


def pasta() -> Path:
    """recursos/ na raiz do repositório, ou dentro do .exe (o PyInstaller põe em sys._MEIPASS)."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3])) / "recursos"


def caminho(nome: str) -> Path:
    return pasta() / nome


def capa(jogo_id: str) -> Path:
    """Capa de um jogo do catálogo; pode não existir. São os mesmos arquivos do site, para não haver
    duas cópias no repositório: no .exe eles ficam em capas/ (veja ferramentas/gerar_exe.py)."""
    dentro_do_exe = getattr(sys, "_MEIPASS", None)
    raiz = Path(dentro_do_exe) if dentro_do_exe else Path(__file__).resolve().parents[3] / "docs" / "assets"
    return raiz / "capas" / ("%s.jpg" % jogo_id)
