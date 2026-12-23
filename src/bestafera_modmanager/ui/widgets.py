"""Peças pequenas reutilizadas pelas telas: selo, cartão, estado vazio, links seguros.

Texto de terceiros (nome e descrição de mod, nome de arquivo, release do GitHub) nunca
vira HTML: o Qt interpreta HTML sozinho em QLabel, QMessageBox e dica (tooltip) quando o
texto "parece" HTML. Por isso `rotulo` e `Selo` são sempre texto puro e as dicas com
conteúdo externo passam por `dica_segura`.
"""

from __future__ import annotations

import html
import time
import urllib.parse
from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import QByteArray, QEvent, QRectF, QSize, Qt, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QIcon,
    QImage,
    QImageReader,
    QPainter,
    QPaintEvent,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QBoxLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..dominio.modelos import Loja
from ..i18n import t
from . import tema
from .recursos import caminho as caminho_recurso

# Links que a interface pode abrir no navegador. Qualquer outro é ignorado (um texto de
# mod ou de release não consegue mandar o usuário para um site qualquer).
# superblt.znix.xyz: site oficial do SuperBLT (linkado no README dele no GitHub), único lugar da
# versão 32-bit do PAYDAY 2; só abre no navegador, o app não baixa nada de lá.
# modworkshop.net: onde ficam os mods do PAYDAY 2 (DefinicaoJogo.site_de_mods); também só navegador.
# www.nexusmods.com: página oficial do carregador que o app não instala (frameworks.link_nao_serve),
# para quem quiser instalar por conta própria; o app nunca baixa nada de lá.
_SITES_PERMITIDOS = frozenset(
    {"github.com", "www.virustotal.com", "superblt.znix.xyz", "modworkshop.net", "www.nexusmods.com"}
)

_MAX_CAPA = 4096  # lado máximo em pixels: imagem gigante de propósito não trava a tela


class Selo(QLabel):
    """Etiqueta curta de estado ("instalado", "DLL", "recomendado"). As cores de cada tom ("neutro",
    "ok", "aviso" e "erro") estão no QSS, para acompanhar a troca de tema com o app aberto."""

    def __init__(self, texto: str = "", tom: str = "neutro", parent: QWidget | None = None):
        super().__init__(texto, parent)
        self.setObjectName("selo")
        self.definir(texto, tom)

    def definir(self, texto: str, tom: str = "neutro") -> None:
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(texto)
        if tom != self.property("tom"):
            self.setProperty("tom", tom)
            self.style().unpolish(self)  # o Qt só relê a regra do QSS quando o widget é repolido
            self.style().polish(self)
        self.setVisible(bool(texto))


class Cartao(QFrame):
    def __init__(self, parent: QWidget | None = None, margem: int = 14):
        super().__init__(parent)
        self.setObjectName("cartao")
        self.corpo = QVBoxLayout(self)
        self.corpo.setContentsMargins(margem, margem, margem, margem)
        self.corpo.setSpacing(8)


