"""Janela principal: jogos na lateral, cabeçalho do jogo, abas e barra de status com a versão
e, durante tarefas longas (importar vários mods, conferir arquivos, baixar), a barra de progresso."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QByteArray, QFileInfo, QModelIndex, QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QFontMetrics,
    QIcon,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFileIconProvider,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QProgressBar,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import NOME_APP, __version__
from ..aplicacao import ModManager, NovaVersao
from ..dominio import grupos
from ..dominio.erros import ModManagerErro
from ..dominio.modelos import GrupoDeJogos, JogoInstalado
from ..i18n import marcar, t, tn
from ..nucleo import reframework
from . import atalhos, dialogos, tema
from .atualizacao import DialogoAtualizacao
from .cabecalho import Cabecalho
from .executor import Executor
from .paginas.atividade import PaginaAtividade
from .paginas.base import Pagina
from .paginas.configuracoes import PaginaConfiguracoes
from .paginas.diagnostico import PaginaDiagnostico
from .paginas.frameworks import PaginaFrameworks
from .paginas.mods import PaginaMods
from .paginas.perfis import PaginaPerfis
from .paginas.reframework import PaginaREFramework
from .recursos import caminho as caminho_recurso
from .vitrine import iniciais
from .widgets import Selo, abrir_pasta, botao, dica_segura, icone_colorido, icone_estado, nome_loja, rotulo

# Dados de cada linha da lista de jogos: índice em JanelaPrincipal._jogos (None num cabeçalho de
# série) e o nome da loja, desenhado menor embaixo do nome do jogo.
_PAPEL_INDICE = Qt.ItemDataRole.UserRole
_PAPEL_LOJA = Qt.ItemDataRole.UserRole + 1
# Grupo da pessoa a que a linha pertence (no cabeçalho dele e em cada jogo de dentro) e nome da
# série, só no cabeçalho automático: é por eles que o menu da direita sabe o que oferecer.
_PAPEL_GRUPO = Qt.ItemDataRole.UserRole + 2
_PAPEL_SERIE = Qt.ItemDataRole.UserRole + 3
# Linha de aviso de um grupo sem jogo para mostrar: não é jogo nem cabeçalho.
_PAPEL_AVISO = Qt.ItemDataRole.UserRole + 4
_OUTROS_JOGOS = marcar("Outros jogos")
# Situação do grupo -> (texto curto, que precisa caber na lateral, e a dica com a explicação).
_AVISOS_DE_GRUPO = {
    grupos.GRUPO_VAZIO: (
        marcar("Arraste um jogo para cá"),
        marcar("Arraste um jogo da lista para cá, ou clique nele com o botão direito e escolha Pôr no grupo."),
    ),
    grupos.GRUPO_SEM_ENCONTRADOS: (
        marcar("Jogos não encontrados"),
        marcar("Os jogos deste grupo não estão na lista agora. Quando forem encontrados, voltam para cá."),
    ),
}
_ALTURA_CABECALHO, _ALTURA_AVISO, _ALTURA_JOGO = 30, 38, 54
_ALTURA_DIVISORIA = 14  # o cabeçalho de grupo com a lateral recolhida: só um traço
_LARGURA_LATERAL, _LARGURA_RECOLHIDA = 260, 72
_MARGEM_LATERAL, _MARGEM_RECOLHIDA = 14, 5
_LADO_ICONE = 32
_ESTILO_RODAPE = "QPushButton#link { color: %s; font-weight: 600; padding: 0 8px; }"
# A partir de quantos jogos a lista ganha cabeçalhos de série. Com poucos, os cabeçalhos só
# ocupariam espaço; com muitos, eles ajudam a achar o jogo.
AGRUPAR_A_PARTIR_DE = 5


class _DelegadoJogos(QStyledItemDelegate):
    """Nome do jogo em cima e a loja embaixo, menor e mais apagada; cabeçalho de série em versalete.
    Com a lateral recolhida, só o ícone do jogo, e o cabeçalho vira um traço."""

    recolhida = False

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        if index.data(_PAPEL_AVISO):
            altura = _ALTURA_AVISO
        else:
            cabecalho = _ALTURA_DIVISORIA if self.recolhida else _ALTURA_CABECALHO
            altura = cabecalho if index.data(_PAPEL_INDICE) is None else _ALTURA_JOGO
        return QSize(0, altura)  # largura 0: a lista nunca ganha barra de rolagem lateral

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        painter.save()
        r = option.rect
        if index.data(_PAPEL_AVISO):
            self._pintar_aviso(painter, option, "" if self.recolhida else index.data())
            painter.restore()
            return
        if index.data(_PAPEL_INDICE) is None and self.recolhida:
            painter.setPen(QColor(tema.BORDA_FORTE))
            painter.drawLine(r.left() + 12, r.center().y(), r.right() - 12, r.center().y())
            painter.restore()
            return
        if index.data(_PAPEL_INDICE) is None:  # cabeçalho de série
            fonte = QFont(option.font)
            fonte.setPointSizeF(max(fonte.pointSizeF() * 0.82, 7.0))
            fonte.setBold(True)
            fonte.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
            painter.setFont(fonte)
            painter.setPen(QColor(tema.TEXTO_APAGADO))
            texto = r.adjusted(10, 8, -6, 0)
            painter.drawText(texto, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, index.data().upper())
            painter.restore()
            return
        # fundo de seleção e hover pelo próprio estilo (respeita o QSS), sem o texto padrão
        opcao = QStyleOptionViewItem(option)
        self.initStyleOption(opcao, index)
        opcao.text = ""
        opcao.icon = type(opcao.icon)()
        estilo = option.widget.style() if option.widget else None
        if estilo:
            estilo.drawControl(QStyle.ControlElement.CE_ItemViewItem, opcao, painter, option.widget)
        icone = index.data(Qt.ItemDataRole.DecorationRole)
        if self.recolhida:
            area = QRect(0, 0, _LADO_ICONE, _LADO_ICONE)
            area.moveCenter(r.center())
            if icone is not None and not icone.isNull():
                icone.paint(painter, area)
            else:  # sem ícone e sem nome, a linha ficaria em branco
                fonte = QFont(option.font)
                fonte.setBold(True)
                painter.setFont(fonte)
                painter.setPen(QColor(tema.TEXTO))
                painter.drawText(area, Qt.AlignmentFlag.AlignCenter, iniciais(index.data()))
            painter.restore()
            return
        x = r.left() + 10
        if icone is not None and not icone.isNull():
            icone.paint(painter, QRect(x, r.top() + (r.height() - _LADO_ICONE) // 2, _LADO_ICONE, _LADO_ICONE))
            x += 42
        largura = r.right() - x - 6
        fonte = QFont(option.font)
        painter.setFont(fonte)
        painter.setPen(QColor(tema.TEXTO))
        metricas = painter.fontMetrics()
        nome = metricas.elidedText(index.data(), Qt.TextElideMode.ElideRight, largura)
        painter.drawText(
            QRect(x, r.top() + 8, largura, r.height() // 2 - 6),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            nome,
        )
        pequena = QFont(option.font)
        pequena.setPointSizeF(max(pequena.pointSizeF() * 0.88, 7.0))
        painter.setFont(pequena)
        # sobre a cor de seleção, o cinza apagado perderia contraste
        selecionado = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.setPen(QColor(tema.TEXTO_SOBRE_CAPA if selecionado else tema.TEXTO_APAGADO))
        loja = painter.fontMetrics().elidedText(index.data(_PAPEL_LOJA) or "", Qt.TextElideMode.ElideRight, largura)
        painter.drawText(
            QRect(x, r.top() + r.height() // 2, largura, r.height() // 2 - 8),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            loja,
        )
        painter.restore()

    @staticmethod
    def _pintar_aviso(painter: QPainter, option: QStyleOptionViewItem, texto: str) -> None:
        """Caixa tracejada no lugar dos jogos: mostra que o grupo existe e que dá para soltar ali."""
        caixa = QRectF(option.rect).adjusted(8.5, 3.5, -8.5, -4.5)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(tema.BORDA_FORTE), 1, Qt.PenStyle.DashLine))
        painter.drawRoundedRect(caixa, 5, 5)
        fonte = QFont(option.font)
        fonte.setPointSizeF(max(fonte.pointSizeF() * 0.88, 7.0))
        painter.setFont(fonte)
        painter.setPen(QColor(tema.TEXTO_APAGADO))
        dentro = caixa.adjusted(6, 0, -6, 0)
        texto = painter.fontMetrics().elidedText(texto, Qt.TextElideMode.ElideRight, int(dentro.width()))
        painter.drawText(dentro, Qt.AlignmentFlag.AlignCenter, texto)


class _ListaJogos(QListWidget):
    """A lista da lateral. Arrastar um jogo para cima de um grupo põe ele dentro do grupo; soltar
    fora de qualquer grupo tira ele do grupo em que estava. Nada muda de lugar no disco: o que
    muda é só a configuração da lateral (veja dominio/grupos.py)."""

    jogo_solto = Signal(int, str)  # índice do jogo em JanelaPrincipal._jogos, nome do grupo

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.viewport().setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)

    def dropEvent(self, evento: QDropEvent) -> None:
        # A lista não reordena nada sozinha: o soltar só diz "este jogo vai para este grupo".
        arrastados = [i for i in self.selectedItems() if isinstance(i.data(_PAPEL_INDICE), int)]
        if evento.source() is not self or not arrastados:
            evento.ignore()
            return
        alvo = self.itemAt(evento.position().toPoint())
        destino = alvo.data(_PAPEL_GRUPO) if alvo is not None else ""
        evento.acceptProposedAction()
        self.jogo_solto.emit(arrastados[0].data(_PAPEL_INDICE), destino or "")


class JanelaPrincipal(QMainWindow):
    def __init__(self, mm: ModManager):
        super().__init__()
        self.mm = mm
        self.executor = Executor(self)
        self.executor.ocupado.connect(self._ocupado)
        self.executor.progresso.connect(self._progredir)
        self.executor.cancelavel.connect(self._mostrar_cancelar)
        self._descricao_ocupado = ""
        self._ao_liberar: Callable[[], None] | None = None  # atalho que espera a aba Mods carregar
        self._jogos: list[JogoInstalado] = []
        self._nova_versao: NovaVersao | None = None
        self._versao_conferida = False
        self.setWindowTitle(NOME_APP)
        self.setMinimumSize(980, 620)
        self.resize(1240, 780)
        self.setAcceptDrops(True)
        self._montar()
        self._ligar_atalhos()
        self._restaurar_janela()
        self.executor.rodar(
            t("Conferindo instalações interrompidas..."),
            self.mm.recuperar_pendencias,
            self._avisar_recuperacao,
            lambda m: dialogos.erro(self, m),
        )
        self._carregar_jogos(detectar=not self.mm.jogos())
        try:
            self.mm.limpar_atualizacao_baixada()  # instalador da última atualização, se ainda estiver lá
        except OSError:
            pass
        if self.mm.config().verificar_atualizacoes:
            self._checar_atualizacao(automatico=True)

    # ---- montagem -----------------------------------------------------------------------
    def _montar(self) -> None:
        self.mods = PaginaMods(self.mm, self.executor)
        self.config = PaginaConfiguracoes(self.mm, self.executor)
        self.paginas: list[Pagina] = [
            self.mods,
            PaginaPerfis(self.mm, self.executor),
            PaginaREFramework(self.mm, self.executor),
            PaginaFrameworks(self.mm, self.executor),
            PaginaDiagnostico(self.mm, self.executor),
            PaginaAtividade(self.mm, self.executor),
            self.config,
        ]
        self.abas = QTabWidget()
        self.abas.setDocumentMode(True)
        self.abas.tabBar().setDrawBase(False)
        for p in self.paginas:
            self.abas.addTab(p, p.titulo_traduzido())
            p.mensagem.connect(lambda m: self.statusBar().showMessage(m, 8000))
            p.jogo_alterado.connect(self._jogo_alterado)
        self.abas.currentChanged.connect(lambda i: self.paginas[i].atualizar())
        self.mods.procurar_jogos.connect(lambda: self._carregar_jogos(detectar=True))
        self.mods.adicionar_pasta.connect(self._adicionar_pasta)
        self.config.aparencia_mudou.connect(self._aplicar_cores)
        self.config.verificar_atualizacao.connect(lambda: self._checar_atualizacao(automatico=False))
        self.config.desinstalar_app.connect(self._desinstalar_app)

        corpo = QWidget()
        cv = QVBoxLayout(corpo)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(0)
        cv.addWidget(self._cabecalho())
        cv.addWidget(self.abas, 1)

        raiz = QWidget()
        rh = QHBoxLayout(raiz)
        rh.setContentsMargins(0, 0, 0, 0)
        rh.setSpacing(0)
        rh.addWidget(self._barra_lateral())
        rh.addWidget(corpo, 1)
        self.setCentralWidget(raiz)

        self.statusBar().addWidget(self._barra_progresso())  # widget comum: fica à esquerda
        self.versao = botao("v" + __version__, "link")
        self.versao.clicked.connect(self._clicar_versao)
        self.botao_atalhos = botao(t("Atalhos"), "link", "%s (%s)" % (t("Atalhos de teclado"), atalhos.AJUDA))
        self.botao_atalhos.setStyleSheet(_ESTILO_RODAPE % tema.TEXTO_APAGADO)
        self.botao_atalhos.clicked.connect(self._mostrar_atalhos)
        self.statusBar().addPermanentWidget(self.botao_atalhos)
        self.statusBar().addPermanentWidget(self.versao)
        self._pintar_versao(None)

    def _ligar_atalhos(self) -> None:
        """As teclas de ui/atalhos.py. Só o F1 vale durante uma tarefa: nessa hora as abas e a
        lateral ficam desligadas, e o teclado não pode ser um jeito de passar por cima disso."""

        def ligar(teclas: str, acao: Callable[[], None], sempre: bool = False) -> None:
            def executar() -> None:
                if sempre or self.abas.isEnabled():
                    acao()

            QShortcut(QKeySequence(teclas), self, executar)

        ligar(atalhos.AJUDA, self._mostrar_atalhos, sempre=True)
        ligar(atalhos.LATERAL, self._alternar_lateral)
        ligar(atalhos.PROCURAR, lambda: self._carregar_jogos(detectar=True))
        ligar(atalhos.BUSCA, lambda: self._na_aba_mods(self.mods.focar_busca))
        ligar(atalhos.IMPORTAR, lambda: self._na_aba_mods(self.mods.escolher_zip))
        # O Enter do teclado numérico é outra tecla para o Qt.
        for teclas in (atalhos.PREVIA, "Ctrl+Return"):
            ligar(teclas, lambda: self._na_aba_mods(self.mods.revisar_pendentes))
        for n in range(atalhos.MAXIMO_DE_ABAS):
            ligar("Ctrl+%d" % (n + 1), lambda n=n: self._ir_para_aba(n))

    def _mostrar_atalhos(self) -> None:
        atalhos.DialogoAtalhos(self).exec()

    def _na_aba_mods(self, acao: Callable[[], None]) -> None:
        if self._jogo_atual() is None:
            return
        self.abas.setCurrentWidget(self.mods)
        if self.abas.isEnabled():
            acao()
        else:  # vindo de outra aba, os mods são relidos, e campo desligado não recebe o foco
            self._ao_liberar = acao

    def _ir_para_aba(self, posicao: int) -> None:
        """A aba na posição em que a pessoa a vê: as que não valem para o jogo aberto não contam."""
        visiveis = [i for i in range(self.abas.count()) if self.abas.isTabVisible(i)]
        if posicao < len(visiveis):
            self.abas.setCurrentIndex(visiveis[posicao])

    def _barra_progresso(self) -> QWidget:
        """Rodapé, à esquerda: nome do item atual + barra, como a cópia de arquivos do Windows.
        Fica escondida fora de tarefas com progresso."""
        caixa = QWidget()
        caixa.setObjectName("progressoRodape")
        h = QHBoxLayout(caixa)
        h.setContentsMargins(8, 0, 8, 0)
        h.setSpacing(8)
        self.progresso_texto = QLabel()
        self.progresso_texto.setTextFormat(Qt.TextFormat.PlainText)  # nome de arquivo de terceiros: nunca HTML
        self.progresso_texto.setFixedWidth(320)
        self.progresso_barra = QProgressBar()
        self.progresso_barra.setTextVisible(False)
        self.progresso_barra.setFixedWidth(180)
        self.progresso_barra.setAccessibleName(t("Progresso"))
        self.cancelar = botao(t("Cancelar"), "link", dica=t("Para a importação sem deixar nada pela metade"))
        self.cancelar.clicked.connect(self._cancelar)
        self.cancelar.hide()
        h.addWidget(self.progresso_texto)
        h.addWidget(self.progresso_barra)
        h.addWidget(self.cancelar)
        caixa.hide()
        self._progresso = caixa
        return caixa

    def _mostrar_cancelar(self, pode: bool) -> None:
        self.cancelar.setVisible(pode)
        self.cancelar.setEnabled(pode)
        self.cancelar.setText(t("Cancelar"))
        if pode and not self._progresso.isVisible():
            self.statusBar().clearMessage()
            self._progresso.show()

    def _cancelar(self) -> None:
        self.executor.cancelar()
        self.cancelar.show()
        self.cancelar.setEnabled(False)
        self.cancelar.setText(t("Cancelando..."))  # o pacote atual ainda está sendo limpo

    def _progredir(self, feito: int, total: int, texto: str) -> None:
        if total <= 0:
            self.progresso_barra.setRange(0, 0)  # total desconhecido: barra "andando"
        else:
            self.progresso_barra.setRange(0, 1000)  # em milésimos: total em bytes não estoura o int do Qt
            self.progresso_barra.setValue(min(feito, total) * 1000 // total)
        texto = texto or self._descricao_ocupado
        # Reticências no meio: o começo e a extensão do nome são o que distingue um mod do outro.
        self.progresso_texto.setText(
            QFontMetrics(self.progresso_texto.font()).elidedText(
                texto, Qt.TextElideMode.ElideMiddle, self.progresso_texto.width()
            )
        )
        self.progresso_texto.setToolTip(dica_segura(texto))
        self.progresso_barra.setAccessibleDescription(texto)
        if not self._progresso.isVisible():
            self.statusBar().clearMessage()  # mensagem temporária esconde os widgets comuns do rodapé
            self._progresso.show()

    def _barra_lateral(self) -> QFrame:
        barra = QFrame()
        self.barra_lateral = barra
        barra.setObjectName("barraLateral")
        self.lista_jogos = _ListaJogos()
        self.lista_jogos.jogo_solto.connect(self._soltar_no_grupo)
        self.lista_jogos.setObjectName("listaJogos")
        self.lista_jogos.setIconSize(QSize(_LADO_ICONE, _LADO_ICONE))
        self._delegado_jogos = _DelegadoJogos(self.lista_jogos)
        self.lista_jogos.setItemDelegate(self._delegado_jogos)
        self.lista_jogos.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # nome longo: reticências
        self.lista_jogos.currentItemChanged.connect(lambda atual, _anterior: self._selecionar_jogo(self._indice(atual)))
        self.lista_jogos.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lista_jogos.customContextMenuRequested.connect(self._menu_jogo)
        detectar = botao(
            t("Procurar jogos"), dica=t("Procura jogos suportados na Steam, no Game Pass, na Epic e no GOG.")
        )
        detectar.clicked.connect(lambda: self._carregar_jogos(detectar=True))
        adicionar = botao(t("Adicionar pasta..."), dica=t("Para jogos em outra pasta ou de outra loja."))
        adicionar.clicked.connect(self._adicionar_pasta)
        v = QVBoxLayout(barra)
        v.setSpacing(8)
        marca = QHBoxLayout()
        icone = rotulo("")
        icone.setAlignment(Qt.AlignmentFlag.AlignCenter)
        arquivo_icone = caminho_recurso("marca.png")  # só o símbolo: a barra lateral já é escura
        if arquivo_icone.exists():
            icone.setPixmap(
                QPixmap(str(arquivo_icone)).scaled(
                    40, 40, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
            )
        nomes = QVBoxLayout()
        nomes.setSpacing(0)
        nome_app, sub_app = rotulo("BESTA FERA", "marca"), rotulo("MOD MANAGER", "marcaSub")
        nomes.addWidget(nome_app)
        nomes.addWidget(sub_app)
        marca.addWidget(icone)
        marca.addLayout(nomes, 1)
        v.addLayout(marca)
        self._linha_da_marca = marca
        v.addSpacing(14)
        titulo_lista = QHBoxLayout()
        titulo_lista.setContentsMargins(0, 0, 0, 0)
        titulo_lista.setSpacing(6)
        titulo_jogos = rotulo(t("JOGOS"), "rotuloLateral")
        titulo_lista.addWidget(titulo_jogos, 1)
        # Sem este botão, criar grupo só existiria no menu da direita, e ninguém adivinha isso.
        self.novo_grupo = botao("", "novoGrupo", t("Criar um grupo de jogos"))
        # O "+" é desenho, e não a letra: o glifo da fonte do sistema não fica no centro do botão.
        self.novo_grupo.setIcon(icone_colorido("mais.svg", tema.TEXTO, 11))
        self.novo_grupo.setIconSize(QSize(11, 11))
        self.novo_grupo.setAccessibleName(t("Criar um grupo de jogos"))
        self.novo_grupo.setFixedSize(24, 22)
        self.novo_grupo.clicked.connect(lambda: self._novo_grupo(None))
        titulo_lista.addWidget(self.novo_grupo)
        self.recolher = botao("", "novoGrupo")
        self.recolher.setIconSize(QSize(11, 11))
        self.recolher.setFixedSize(24, 22)
        self.recolher.clicked.connect(lambda: self._alternar_lateral())
        titulo_lista.addWidget(self.recolher)
        v.addLayout(titulo_lista)
        v.addWidget(self.lista_jogos, 1)
        v.addWidget(detectar)
        v.addWidget(adicionar)
        self._so_na_lateral_aberta = (nome_app, sub_app, titulo_jogos, self.novo_grupo, detectar, adicionar)
        self._desenhar_lateral(self.mm.config().lateral_recolhida)
        return barra

    def _alternar_lateral(self) -> None:
        config = self.mm.config()
        config.lateral_recolhida = not config.lateral_recolhida
        self.mm.salvar_config(config)
        self._desenhar_lateral(config.lateral_recolhida)

    def _desenhar_lateral(self, recolhida: bool) -> None:
        """Aberta, ou recolhida só com os ícones. A lista é a mesma: seleção, grupos, arrastar e o
        menu da direita valem nas duas formas."""
        for w in self._so_na_lateral_aberta:
            w.setVisible(not recolhida)
        self._linha_da_marca.setSpacing(0 if recolhida else 10)  # sem o nome, o símbolo fica no meio
        self._linha_da_marca.setStretch(0, int(recolhida))
        self._linha_da_marca.setStretch(1, int(not recolhida))
        margem = _MARGEM_RECOLHIDA if recolhida else _MARGEM_LATERAL
        self.barra_lateral.layout().setContentsMargins(margem, 18, margem, 14)
        self.barra_lateral.setFixedWidth(_LARGURA_RECOLHIDA if recolhida else _LARGURA_LATERAL)
        texto = t("Abrir a barra lateral") if recolhida else t("Recolher a barra lateral")
        self.recolher.setIcon(icone_colorido("abrir_lateral.svg" if recolhida else "recolher.svg", tema.TEXTO, 11))
        self.recolher.setToolTip(dica_segura("%s (%s)" % (texto, atalhos.LATERAL)))
        self.recolher.setAccessibleName(texto)
        self._delegado_jogos.recolhida = recolhida
        self.lista_jogos.scheduleDelayedItemsLayout()  # as alturas das linhas mudaram
        atual = self.lista_jogos.currentItem()
        if atual is not None:
            self.lista_jogos.scrollToItem(atual)

    def _cabecalho(self) -> QFrame:
        cab = self.cabecalho = Cabecalho()
        self.titulo = rotulo(t("Nenhum jogo selecionado"), "titulo")
        self.subtitulo = rotulo("", "fraco")
        self.selo_rf = Selo()
        self.selo_rf.setCursor(Qt.CursorShape.PointingHandCursor)
        self.selo_rf.mousePressEvent = lambda _e: self.abas.setCurrentWidget(self.paginas[2])
        textos = QVBoxLayout()
        textos.setSpacing(2)
        topo = QHBoxLayout()
        topo.setSpacing(10)
        topo.addWidget(self.titulo)
        topo.addWidget(self.selo_rf, 0, Qt.AlignmentFlag.AlignVCenter)
        topo.addStretch(1)
        textos.addStretch(1)
        textos.addLayout(topo)
        textos.addWidget(self.subtitulo)
        textos.addStretch(1)
        self.abrir_pasta = botao(t("Abrir pasta do jogo"))
        self.abrir_pasta.clicked.connect(lambda: self._jogo_atual() and abrir_pasta(self._jogo_atual().pasta))
        self.jogar = botao(t("Jogar"), "primario")
        self.jogar.setMinimumWidth(130)
        self.jogar.clicked.connect(self._jogar)
        h = QHBoxLayout(cab)
        h.setContentsMargins(22, 16, 22, 16)
        h.addLayout(textos, 1)
        h.addWidget(self.abrir_pasta)
        h.addWidget(self.jogar)
        return cab

    # ---- jogos ---------------------------------------------------------------------------
    def _carregar_jogos(self, detectar: bool) -> None:
        if detectar:
            self.executor.rodar(
                t("Procurando jogos..."),
                self.mm.detectar_jogos,
                lambda jogos: self._mostrar_jogos(jogos, avisar=True),
                lambda m: dialogos.erro(self, m),
            )
        else:
            self._mostrar_jogos(self.mm.jogos())

    def _mostrar_jogos(self, jogos: list[JogoInstalado], avisar: bool = False, selecionar: str = "") -> None:
        anterior = self._jogo_atual()
        alvo = selecionar or (anterior.chave if anterior else self.mm.config().ultimo_jogo)
        config = self.mm.config()
        linhas = grupos.montar(jogos, config.grupos_de_jogos, config.series_ocultas, AGRUPAR_A_PARTIR_DE)
        self._jogos = [linha.jogo for linha in linhas if linha.jogo is not None]
        self.lista_jogos.blockSignals(True)
        self.lista_jogos.clear()
        icones = QFileIconProvider()
        item_alvo: QListWidgetItem | None = None
        i = -1
        for linha in linhas:
            if linha.aviso:
                self.lista_jogos.addItem(self._item_aviso(linha))
                continue
            if linha.cabecalho:
                cabecalho = QListWidgetItem(linha.grupo or linha.serie or t(_OUTROS_JOGOS))
                cabecalho.setFlags(Qt.ItemFlag.NoItemFlags)  # não seleciona nem recebe foco
                cabecalho.setData(_PAPEL_INDICE, None)
                cabecalho.setData(_PAPEL_GRUPO, linha.grupo)
                cabecalho.setData(_PAPEL_SERIE, linha.serie)
                cabecalho.setToolTip(dica_segura(cabecalho.text()))  # recolhida, é onde o nome aparece
                self.lista_jogos.addItem(cabecalho)
                continue
            j = linha.jogo
            i += 1
            item = QListWidgetItem(j.definicao.nome)
            item.setData(_PAPEL_INDICE, i)
            item.setData(_PAPEL_GRUPO, linha.grupo)
            item.setData(_PAPEL_LOJA, nome_loja(j.loja))
            nome_e_loja = "%s, %s" % (j.definicao.nome, nome_loja(j.loja))
            item.setData(Qt.ItemDataRole.AccessibleTextRole, nome_e_loja)
            exe = j.executavel
            if exe.exists():
                item.setIcon(icones.icon(QFileInfo(str(exe))))
            item.setToolTip(dica_segura("%s\n%s" % (nome_e_loja, j.pasta)))
            self.lista_jogos.addItem(item)
            if item_alvo is None or j.chave == alvo:  # o jogo de antes, ou o primeiro da lista
                item_alvo = item
        jogos = self._jogos
        self.lista_jogos.blockSignals(False)
        if item_alvo is not None:
            self.lista_jogos.setCurrentItem(item_alvo)
            self._selecionar_jogo(self._indice(item_alvo))
        else:
            self._selecionar_jogo(-1)
        if avisar:
            self.statusBar().showMessage(
                tn("{n} jogo encontrado.", "{n} jogos encontrados.", len(jogos), n=len(jogos))
                if jogos
                else t("Nenhum jogo encontrado. Use 'Adicionar pasta...'."),
                8000,
            )

    @staticmethod
    def _item_aviso(linha: grupos.Linha) -> QListWidgetItem:
        """A linha que ocupa um grupo sem jogos. Leva o nome do grupo, então soltar um jogo em cima
        dela, ou abrir o menu da direita, vale para o grupo."""
        texto, dica = _AVISOS_DE_GRUPO[linha.aviso]
        item = QListWidgetItem(t(texto))
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        item.setData(_PAPEL_INDICE, None)
        item.setData(_PAPEL_GRUPO, linha.grupo)
        item.setData(_PAPEL_AVISO, True)
        item.setToolTip(t(dica))
        return item

    def _adicionar_pasta(self) -> None:
        caminho = QFileDialog.getExistingDirectory(
            self, t("Pasta do jogo (no Game Pass, a pasta do jogo ou a Content)")
        )
        if caminho:
            self.executor.rodar(
                t("Adicionando jogo..."),
                lambda: self.mm.adicionar_jogo(Path(caminho)),
                lambda jogo: self._mostrar_jogos(self.mm.jogos(), selecionar=jogo.chave),
                lambda m: dialogos.erro(self, m),
            )

    @staticmethod
    def _indice(item: QListWidgetItem | None) -> int:
        """Índice do jogo em self._jogos (-1 para nenhum item ou cabeçalho de série)."""
        indice = item.data(_PAPEL_INDICE) if item is not None else None
        return indice if isinstance(indice, int) else -1

    def _jogo_atual(self) -> JogoInstalado | None:
        linha = self._indice(self.lista_jogos.currentItem())
        return self._jogos[linha] if 0 <= linha < len(self._jogos) else None

    def _selecionar_jogo(self, linha: int) -> None:
        jogo = self._jogos[linha] if 0 <= linha < len(self._jogos) else None
        self._aplicar_cores()
        self.cabecalho.definir_jogo(jogo.definicao.id if jogo else "")
        self.titulo.setText(
            jogo.definicao.nome
            if jogo
            else (t("Nenhum jogo selecionado") if self._jogos else t("Nenhum jogo encontrado"))
        )
        self.subtitulo.setText(
            "%s  ·  %s" % (nome_loja(jogo.loja), jogo.pasta)
            if jogo
            else t("Clique em Procurar jogos ou em Adicionar pasta.")
        )
        for w in (self.jogar, self.abrir_pasta):
            w.setEnabled(jogo is not None)
        for i, p in enumerate(self.paginas):
            p.definir_jogo(jogo)
            self.abas.setTabVisible(i, p.aplica_a(jogo))
        self._pintar_selo_rf(jogo)
        if jogo:
            config = self.mm.config()
            config.ultimo_jogo = jogo.chave
            self.mm.salvar_config(config)
        self.paginas[self.abas.currentIndex()].atualizar()

    def _aplicar_cores(self) -> None:
        """Tema e cor de destaque das Configurações, com a cor do jogo aberto quando é o caso."""
        jogo, config = self._jogo_atual(), self.mm.config()
        if not tema.definir(config.tema, config.cor_destaque, jogo.definicao.id if jogo else ""):
            return  # jogo com a mesma cor: reaplicar o QSS à toa redesenharia a janela inteira
        # Na janela, e não no QApplication: chega igual aos diálogos (são filhos dela) e é umas quatro
        # vezes mais rápido, o que se nota ao passar de um jogo para o outro.
        self.setStyleSheet(tema.qss())
        self.mods.repintar()
        self._pintar_versao(self._nova_versao, self._versao_conferida)

    def _pintar_selo_rf(self, jogo: JogoInstalado | None) -> None:
        situacao = self.mm.reframework_situacao(jogo) if jogo and jogo.definicao.usa_reframework else ""
        if not situacao:
            self.selo_rf.definir("")
        elif situacao != reframework.AUSENTE:
            self.selo_rf.definir("REFramework", "ok" if situacao == reframework.CONFERIDO else "aviso")
            self.selo_rf.setToolTip(t("REFramework instalado. Clique para ver detalhes."))
        else:
            self.selo_rf.definir(t("sem REFramework"), "neutro")
            self.selo_rf.setToolTip(t("Mods de script precisam do REFramework. Clique para instalar."))

    def _jogo_alterado(self) -> None:
        self._pintar_selo_rf(self._jogo_atual())
        atual = self.paginas[self.abas.currentIndex()]
        if atual is not self.mods:
            self.mods.atualizar()
        atual.atualizar()

    def _menu_jogo(self, pos: QPoint) -> None:
        menu = self._montar_menu_jogo(self.lista_jogos.itemAt(pos))
        menu.exec(self.lista_jogos.viewport().mapToGlobal(pos))

    def _montar_menu_jogo(self, item: QListWidgetItem | None) -> QMenu:
        """O menu da direita da lateral: muda conforme a linha (jogo, grupo da pessoa, grupo
        automático ou o vazio embaixo da lista). Separado do `exec` para o teste poder lê-lo."""
        indice = self._indice(item)
        config = self.mm.config()
        menu = QMenu(self)
        if item is not None and 0 <= indice < len(self._jogos):
            jogo = self._jogos[indice]
            menu.addAction(t("Abrir pasta do jogo"), lambda: abrir_pasta(jogo.pasta))
            menu.addAction(t("Tirar da lista..."), lambda: self._tirar_da_lista(jogo))
            menu.addSeparator()
            atual = item.data(_PAPEL_GRUPO) or ""
            submenu = menu.addMenu(t("Pôr no grupo"))
            for g in config.grupos_de_jogos:
                rotulo_do_menu = g.nome.replace("&", "&&")  # um "&" sozinho viraria tecla de atalho e sumiria
                acao = submenu.addAction(rotulo_do_menu, lambda _=False, n=g.nome: self._mover_para_grupo(jogo, n))
                acao.setCheckable(True)
                acao.setChecked(g.nome == atual)
            if config.grupos_de_jogos:
                submenu.addSeparator()
            submenu.addAction(t("Novo grupo..."), lambda: self._novo_grupo(jogo))
            if atual:
                menu.addAction(t("Tirar do grupo"), lambda: self._mover_para_grupo(jogo, ""))
        elif item is not None and item.data(_PAPEL_GRUPO):
            nome = item.data(_PAPEL_GRUPO)
            menu.addAction(t("Renomear grupo..."), lambda: self._renomear_grupo(nome))
            menu.addAction(t("Apagar grupo"), lambda: self._apagar_grupo(nome))
        elif item is not None and item.data(_PAPEL_SERIE):
            nome = item.data(_PAPEL_SERIE)
            menu.addAction(t("Apagar este grupo da lista"), lambda: self._apagar_serie(nome))
        else:
            menu.addAction(t("Novo grupo..."), lambda: self._novo_grupo(None))
        if config.series_ocultas:
            menu.addSeparator()
            menu.addAction(t("Trazer de volta os grupos automáticos"), self._voltar_series)
        return menu

    # ---- grupos da lateral ---------------------------------------------------------------
    def _salvar_grupos(self, novos: tuple[GrupoDeJogos, ...]) -> None:
        """Grava os grupos e redesenha a lateral. Nada de jogo nem de mod é tocado."""
        config = self.mm.config()
        if novos == config.grupos_de_jogos:
            return
        config.grupos_de_jogos = novos
        self.mm.salvar_config(config)
        self._mostrar_jogos(self.mm.jogos())

    def _novo_grupo(self, jogo: JogoInstalado | None) -> None:
        nome = dialogos.pedir_texto(self, t("Novo grupo"), t("Nome do grupo:"))
        if not nome:
            return
        atuais = self.mm.config().grupos_de_jogos
        novos = grupos.criar(atuais, nome)
        if novos == atuais:
            dialogos.erro(self, t("Já existe um grupo com esse nome."))
            return
        if jogo is not None:
            novos = grupos.mover(novos, jogo.chave, grupos.nome_limpo(nome))
        self._salvar_grupos(novos)
        self._mostrar_grupo(grupos.nome_limpo(nome))

    def _mostrar_grupo(self, nome: str) -> None:
        """Rola a lateral até o grupo: com a lista cheia, um grupo novo nasceria fora da vista."""
        linhas = [self.lista_jogos.item(i) for i in range(self.lista_jogos.count())]
        do_grupo = [item for item in linhas if item.data(_PAPEL_GRUPO) == nome]
        if do_grupo:
            self.lista_jogos.scrollToItem(do_grupo[-1])
            self.lista_jogos.scrollToItem(do_grupo[0])

    def _renomear_grupo(self, nome: str) -> None:
        novo = dialogos.pedir_texto(self, t("Renomear grupo"), t("Nome do grupo:"), nome)
        if not novo or grupos.nome_limpo(novo) == nome:
            return
        atuais = self.mm.config().grupos_de_jogos
        novos = grupos.renomear(atuais, nome, novo)
        if novos == atuais:
            dialogos.erro(self, t("Já existe um grupo com esse nome."))
            return
        self._salvar_grupos(novos)

    def _apagar_grupo(self, nome: str) -> None:
        if dialogos.confirmar(
            self,
            t("Apagar o grupo {grupo}? Os jogos dele continuam na lista.", grupo=nome),
            sim=t("Apagar grupo"),
        ):
            self._salvar_grupos(grupos.apagar(self.mm.config().grupos_de_jogos, nome))

    def _mover_para_grupo(self, jogo: JogoInstalado, destino: str) -> None:
        self._salvar_grupos(grupos.mover(self.mm.config().grupos_de_jogos, jogo.chave, destino))

    def _soltar_no_grupo(self, indice: int, destino: str) -> None:
        if 0 <= indice < len(self._jogos):
            self._mover_para_grupo(self._jogos[indice], destino)

    def _apagar_serie(self, nome: str) -> None:
        """Tira da lateral um grupo que o app sugere (a série): os jogos dele passam a aparecer em
        "Outros jogos". Dá para trazer de volta pelo mesmo menu."""
        config = self.mm.config()
        if nome in config.series_ocultas:
            return
        config.series_ocultas = (*config.series_ocultas, nome)
        self.mm.salvar_config(config)
        self._mostrar_jogos(self.mm.jogos())

    def _voltar_series(self) -> None:
        config = self.mm.config()
        config.series_ocultas = ()
        self.mm.salvar_config(config)
        self._mostrar_jogos(self.mm.jogos())

    def _tirar_da_lista(self, jogo: JogoInstalado) -> None:
        if dialogos.confirmar(
            self,
            t(
                "Tirar {jogo} da lista? O jogo não é alterado; 'Procurar jogos' acha ele de novo.",
                jogo=jogo.definicao.nome,
            ),
            sim=t("Tirar da lista"),
        ):
            try:
                self.mm.remover_jogo_da_lista(jogo)
            except ModManagerErro as e:
                dialogos.erro(self, str(e))
                return
            self._mostrar_jogos(self.mm.jogos())

    def _jogar(self) -> None:
        jogo = self._jogo_atual()
        if not jogo:
            return
        try:
            self.mm.lancar(jogo)
            self.statusBar().showMessage(t("Abrindo {jogo}...", jogo=jogo.definicao.nome), 5000)
        except (ModManagerErro, OSError) as e:  # abrir depende do Windows e do launcher: vira aviso
            dialogos.erro(self, str(e))
            return
        ao_jogar = self.mm.config().ao_jogar
        if ao_jogar == "minimizar":
            self.showMinimized()
        elif ao_jogar == "fechar" and not self.executor.trabalhando:
            self.close()

    def _avisar_recuperacao(self, feitos: list[str]) -> None:
        if feitos:
            dialogos.info(self, "\n".join(feitos), t("Recuperação"))

    # ---- versão ----------------------------------------------------------------------------
    def _checar_atualizacao(self, automatico: bool) -> None:
        def ok(nova: NovaVersao | None) -> None:
            self._pintar_versao(nova, conferido=True)
            if automatico:
                return
            if nova:
                self._mostrar_atualizacao(nova)
            else:
                dialogos.info(self, t("Você está na versão mais recente."))

        def falha(msg: str) -> None:
            if not automatico:
                dialogos.erro(self, msg)

        self.executor.rodar_sem_bloquear(self.mm.verificar_atualizacao, ok, falha)

    def _pintar_versao(self, nova: NovaVersao | None, conferido: bool = False) -> None:
        self._nova_versao, self._versao_conferida = nova, conferido
        self.versao.setIcon(icone_estado("aviso") if nova else QIcon())
        if nova:
            cor, dica = (
                tema.ERRO,
                t(
                    "Desatualizado: a versão {v} está disponível. Clique para ver as novidades e atualizar.",
                    v=nova.versao,
                ),
            )
        elif conferido:
            cor, dica = tema.OK, t("Você está na versão mais recente.")
        else:
            cor, dica = tema.TEXTO_APAGADO, t("Versão instalada. Clique para verificar se há uma nova.")
        self.versao.setStyleSheet(_ESTILO_RODAPE % cor)
        self.versao.setToolTip(dica_segura(dica))

    def _clicar_versao(self) -> None:
        if self._nova_versao:
            self._mostrar_atualizacao(self._nova_versao)
        else:
            self._checar_atualizacao(automatico=False)

    def _mostrar_atualizacao(self, nova: NovaVersao) -> None:
        dialogo = DialogoAtualizacao(self.mm, self.executor, nova, self)
        if not dialogo.exec() or dialogo.instalador is None:
            return
        try:
            self.mm.abrir_instalador(nova, dialogo.instalador)
        except ModManagerErro as e:
            dialogos.erro(self, str(e))
            return
        self.close()  # o instalador espera o app fechar e abre a versão nova no fim

    # ---- desinstalar o próprio app -------------------------------------------------------------
    def _desinstalar_app(self) -> None:
        if self.executor.trabalhando:
            dialogos.info(self, t("Espere a operação em andamento terminar para desinstalar."))
            return
        if not dialogos.confirmar(
            self,
            t(
                "O Mod Manager vai fechar e abrir o desinstalador do Windows. Lá você escolhe se devolve os "
                "jogos ao original ou mantém os mods instalados. Continuar?"
            ),
            t("Desinstalar o BestaFera Mod Manager"),
            sim=t("Desinstalar"),
        ):
            return
        try:
            self.mm.abrir_desinstalador()
        except ModManagerErro as e:
            dialogos.erro(self, str(e))
            return
        self.close()

    # ---- estado ocupado, janela e arrastar ---------------------------------------------------
    def _ocupado(self, ocupado: bool, descricao: str) -> None:
        for w in (self.abas, self.barra_lateral, self.jogar, self.abrir_pasta):
            w.setEnabled(not ocupado)
        if not ocupado:
            jogo = self._jogo_atual()
            for w in (self.jogar, self.abrir_pasta):
                w.setEnabled(jogo is not None)
        self.setCursor(Qt.CursorShape.BusyCursor if ocupado else Qt.CursorShape.ArrowCursor)
        if ocupado:
            self._descricao_ocupado = descricao
            if not self._progresso.isVisible():
                self.statusBar().showMessage(descricao)
        else:
            self._descricao_ocupado = ""
            self._progresso.hide()
            self.cancelar.hide()
            self.progresso_barra.reset()
            self.statusBar().clearMessage()
            acao, self._ao_liberar = self._ao_liberar, None
            if acao:
                acao()

    def _restaurar_janela(self) -> None:
        geometria = self.mm.config().geometria
        if geometria:
            self.restoreGeometry(QByteArray.fromHex(geometria.encode("ascii", errors="ignore")))

    def closeEvent(self, evento: QCloseEvent) -> None:
        if self.executor.trabalhando:  # fechar no meio de uma instalação: o diário desfaria, mas é melhor esperar
            evento.ignore()
            self.statusBar().showMessage(t("Espere a operação em andamento terminar para fechar."), 6000)
            return
        config = self.mm.config()
        config.geometria = bytes(self.saveGeometry().toHex()).decode("ascii")
        self.mm.salvar_config(config)
        super().closeEvent(evento)

    def dragEnterEvent(self, evento: QDragEnterEvent) -> None:
        if evento.mimeData().hasUrls() and self._jogo_atual():
            evento.acceptProposedAction()

    def dropEvent(self, evento: QDropEvent) -> None:
        self.abas.setCurrentWidget(self.mods)
        self.mods.dropEvent(evento)
