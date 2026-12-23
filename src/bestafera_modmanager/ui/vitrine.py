"""A lista de mods em grade com capas ou em lista compacta.

É só outro jeito de ver a árvore da aba Mods: cada item daqui aponta para uma linha de lá, e marcar,
selecionar e abrir o menu acontecem sempre na árvore. Assim os formatos nunca discordam entre si."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QPointF, QRect, QRectF, QSize, QSizeF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QListView,
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from ..dominio.modelos import FormatoDeMods
from . import tema
from .widgets import dica_segura, ler_capa

_PAPEL_CARTAO = Qt.ItemDataRole.UserRole
_CAIXA = 17  # lado da caixa de marcar
_LARGURA_MINIMA = {FormatoDeMods.GRADE: 138, FormatoDeMods.COMPACTA: 200}
_PROPORCAO_CAPA = 9 / 16
_CORTE_ACEITO = 0.72  # fração mínima da imagem que precisa sobrar para ela ser cortada (4:3 ainda passa)
_MANTER = Qt.AspectRatioMode.KeepAspectRatio
_ALTURA_PACOTE = 32
_LARGURA_MINIATURA = 480  # em pixels: um cartão da grade em tela de 200%
_MAX_MINIATURAS = 120  # as mais antigas saem da memória e são lidas de novo se voltarem à tela

_Indice = QModelIndex | QPersistentModelIndex


@dataclass(frozen=True)
class Cartao:
    """O que um item mostra. Pacote é o cabeçalho de um grupo de mods e só usa nome e marcado."""

    nome: str
    marcado: Qt.CheckState
    pacote: bool = False
    autor: str = ""
    estado: str = ""
    cor_estado: str = ""
    icone_estado: QIcon | None = None
    pendente: bool = False
    capa: Path | None = None


def iniciais(nome: str) -> str:
    """Até duas letras para o lugar da capa que o mod não tem: "No Film Grain" vira "NF" e
    "Skins-Unlocker" vira "SU"."""
    palavras = "".join(c if c.isalnum() else " " for c in nome).split()
    return "".join(p[0] for p in palavras)[:2].upper()


class Vitrine(QListWidget):
    marcar = Signal(str)  # chave do item cuja caixa foi clicada
    escolhido = Signal(str)  # chave do item que virou o atual

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("vitrine")
        self.formato = FormatoDeMods.GRADE
        self._itens: dict[str, QListWidgetItem] = {}
        self._miniaturas: OrderedDict[Path, QImage | None] = OrderedDict()
        self._a_ler: list[Path] = []
        self._leitura = QTimer(self)
        self._leitura.setInterval(0)
        self._leitura.timeout.connect(self._ler_proxima)
        self.setItemDelegate(_Delegado(self))
        # Lista que quebra linha, e não IconMode: só assim o cabeçalho do pacote ocupa a linha inteira.
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.verticalScrollBar().setSingleStep(24)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.currentItemChanged.connect(self._ao_escolher)

    # ---- conteúdo ---------------------------------------------------------------------
    def definir_formato(self, formato: FormatoDeMods) -> None:
        self.formato = formato
        self.scheduleDelayedItemsLayout()
        self.viewport().update()

    def preencher(self, cartoes: list[tuple[str, Cartao]]) -> None:
        """Troca tudo. A chave é a do mod ou a do pacote, e volta nos sinais."""
        self.blockSignals(True)
        self.clear()
        self._itens.clear()
        self._miniaturas.clear()  # uma atualização do mod pode ter trocado a imagem no mesmo caminho
        self._a_ler.clear()
        for chave, cartao in cartoes:
            item = QListWidgetItem()
            item.setData(_PAPEL_CARTAO, (chave, cartao))
            self.addItem(item)
            self._itens[chave] = item
            self._descrever(item, cartao)
        self.blockSignals(False)

    def atualizar(self, chave: str, cartao: Cartao) -> None:
        item = self._itens.get(chave)
        if item:
            item.setData(_PAPEL_CARTAO, (chave, cartao))
            self._descrever(item, cartao)

    @staticmethod
    def _descrever(item: QListWidgetItem, cartao: Cartao) -> None:
        # A dica mostra inteiro o que a largura cortou, e diz por escrito o estado que na lista
        # compacta é só um ícone.
        item.setToolTip(dica_segura("\n".join(p for p in (cartao.nome, cartao.estado) if p)))
        # Para leitor de tela. O nome não vai em DisplayRole porque quem desenha é o delegado.
        partes = [cartao.nome, cartao.autor, cartao.estado]
        item.setData(Qt.ItemDataRole.AccessibleTextRole, ", ".join(p for p in partes if p))

    def esconder(self, chave: str, oculto: bool) -> None:
        item = self._itens.get(chave)
        if item:
            item.setHidden(oculto)

    def escolher(self, chave: str) -> None:
        item = self._itens.get(chave)
        if item is not self.currentItem():
            self.blockSignals(True)
            self.setCurrentItem(item)
            self.blockSignals(False)
            self.viewport().update()

    def chave_em(self, item: QListWidgetItem | None) -> str:
        return item.data(_PAPEL_CARTAO)[0] if item else ""

    def _ao_escolher(self, atual: QListWidgetItem | None, _anterior: QListWidgetItem | None) -> None:
        self.escolhido.emit(self.chave_em(atual))

    # ---- capas --------------------------------------------------------------------------
    def miniatura(self, caminho: Path) -> QImage | None:
        """A capa já lida, ou None enquanto ela não chega. Só pede a leitura do que está na tela."""
        if caminho in self._miniaturas:
            self._miniaturas.move_to_end(caminho)
            return self._miniaturas[caminho]
        if caminho not in self._a_ler:
            self._a_ler.append(caminho)
            self._leitura.start()
        return None

    def _ler_proxima(self) -> None:
        """Uma capa por volta do laço de eventos: a tela segue respondendo com muitos mods."""
        if not self._a_ler:
            self._leitura.stop()
            return
        caminho = self._a_ler.pop(0)
        self._miniaturas[caminho] = ler_capa(caminho, _LARGURA_MINIATURA)
        while len(self._miniaturas) > max(_MAX_MINIATURAS, self._cabem_na_tela()):
            self._miniaturas.popitem(last=False)
        self.viewport().update()

    def _cabem_na_tela(self) -> int:
        """Quantos cartões aparecem de uma vez, contando os cortados. Guardar menos capas que isso
        faria a tela apagar e reler sem parar as que ela mesma está mostrando."""
        cartao = self.tamanho(Cartao("", Qt.CheckState.Unchecked))
        colunas = max(1, self.viewport().width() // cartao.width())
        return colunas * (self.viewport().height() // cartao.height() + 2)

    # ---- medidas ----------------------------------------------------------------------------
    def tamanho(self, cartao: Cartao) -> QSize:
        # A quebra de linha do Qt sempre reserva a barra de rolagem na medida do estilo, com ou sem barra
        # na tela e mesmo que o QSS a deixe mais fina. Outra conta aqui faria sobrar uma coluna vazia.
        barra = self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent, None, self)
        util = max(1, self.width() - 2 * self.frameWidth() - barra - 4)
        if cartao.pacote:
            return QSize(util, _ALTURA_PACOTE)
        largura = util // max(2, util // _LARGURA_MINIMA[self.formato])  # menos de duas colunas seria a lista comum
        linha = self.fontMetrics().height()
        if self.formato == FormatoDeMods.COMPACTA:
            return QSize(largura, linha + 9)
        return QSize(largura, round((largura - 16) * _PROPORCAO_CAPA) + 2 * linha + 24)

    def caixa(self, area: QRect, cartao: Cartao) -> QRect:
        """Onde fica a caixa de marcar dentro da área do item."""
        if self.formato == FormatoDeMods.GRADE and not cartao.pacote:
            return QRect(area.left() + 13, area.top() + 13, _CAIXA, _CAIXA)
        return QRect(area.left() + 9, area.center().y() - _CAIXA // 2, _CAIXA, _CAIXA)

    # ---- mouse e teclado ------------------------------------------------------------------------
    def _na_caixa(self, evento: QMouseEvent) -> str:
        """Chave do item cuja caixa está embaixo do mouse, com uma folga para ser fácil de acertar."""
        ponto = evento.position().toPoint()
        item = self.itemAt(ponto)
        if item is None or evento.button() != Qt.MouseButton.LeftButton:
            return ""
        chave, cartao = item.data(_PAPEL_CARTAO)
        alvo = self.caixa(self.visualItemRect(item), cartao).adjusted(-5, -5, 5, 5)
        return chave if alvo.contains(ponto) else ""

    def mousePressEvent(self, evento: QMouseEvent) -> None:
        chave = self._na_caixa(evento)
        if chave:
            self.setCurrentItem(self._itens[chave])
            self.marcar.emit(chave)
        else:
            super().mousePressEvent(evento)

    def mouseDoubleClickEvent(self, evento: QMouseEvent) -> None:
        """Duplo clique num mod marca ou desmarca, como na lista em detalhes."""
        item = self.itemAt(evento.position().toPoint())
        if item is None or evento.button() != Qt.MouseButton.LeftButton:
            return
        chave, cartao = item.data(_PAPEL_CARTAO)
        if not cartao.pacote or self._na_caixa(evento):
            self.marcar.emit(chave)

    def keyPressEvent(self, evento: QKeyEvent) -> None:
        if evento.key() == Qt.Key.Key_Space and self.currentItem():
            self.marcar.emit(self.chave_em(self.currentItem()))
        else:
            super().keyPressEvent(evento)


class _Delegado(QStyledItemDelegate):
    def __init__(self, vitrine: Vitrine):
        super().__init__(vitrine)
        self._vitrine = vitrine

    def sizeHint(self, _opcao: QStyleOptionViewItem, indice: _Indice) -> QSize:
        return self._vitrine.tamanho(indice.data(_PAPEL_CARTAO)[1])

    def paint(self, pintor: QPainter, opcao: QStyleOptionViewItem, indice: _Indice) -> None:
        cartao: Cartao = indice.data(_PAPEL_CARTAO)[1]
        pintor.save()
        pintor.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        area = QRect(opcao.rect)
        grade = self._vitrine.formato == FormatoDeMods.GRADE and not cartao.pacote
        self._pintar_fundo(pintor, opcao, moldura=grade)
        if cartao.pacote:
            self._pintar_pacote(pintor, opcao, cartao)
        elif grade:
            self._pintar_grade(pintor, opcao, cartao)
        else:
            self._pintar_compacta(pintor, opcao, cartao)
        self._pintar_caixa(pintor, opcao, self._vitrine.caixa(area, cartao), cartao.marcado)
        pintor.restore()

    @staticmethod
    def _pintar_fundo(pintor: QPainter, opcao: QStyleOptionViewItem, *, moldura: bool) -> None:
        escolhido = bool(opcao.state & QStyle.StateFlag.State_Selected)
        sob_o_mouse = bool(opcao.state & QStyle.StateFlag.State_MouseOver)
        if not (moldura or escolhido or sob_o_mouse):
            return
        fundo = tema.DESTAQUE_FUNDO if escolhido else tema.ELEVADO if sob_o_mouse else tema.FUNDO
        borda = tema.DESTAQUE if escolhido else tema.BORDA
        pintor.setPen(QPen(QColor(borda), 1) if moldura else Qt.PenStyle.NoPen)
        pintor.setBrush(QColor(fundo))
        folga = 3.5 if moldura else 1.0
        pintor.drawRoundedRect(QRectF(opcao.rect).adjusted(folga, folga, -folga, -folga), 5, 5)

    def _pintar_caixa(self, pintor: QPainter, opcao: QStyleOptionViewItem, area: QRect, marcado: Qt.CheckState) -> None:
        caixa = QStyleOptionViewItem(opcao)
        caixa.rect = area
        caixa.state &= ~QStyle.StateFlag.State_HasFocus
        caixa.state |= {
            Qt.CheckState.Checked: QStyle.StateFlag.State_On,
            Qt.CheckState.PartiallyChecked: QStyle.StateFlag.State_NoChange,
        }.get(marcado, QStyle.StateFlag.State_Off)
        self._vitrine.style().drawPrimitive(
            QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck, caixa, pintor, self._vitrine
        )

    @staticmethod
    def _escrever(pintor: QPainter, area: QRect, texto: str, cor: str, fonte: QFont) -> None:
        pintor.setFont(fonte)
        pintor.setPen(QColor(cor))
        curto = QFontMetrics(fonte).elidedText(texto, Qt.TextElideMode.ElideRight, area.width())
        pintor.drawText(area, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, curto)

    def _pintar_pacote(self, pintor: QPainter, opcao: QStyleOptionViewItem, cartao: Cartao) -> None:
        fonte = QFont(opcao.font)
        fonte.setBold(True)
        self._escrever(pintor, opcao.rect.adjusted(34, 0, -8, 0), cartao.nome, tema.TEXTO, fonte)

    def _pintar_compacta(self, pintor: QPainter, opcao: QStyleOptionViewItem, cartao: Cartao) -> None:
        area = opcao.rect.adjusted(34, 0, -8, 0)
        if cartao.icone_estado is not None:
            cartao.icone_estado.paint(pintor, QRect(area.right() - 13, area.center().y() - 6, 13, 13))
            area.adjust(0, 0, -20, 0)
        fonte = QFont(opcao.font)
        fonte.setItalic(cartao.pendente)
        self._escrever(pintor, area, cartao.nome, tema.TEXTO, fonte)

    def _pintar_grade(self, pintor: QPainter, opcao: QStyleOptionViewItem, cartao: Cartao) -> None:
        dentro = opcao.rect.adjusted(8, 8, -8, -8)
        capa = QRect(dentro.left(), dentro.top(), dentro.width(), round(dentro.width() * _PROPORCAO_CAPA))
        self._pintar_capa(pintor, opcao, capa, cartao)
        # Fundo escuro atrás da caixa: ela precisa aparecer em cima de qualquer imagem.
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(QColor(0, 0, 0, 150))
        pintor.drawRoundedRect(self._vitrine.caixa(opcao.rect, cartao).adjusted(-4, -4, 4, 4), 4, 4)
        linha = QFontMetrics(opcao.font).height()
        nome = QRect(dentro.left() + 2, capa.bottom() + 4, dentro.width() - 4, linha)
        self._escrever(pintor, nome, cartao.nome, tema.TEXTO, QFont(opcao.font))
        embaixo = nome.translated(0, linha + 1)
        pequena = QFont(opcao.font)
        pequena.setPointSizeF(max(pequena.pointSizeF() * 0.88, 7.0))
        if not cartao.estado:
            self._escrever(pintor, embaixo, cartao.autor, tema.TEXTO_APAGADO, pequena)
            return
        if cartao.icone_estado is not None:
            cartao.icone_estado.paint(pintor, QRect(embaixo.left(), embaixo.center().y() - 6, 13, 13))
            embaixo.adjust(18, 0, 0, 0)
        pequena.setItalic(cartao.pendente)
        self._escrever(pintor, embaixo, cartao.estado, cartao.cor_estado, pequena)

    def _pintar_capa(self, pintor: QPainter, opcao: QStyleOptionViewItem, area: QRect, cartao: Cartao) -> None:
        recorte = QPainterPath()
        recorte.addRoundedRect(QRectF(area), 4, 4)
        pintor.save()
        pintor.setClipPath(recorte, Qt.ClipOperation.IntersectClip)
        imagem = self._vitrine.miniatura(cartao.capa) if cartao.capa else None
        if imagem is not None:
            # Preenche a área toda e corta o que sobra, sem distorcer.
            pedaco = QRectF(imagem.rect())
            alvo = area.size().scaled(imagem.size(), _MANTER)
            origem = QRectF(0, 0, alvo.width(), alvo.height())
            origem.moveCenter(pedaco.center())
            pintor.drawImage(QRectF(area), imagem, origem)
            if origem.width() * origem.height() < _CORTE_ACEITO * pedaco.width() * pedaco.height():
                # Imagem em pé ou quadrada perderia a cabeça do personagem: aparece inteira, e o pedaço
                # ampliado e escurecido fica só de fundo.
                pintor.fillRect(area, QColor(0, 0, 0, 165))
                inteira = QRectF(QPointF(), QSizeF(imagem.size().scaled(area.size(), _MANTER)))
                inteira.moveCenter(QRectF(area).center())
                pintor.drawImage(inteira, imagem, pedaco)
        else:
            pintor.fillRect(area, QColor(tema.ELEVADO))
            self._pintar_iniciais(pintor, opcao, area, iniciais(cartao.nome))
        pintor.restore()

    @staticmethod
    def _pintar_iniciais(pintor: QPainter, opcao: QStyleOptionViewItem, area: QRect, letras: str) -> None:
        """As iniciais entre as chaves da marca, no lugar da capa que não existe."""
        fonte = QFont(opcao.font)
        fonte.setPixelSize(max(1, round(area.height() * 0.4)))
        fonte.setBold(True)
        pintor.setFont(fonte)
        metricas = QFontMetrics(fonte)
        meio = metricas.horizontalAdvance(letras)
        chave = metricas.horizontalAdvance("{") + 2
        x = area.center().x() - (meio + 2 * chave) // 2
        for texto, largura, cor in (
            ("{", chave, tema.BORDA_FORTE),
            (letras, meio, tema.TEXTO_APAGADO),
            ("}", chave, tema.BORDA_FORTE),
        ):
            pintor.setPen(QColor(cor))
            pintor.drawText(QRect(x, area.top(), largura, area.height()), Qt.AlignmentFlag.AlignCenter, texto)
            x += largura