class Desenho(QWidget):
    """Desenho em SVG dos recursos, nítido em qualquer escala de tela. O arquivo usa as cores do tema
    padrão; aqui o destaque e o cinza das chaves viram os do tema atual, mesmo se ele mudar com a tela
    aberta. É enfeite: o texto ao lado diz tudo."""

    def __init__(self, arquivo: str, tamanho: QSize, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(tamanho)
        caminho = caminho_recurso(arquivo)
        self._fonte = caminho.read_text(encoding="utf-8") if caminho.exists() else ""
        self._cores = ("", "")
        self._svg = QSvgRenderer(self)

    def _colorir(self) -> None:
        cores = (tema.DESTAQUE, tema.BORDA_FORTE)
        if cores == self._cores:
            return
        self._cores = cores
        padrao = tema.TEMAS[tema.TEMA_PADRAO]
        svg = self._fonte.replace(padrao.destaque, cores[0]).replace(padrao.borda_forte, cores[1])
        self._svg.load(QByteArray(svg.encode("utf-8")))

    def paintEvent(self, _evento: QPaintEvent) -> None:
        self._colorir()
        if self._svg.isValid():
            self._svg.render(QPainter(self), QRectF(self.rect()))


def ler_capa(caminho: Path, largura: int = 0) -> QImage | None:
    """Capa vem de pacote de terceiros: só PNG/JPG, formato pela extensão (nunca adivinhado
    pelo conteúdo, que abriria outros decodificadores) e tamanho limitado. Com `largura`, volta
    reduzida, para a grade não guardar as imagens inteiras."""
    formato = {".png": b"png", ".jpg": b"jpg", ".jpeg": b"jpg"}.get(caminho.suffix.lower())
    if not formato:
        return None
    leitor = QImageReader(str(caminho), formato)
    leitor.setDecideFormatFromContent(False)
    tamanho = leitor.size()
    if not tamanho.isValid() or max(tamanho.width(), tamanho.height()) > _MAX_CAPA:
        return None
    if largura and tamanho.width() > largura:
        leitor.setScaledSize(QSize(largura, max(1, round(tamanho.height() * largura / tamanho.width()))))
    imagem = leitor.read()
    return None if imagem.isNull() else imagem


class ImagemAjustavel(QWidget):
    """Imagem que se encaixa na largura que houver, sem distorcer. Um QLabel com a imagem dentro exige a
    largura inteira dela e não deixa o painel em volta encolher."""

    def __init__(self, altura: int, parent: QWidget | None = None):
        super().__init__(parent)
        self._altura_maxima = altura
        self._imagem = QImage()
        self._pronta = QPixmap()  # já no tamanho da tela: reduzir a imagem a cada pintura seria lento

    def definir(self, imagem: QImage | None) -> None:
        self._imagem = imagem if imagem is not None else QImage()
        self._pronta = QPixmap()
        self.setVisible(not self._imagem.isNull())
        self._acertar_altura()
        self.update()

    def _acertar_altura(self) -> None:
        """Num painel estreito a imagem fica mais baixa, e o texto sobe junto em vez de sobrar um vão."""
        if not self._imagem.isNull():
            proporcional = round(self.width() * self._imagem.height() / self._imagem.width())
            self.setFixedHeight(max(1, min(self._altura_maxima, proporcional)))

    def resizeEvent(self, evento: QResizeEvent) -> None:
        super().resizeEvent(evento)
        self._acertar_altura()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        if self._imagem.isNull():
            return
        escala = self.devicePixelRatioF()
        alvo = self._imagem.size().scaled(self.size() * escala, Qt.AspectRatioMode.KeepAspectRatio)
        if self._pronta.size() != alvo:
            self._pronta = QPixmap.fromImage(
                self._imagem.scaled(
                    alvo, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
            )
        largura, altura = alvo.width() / escala, alvo.height() / escala
        area = QRectF((self.width() - largura) / 2, (self.height() - altura) / 2, largura, altura)
        QPainter(self).drawPixmap(area, self._pronta, QRectF(self._pronta.rect()))


class FilaQueEmpilha(QWidget):
    """Botões (à direita) ou selos (à esquerda) lado a lado. Quando não cabem (letra larga, painel
    estreito), ficam um embaixo do outro, em vez de alargar o painel e empurrar o resto da tela."""

    _ATE_LADO_A_LADO = 215  # px que a fila pode exigir do painel para não empilhar

    def __init__(self, itens: Iterable[QWidget], a_esquerda: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self._fila = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._fila.setContentsMargins(0, 0, 0, 0)
        self._fila.setSpacing(6 if a_esquerda else 8)
        self._itens = tuple(itens)
        if not a_esquerda:
            self._fila.addStretch(1)
        for item in self._itens:
            self._fila.addWidget(item)
            if a_esquerda:
                self._fila.setAlignment(item, Qt.AlignmentFlag.AlignLeft)
        if a_esquerda:
            self._fila.addStretch(1)

    def _larguras(self) -> list[int]:
        return [i.minimumSizeHint().width() for i in self._itens if not i.isHidden()]

    def _lado_a_lado(self) -> int:
        larguras = self._larguras()
        return sum(larguras) + self._fila.spacing() * max(0, len(larguras) - 1)

    def minimumSizeHint(self) -> QSize:
        largura = max([min(self._lado_a_lado(), self._ATE_LADO_A_LADO), *self._larguras()])
        return QSize(largura, super().minimumSizeHint().height())

    def _arrumar(self) -> None:
        cabe = self._lado_a_lado() <= self.width()
        direcao = QBoxLayout.Direction.LeftToRight if cabe else QBoxLayout.Direction.TopToBottom
        if direcao != self._fila.direction():
            self._fila.setDirection(direcao)
            self.updateGeometry()

    def resizeEvent(self, evento: QResizeEvent) -> None:
        super().resizeEvent(evento)
        self._arrumar()

    def event(self, evento: QEvent) -> bool:
        if evento.type() == QEvent.Type.LayoutRequest:  # um item apareceu, sumiu ou mudou de texto
            self._arrumar()
        return super().event(evento)


class EstadoVazio(QWidget):
    """O que aparece no lugar de uma lista vazia: diz o que fazer, não só que está vazio."""

    _TAMANHO_DESENHO = QSize(175, 112)  # a proporção dos arquivos recursos/vazio_*.svg

    def __init__(
        self,
        titulo: str,
        texto: str,
        botoes: list[QPushButton] | None = None,
        parent: QWidget | None = None,
        desenho: str = "",
    ):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.addStretch(1)
        if desenho:
            v.addWidget(Desenho(desenho, self._TAMANHO_DESENHO), 0, Qt.AlignmentFlag.AlignHCenter)
            v.addSpacing(14)
        self.titulo = rotulo(titulo, "secao")
        self.texto = rotulo(texto, "fraco")
        for w in (self.titulo, self.texto):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            w.setWordWrap(True)
            v.addWidget(w)
        if botoes:
            h = QHBoxLayout()
            h.addStretch(1)
            for b in botoes:
                h.addWidget(b)
            h.addStretch(1)
            v.addSpacing(8)
            v.addLayout(h)
        v.addStretch(2)


def rotulo(texto: str, nome: str = "", quebra: bool = False) -> QLabel:
    r = QLabel()
    r.setTextFormat(Qt.TextFormat.PlainText)
    r.setText(texto)
    if nome:
        r.setObjectName(nome)
    r.setWordWrap(quebra)
    return r


def botao(texto: str, nome: str = "", dica: str = "") -> QPushButton:
    b = QPushButton(texto)
    if nome:
        b.setObjectName(nome)
    if dica:
        b.setToolTip(dica_segura(dica))
    if nome == "perigo":  # com o destaque vermelho de alguns jogos, só a cor não bastaria
        b.setIcon(icone_estado("remover"))
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def icone_colorido(arquivo: str, cor: str, tamanho: int = 16) -> QIcon:
    """Ícone dos recursos para um botão, no tamanho de texto da interface.

    Um `.svg` em traço é pintado na cor pedida, porque a cor de destaque muda nas Configurações e
    o desenho não pode ter cor fixa. Um `.png` é desenho em pixel, feito no tamanho exato do botão:
    vai como está, com a versão `@2x` quando ela existe, para não borrar em tela de alta densidade.
    Arquivo que não existe devolve ícone vazio, e o botão fica só com o texto."""
    caminho = caminho_recurso(arquivo)
    if not arquivo or not caminho.exists():
        return QIcon()
    if caminho.suffix.lower() == ".png":
        icone = QIcon(str(caminho))
        dobro = caminho_recurso("%s@2x%s" % (caminho.stem, caminho.suffix))
        if dobro.exists():
            icone.addFile(str(dobro))
        return icone
    icone = QIcon()
    for escala in (1, 2, 3):  # a tela da pessoa pode estar em 100%, 200% ou 300%
        pix = QIcon(str(caminho)).pixmap(QSize(tamanho * escala, tamanho * escala))
        pintor = QPainter(pix)
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        pintor.fillRect(pix.rect(), QColor(cor))
        pintor.end()
        icone.addPixmap(pix)
    return icone


_COR_ESTADO = {
    "ok": tema.OK,
    "aviso": tema.AVISO,
    "erro": tema.ERRO,
    "remover": tema.ERRO,
    "instalar": tema.TEXTO,
    "atualizar": tema.TEXTO,
}


def icone_estado(estado: str) -> QIcon:
    """O ícone de um estado. Cada um tem uma forma: é ela, e não só a cor, que diz o que é."""
    arquivo = "mais.svg" if estado == "instalar" else "estado_%s.svg" % estado
    return icone_colorido(arquivo, _COR_ESTADO[estado], 12)


def titulo_de_estado(texto: str, estado: str) -> tuple[QHBoxLayout, QLabel]:
    """Título de um aviso, com o ícone do estado na frente. Devolve a linha pronta e o texto dela."""
    titulo = rotulo(texto, "secao", quebra=True)
    titulo.setStyleSheet("color: %s;" % _COR_ESTADO[estado])
    icone = QLabel()
    icone.setPixmap(icone_colorido("estado_%s.svg" % estado, _COR_ESTADO[estado], 16).pixmap(QSize(16, 16)))
    fila = QHBoxLayout()
    fila.setSpacing(8)
    fila.addWidget(icone, 0, Qt.AlignmentFlag.AlignVCenter)
    fila.addWidget(titulo, 1)
    return fila, titulo


def dica_segura(texto: str) -> str:
    """Dica (tooltip) com texto externo: escapado e embrulhado, mostra o texto literal."""
    return "<qt>%s</qt>" % html.escape(texto).replace("\n", "<br>") if texto else ""


def abrir_pasta(caminho: Path) -> None:
    if caminho.is_dir():
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(caminho)))


def link_permitido(url: str) -> bool:
    partes = urllib.parse.urlsplit(url)
    return partes.scheme == "https" and (partes.hostname or "").lower() in _SITES_PERMITIDOS


def abrir_link(url: str) -> bool:
    if not link_permitido(url):
        return False
    return QDesktopServices.openUrl(QUrl(url))


def tamanho_legivel(n: int) -> str:
    for unidade in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidade == "GB":
            return ("%d %s" % (n, unidade)) if unidade == "B" else ("%.1f %s" % (n, unidade))
        n /= 1024
    return ""


def quando_legivel(instante: float) -> str:
    return time.strftime(t("%d/%m/%Y %H:%M"), time.localtime(instante))


def linha(*widgets: QWidget, espaco: int = 8, esticar: bool = True) -> QHBoxLayout:
    h = QHBoxLayout()
    h.setSpacing(espaco)
    for w in widgets:
        h.addWidget(w)
    if esticar:
        h.addStretch(1)
    return h


def nome_loja(loja: Loja) -> str:
    return {
        Loja.GAME_PASS: "Game Pass",
        Loja.STEAM: "Steam",
        Loja.EPIC: "Epic Games",
        Loja.GOG: "GOG",
        Loja.MANUAL: t("Pasta manual"),
    }[loja]
