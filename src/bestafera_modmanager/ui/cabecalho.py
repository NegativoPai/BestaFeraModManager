"""Fundo do cabeçalho: a capa do jogo selecionado, desfocada e escurecida, só para dar o clima dele.

A capa é um arquivo do próprio app (veja infra/recursos.py): nada é baixado. Jogo sem capa fica com
o fundo liso de sempre.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPaintEvent
from PySide6.QtWidgets import QFrame, QWidget

from ..dominio import catalogo
from . import tema
from .recursos import capa

ALTURA = 104
_DESFOQUE = (30, 14)  # a capa é reduzida a este tamanho: nada do desenho nem do logo dela continua legível
_AMPLIACOES = 4  # dobrar aos poucos suaviza; ampliar de uma vez deixaria quadrados à mostra
_SATURACAO = 0.8
# Brilho máximo (0 a 255) da capa antes do véu: capa muito clara é escurecida até aqui, para o texto
# por cima ter contraste AA (4,5:1) em qualquer jogo.
_BRILHO_MAXIMO = 120
# Quanto da capa aparece da esquerda (onde fica o nome do jogo) para a direita.
_VEU = ((0.0, 0.35), (0.45, 0.60), (1.0, 0.55))


def desfocar(imagem: QImage) -> QImage:
    """A capa desfocada, um pouco menos saturada e com o brilho limitado a `_BRILHO_MAXIMO`."""
    suave = Qt.TransformationMode.SmoothTransformation
    pequena = imagem.scaled(*_DESFOQUE, Qt.AspectRatioMode.IgnoreAspectRatio, suave)
    pequena = pequena.convertToFormat(QImage.Format.Format_RGB32)
    pontos = [(x, y) for y in range(pequena.height()) for x in range(pequena.width())]
    cores = {p: pequena.pixelColor(*p) for p in pontos}
    brilho = {p: 0.2126 * c.red() + 0.7152 * c.green() + 0.0722 * c.blue() for p, c in cores.items()}
    escala = min(1.0, _BRILHO_MAXIMO / max(1.0, *brilho.values()))
    for p, cor in cores.items():
        canais = (cor.red(), cor.green(), cor.blue())
        novos = (round((brilho[p] + (c - brilho[p]) * _SATURACAO) * escala) for c in canais)
        pequena.setPixelColor(*p, QColor(*(min(255, max(0, n)) for n in novos)))
    for _ in range(_AMPLIACOES):
        pequena = pequena.scaled(pequena.size() * 2, Qt.AspectRatioMode.IgnoreAspectRatio, suave)
    return pequena


class Cabecalho(QFrame):
    """A faixa do topo. `definir_jogo` troca a capa do fundo; o resto é um QFrame comum."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("cabecalho")
        self.setMinimumHeight(ALTURA)
        self._jogo_id = ""
        self._capa: QImage | None = None

    @property
    def tem_capa(self) -> bool:
        return self._capa is not None

    def definir_jogo(self, jogo_id: str) -> None:
        """Id do catálogo, ou "" quando nenhum jogo está selecionado."""
        if jogo_id == self._jogo_id:
            return
        self._jogo_id = jogo_id
        # versões do mesmo jogo (PAYDAY 2 e o legacy) usam a capa do principal, como no site
        principal = catalogo.VERSOES.get(jogo_id, jogo_id)
        imagem = QImage(str(capa(principal))) if jogo_id else QImage()
        self._capa = None if imagem.isNull() else desfocar(imagem)
        self.update()

    def paintEvent(self, evento: QPaintEvent) -> None:
        super().paintEvent(evento)  # fundo liso e linha de baixo, pelo QSS
        if self._capa is None:
            return
        area = self.rect().adjusted(0, 0, 0, -1)  # a linha de baixo continua à mostra
        altura = self._capa.width() * area.height() // max(1, area.width())
        altura = min(max(1, altura), self._capa.height())
        origem = QRect(0, (self._capa.height() - altura) // 3, self._capa.width(), altura)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        pintor.drawImage(area, self._capa, origem)
        veu = QLinearGradient(area.topLeft(), area.topRight())
        for posicao, visivel in _VEU:
            cor = QColor(tema.FUNDO)
            cor.setAlphaF(1 - visivel)
            veu.setColorAt(posicao, cor)
        pintor.fillRect(area, veu)
