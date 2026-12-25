"""Aba Mods: biblioteca de pacotes, separada por categoria.

Dois jeitos de mudar o jogo:
- um mod por vez: "Instalar..." abre a prévia daquele mod; "Desinstalar" tira na hora, depois de
  uma confirmação (só remove o que o Mod Manager pôs e devolve os originais do backup);
- vários de uma vez: marcar e desmarcar (caixa ou duplo clique) só agenda, e "Revisar e aplicar"
  mostra a prévia de tudo antes de mexer no jogo."""

from __future__ import annotations

import threading
from collections import Counter
from collections.abc import Callable
from enum import IntEnum
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QActionGroup, QBrush, QColor, QDragEnterEvent, QDropEvent, QIcon, QResizeEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...aplicacao import (
    AnaliseAddon,
    Categoria,
    ModManager,
    Plano,
    ResultadoImportacao,
    ResultadoLote,
    SituacaoAddon,
    Volta,
)
from ...dominio.modelos import FormatoDeMods, JogoInstalado
from ...i18n import marcar, t, tn
from ...nucleo.categorias import NOMES as NOMES_CATEGORIA
from .. import dialogos, tema
from ..executor import Executor
from ..vitrine import Cartao, Vitrine
from ..widgets import (
    EstadoVazio,
    FilaQueEmpilha,
    ImagemAjustavel,
    Selo,
    abrir_link,
    abrir_pasta,
    botao,
    dica_segura,
    icone_colorido,
    icone_estado,
    ler_capa,
    quando_legivel,
    rotulo,
    tamanho_legivel,
)
from .base import Pagina

_PAPEL_CHAVE = Qt.ItemDataRole.UserRole
_PAPEL_PACOTE = Qt.ItemDataRole.UserRole + 1
_COL_NOME, _COL_VERSAO, _COL_AUTOR, _COL_ESTADO = range(4)
# Abaixo desta largura, categorias, lista e detalhes não cabem juntos: a coluna do autor (que também está
# nos detalhes) sai e as duas primeiras partes ficam mais estreitas, em vez de uma cobrir a outra.
_LARGURA_FOLGADA = 840
_CATEGORIAS_FOLGADA, _CATEGORIAS_ESTREITA = 170, 140
_LISTA_FOLGADA, _LISTA_ESTREITA = 380, 310
_SEM_LIMITE = 16777215  # QWIDGETSIZE_MAX, que o PySide6 não expõe
_NOMES_FORMATO = {
    FormatoDeMods.GRADE: marcar("Grade com capas"),
    FormatoDeMods.DETALHES: marcar("Detalhes"),
    FormatoDeMods.COMPACTA: marcar("Lista compacta"),
}


FILTRO_TODOS, FILTRO_INSTALADOS, FILTRO_NAO_INSTALADOS, FILTRO_ATUALIZACAO, FILTRO_PENDENTES = range(5)


class _Aperto(IntEnum):
    """Etapas para a barra do topo caber na largura; cada uma inclui as anteriores."""

    NENHUM = 0
    EXIBIR_SO_ICONE = 1  # a busca e o filtro encolhem junto
    BAIXAR_SO_ICONE = 2
    ATUALIZAR_SO_NUMERO = 3
    BAIXAR_NO_MENU = 4


class PaginaMods(Pagina):
    titulo = marcar("Mods")
    # botões da tela "Nenhum jogo encontrado"; quem procura e adiciona jogo é a janela
    procurar_jogos = Signal()
    adicionar_pasta = Signal()

    def __init__(self, mm: ModManager, executor: Executor, parent: QWidget | None = None):
        super().__init__(mm, executor, parent)
        self.setAcceptDrops(True)
        self._situacoes: dict[str, SituacaoAddon] = {}
        self._desejado: dict[str, bool] = {}  # chave -> instalado? (só o que difere do jogo)
        self._atualizar_chaves: set[str] = set()
        self._analises: dict[str, AnaliseAddon] = {}
        self._categoria: Categoria | None = None  # None = todas
        self._com_atualizacao = 0  # quantos mods têm versão nova
        self._itens: dict[str, QTreeWidgetItem] = {}  # chave do mod ou do pacote -> linha da árvore
        self._icones: dict[str, QIcon] = {}
        self._acerto_das_colunas = QTimer(self)
        self._acerto_das_colunas.setSingleShot(True)
        self._acerto_das_colunas.setInterval(0)
        self._acerto_das_colunas.timeout.connect(self._acertar_colunas)
        self._montar()

    # ---- montagem ------------------------------------------------------------------
    def _montar(self) -> None:
        importar = botao(t("Importar mod"), "primario")
        menu = QMenu(importar)
        menu.addAction(t("Arquivos .zip..."), self._importar_zip)
        menu.addAction(t("Pasta..."), self._importar_pasta)
        importar.setMenu(menu)
        importar.setToolTip(t("Dica: arraste um ou vários .zip para esta janela"))
        self.busca = QLineEdit()
        self.busca.setPlaceholderText(t("Buscar por nome ou autor"))
        self.busca.setClearButtonEnabled(True)
        self.busca.setMinimumWidth(140)
        self.busca.setMaximumWidth(320)
        self.busca.textChanged.connect(self._filtrar)
        self.filtro = QComboBox()
        self.filtro.addItems(
            [t("Todos"), t("Instalados"), t("Não instalados"), t("Com atualização"), t("Mudanças pendentes")]
        )
        self.filtro.currentIndexChanged.connect(self._filtrar)
        self.atualizar_todos = botao("", "primario")  # o texto vem de _caber_no_topo
        self.atualizar_todos.setToolTip(
            t("Leva para o jogo a versão nova de todos os mods que têm atualização, numa prévia só.")
        )
        self.atualizar_todos.clicked.connect(self._atualizar_todos)
        self.atualizar_todos.hide()
        # Ações de lote num menu: na janela mínima (980 px) e em espanhol, botões soltos não cabiam.
        self.mais = botao(t("Mais"))
        menu_mais = QMenu(self.mais)
        menu_mais.setToolTipsVisible(True)
        self.desfazer = menu_mais.addAction(t("Desfazer última aplicação..."), self._desfazer)
        self.desfazer.setToolTip(
            t("Volta os mods para como estavam antes do último Aplicar, com prévia. Guarda os 10 últimos.")
        )
        self.desinstalar_todos = menu_mais.addAction(t("Desinstalar todos..."), self._desinstalar_todos)
        self.baixar_no_menu = menu_mais.addAction(t("Baixar mods"), self._abrir_site_de_mods)
        self.baixar_no_menu.setVisible(False)
        self.mais.setMenu(menu_mais)
        self.exibir = botao(t("Exibir"))
        self.exibir.setAccessibleName(t("Exibir"))  # na janela estreita o botão fica só com o ícone
        self.exibir.setToolTip(t("Escolhe como os mods deste jogo aparecem. Cada jogo lembra o seu formato."))
        menu_exibir = QMenu(self.exibir)
        opcoes = QActionGroup(menu_exibir)
        self.formatos = {}
        for formato, nome in _NOMES_FORMATO.items():
            acao = menu_exibir.addAction(t(nome), lambda f=formato: self._trocar_formato(f))
            acao.setCheckable(True)
            opcoes.addAction(acao)
            self.formatos[formato] = acao
        self.exibir.setMenu(menu_exibir)
        self.baixar_mods = botao(t("Baixar mods"), "link")
        self.baixar_mods.setToolTip(t("Abre no navegador o site onde a comunidade publica os mods deste jogo."))
        self.baixar_mods.setAccessibleName(t("Baixar mods"))  # na janela estreita o botão fica só com o ícone
        self.baixar_mods.clicked.connect(self._abrir_site_de_mods)
        self.baixar_mods.hide()
        self.barra_topo = QWidget()
        # quem se ajusta é a barra (_caber_no_topo): ela nunca impede a página de estreitar
        self.barra_topo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        topo = QHBoxLayout(self.barra_topo)
        topo.setContentsMargins(0, 0, 0, 0)
        topo.addWidget(importar)
        topo.addSpacing(8)
        topo.addWidget(self.busca, 1)
        topo.addWidget(self.filtro)
        topo.addStretch(1)
        topo.addWidget(self.baixar_mods)
        topo.addWidget(self.atualizar_todos)
        topo.addWidget(self.exibir)
        topo.addWidget(self.mais)

        self.categorias = QListWidget()
        self.categorias.setObjectName("categorias")
        self.categorias.setFixedWidth(_CATEGORIAS_FOLGADA)
        self.categorias.currentItemChanged.connect(self._trocar_categoria)

        self.arvore = QTreeWidget()
        self.arvore.setHeaderLabels([t("Mod"), t("Versão"), t("Autor"), t("Estado")])
        self.arvore.setAlternatingRowColors(True)
        cab = self.arvore.header()
        cab.setStretchLastSection(False)
        cab.setSectionResizeMode(_COL_NOME, QHeaderView.ResizeMode.Stretch)
        for col in (_COL_VERSAO, _COL_AUTOR, _COL_ESTADO):
            cab.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        # "actualización disponible" espremia a coluna do nome até sumir na janela mínima:
        # a lista ganha prioridade de largura sobre o painel de detalhes.
        self.arvore.itemChanged.connect(self._ao_marcar)
        self.arvore.itemDoubleClicked.connect(self._duplo_clique)
        self.arvore.currentItemChanged.connect(lambda atual, _ant: self._mostrar_detalhes(atual))
        self.arvore.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.arvore.customContextMenuRequested.connect(
            lambda pos: self._menu_contexto(self.arvore.itemAt(pos), self.arvore.viewport().mapToGlobal(pos))
        )
        # A árvore guarda marcas e seleção em qualquer formato; a vitrine só mostra as mesmas linhas.
        self.vitrine = Vitrine()
        self.vitrine.marcar.connect(self._marcar_da_vitrine)
        self.vitrine.escolhido.connect(lambda chave: self.arvore.setCurrentItem(self._itens.get(chave)))
        self.arvore.currentItemChanged.connect(lambda atual, _ant: self.vitrine.escolher(self._chave_da_linha(atual)))
        self.vitrine.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.vitrine.customContextMenuRequested.connect(self._menu_da_vitrine)
        self.lista = QStackedWidget()
        self.lista.addWidget(self.arvore)
        self.lista.addWidget(self.vitrine)
        self.lista.setMinimumWidth(_LISTA_FOLGADA)

        divisor = self.divisor = QSplitter()
        divisor.addWidget(self.categorias)
        divisor.addWidget(self.lista)
        divisor.addWidget(self._painel_detalhes())
        divisor.setSizes([_CATEGORIAS_FOLGADA, 560, 320])
        divisor.setChildrenCollapsible(False)

        self.vazio = EstadoVazio(
            t("Nenhum mod importado para este jogo"),
            t("Arraste um .zip para cá ou use o botão. Nada muda no jogo até você instalar."),
            [self._botao_importar_vazio()],
            desenho="vazio_mods.svg",
        )
        self.sem_jogo = self._tela_sem_jogo()
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.vazio)
        self.pilha.addWidget(divisor)
        self.pilha.addWidget(self.sem_jogo)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        layout.addWidget(self.barra_topo)
        layout.addWidget(self.pilha, 1)
        layout.addWidget(self._barra_pendente())

    def resizeEvent(self, evento: QResizeEvent) -> None:
        super().resizeEvent(evento)
        self._caber_no_topo()
        estreita = evento.size().width() < _LARGURA_FOLGADA
        if estreita != self.arvore.isColumnHidden(_COL_AUTOR):
            self.arvore.setColumnHidden(_COL_AUTOR, estreita)
            self.categorias.setFixedWidth(_CATEGORIAS_ESTREITA if estreita else _CATEGORIAS_FOLGADA)
            self.lista.setMinimumWidth(_LISTA_ESTREITA if estreita else _LISTA_FOLGADA)
            self.divisor.refresh()  # sem isto a divisão antiga ainda aparece por um instante

    def _caber_no_topo(self) -> None:
        """Encolhe a barra só até caber, uma etapa de cada vez e na ordem de _Aperto: na janela mínima
        não cabem todos os botões com texto, e com letra larga cabem menos ainda."""
        margens = self.layout().contentsMargins()
        disponivel = self.width() - margens.left() - margens.right()
        for aperto in _Aperto:
            self._apertar_topo(aperto)
            topo = self.barra_topo.layout()
            topo.invalidate()
            if topo.minimumSize().width() <= disponivel:
                break

    def _apertar_topo(self, aperto: _Aperto) -> None:
        exibir_curto = aperto >= _Aperto.EXIBIR_SO_ICONE
        self.exibir.setText("" if exibir_curto else t("Exibir"))
        self.exibir.setIcon(icone_colorido("exibir.svg", tema.TEXTO) if exibir_curto else QIcon())

        tem_site = bool(self.jogo and self.jogo.definicao.site_de_mods)
        no_menu = aperto >= _Aperto.BAIXAR_NO_MENU
        self.baixar_mods.setText("" if aperto >= _Aperto.BAIXAR_SO_ICONE else t("Baixar mods"))
        self.baixar_mods.setVisible(tem_site and not no_menu)
        self.baixar_no_menu.setVisible(tem_site and no_menu)

        atualizar = t("Atualizar todos ({n})...", n=self._com_atualizacao)
        curto = aperto >= _Aperto.ATUALIZAR_SO_NUMERO
        self.atualizar_todos.setAccessibleName(atualizar)
        self.atualizar_todos.setText("(%d)" % self._com_atualizacao if curto else atualizar)
        self.atualizar_todos.setIcon(icone_colorido("estado_atualizar.svg", tema.SOBRE_DESTAQUE) if curto else QIcon())
        self.atualizar_todos.setMinimumWidth(self.atualizar_todos.sizeHint().width())  # texto nunca cortado

        self.busca.setMinimumWidth(70 if curto else 100 if exibir_curto else 140)
        filtro = 90 if curto else 110
        self.filtro.setMinimumWidth(filtro if exibir_curto else self.filtro.sizeHint().width())
        self.filtro.setMaximumWidth(filtro if exibir_curto else _SEM_LIMITE)

    def _abrir_site_de_mods(self) -> None:
        if self.jogo:
            abrir_link(self.jogo.definicao.site_de_mods)

    def _tela_sem_jogo(self) -> EstadoVazio:
        procurar = botao(t("Procurar jogos"), "primario")
        procurar.clicked.connect(self.procurar_jogos)
        adicionar = botao(t("Adicionar pasta..."))
        adicionar.clicked.connect(self.adicionar_pasta)
        return EstadoVazio(
            t("Nenhum jogo encontrado"),
            t("Procure de novo ou aponte a pasta onde o jogo está instalado."),
            [procurar, adicionar],
            desenho="vazio_jogo.svg",
        )

    @staticmethod
    def _dica_importar(jogo: JogoInstalado | None) -> str:
        """REFramework e natives/ só existem no RE Engine: nos outros motores, as pastas do catálogo."""
        if jogo is not None and jogo.definicao.pastas_de_mod and not jogo.definicao.usa_reframework:
            return t(
                "Importe um .zip com as pastas de mod deste jogo ({pastas}) ou arraste o arquivo para esta "
                "janela. Importar não mexe no jogo: só guarda o pacote na biblioteca do Mod Manager.",
                pastas=", ".join(jogo.definicao.pastas_de_mod),
            )
        return t(
            "Importe um .zip (com modinfo.ini ou com as pastas reframework/ e natives/) "
            "ou arraste o arquivo para esta janela. Importar não mexe no jogo: só guarda o "
            "pacote na biblioteca do Mod Manager."
        )

    @staticmethod
    def _dica_desinstalar_todos(jogo: JogoInstalado | None) -> str:
        if jogo is not None and jogo.definicao.usa_reframework:
            return t(
                "Tira do jogo todos os mods instalados pelo Mod Manager. O REFramework fica (ele tem aba própria)."
            )
        return t("Tira do jogo todos os mods instalados pelo Mod Manager. Os frameworks ficam (eles têm aba própria).")

    def _botao_importar_vazio(self) -> QPushButton:
        b = self.importar_vazio = botao(t("Importar .zip..."), "primario")
        b.clicked.connect(self._importar_zip)
        return b

    def _painel_detalhes(self) -> QWidget:
        lado = QWidget()
        lv = QVBoxLayout(lado)
        lv.setContentsMargins(12, 0, 0, 0)
        lv.setSpacing(8)
        self.capa = ImagemAjustavel(altura=170)
        self.nome = rotulo("", "secao", quebra=True)
        self.autor = rotulo("", "fraco", quebra=True)
        self.selo_estado, self.selo_dll, self.selo_lua = Selo(), Selo(), Selo()
        self.selos = FilaQueEmpilha((self.selo_estado, self.selo_dll, self.selo_lua), a_esquerda=True)
        self.descricao = rotulo("", quebra=True)
        self.descricao.setTextFormat(Qt.TextFormat.PlainText)  # texto do modinfo.ini de terceiros: nunca vira HTML
        self.descricao.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.rodape = rotulo("", "apagado", quebra=True)
        self.capa.hide()  # só aparece quando o mod tem imagem; vazia, empurrava os detalhes para o meio
        lv.addWidget(self.capa)
        lv.addWidget(self.nome)
        lv.addWidget(self.autor)
        lv.addWidget(self.selos)
        lv.addWidget(self.rodape)  # arquivos e tamanho logo abaixo dos selos, junto do resto
        lv.addWidget(self.descricao)
        lv.addStretch(1)  # o espaço que sobra fica embaixo: tudo alinhado ao topo
        self.botao_atualizar = botao(t("Atualizar..."))
        self.botao_atualizar.clicked.connect(lambda: self._agir_no_selecionado(self._atualizar_agora))
        self.botao_desinstalar = botao(t("Desinstalar"))
        self.botao_desinstalar.clicked.connect(lambda: self._agir_no_selecionado(self._desinstalar_um))
        self.botao_instalar = botao(t("Instalar..."), "primario")
        self.botao_instalar.clicked.connect(lambda: self._agir_no_selecionado(self._instalar_agora))
        acoes = (self.botao_atualizar, self.botao_desinstalar, self.botao_instalar)
        for b in acoes:
            b.hide()
        lv.addWidget(FilaQueEmpilha(acoes))
        return lado

    def _barra_pendente(self) -> QFrame:
        self.pendente = QFrame()
        self.pendente.setObjectName("barraPendente")
        h = QHBoxLayout(self.pendente)
        h.setContentsMargins(14, 8, 8, 8)
        self.texto_pendente = rotulo("", quebra=True)  # inteiro mesmo na janela mínima
        self.botao_descartar = botao(t("Descartar"))
        # lambda de propósito: clicked manda o estado do botão (False) como primeiro argumento, que
        # cairia em recarregar e deixaria as marcas da árvore e esta barra como estavam.
        self.botao_descartar.clicked.connect(lambda: self._descartar())
        aplicar = botao(t("Revisar e aplicar..."), "primario")
        aplicar.clicked.connect(self._revisar)
        h.addWidget(self.texto_pendente, 1)
        h.addWidget(self.botao_descartar)
        h.addWidget(aplicar)
        self.pendente.hide()
        return self.pendente

    # ---- dados ----------------------------------------------------------------------
    def definir_jogo(self, jogo: JogoInstalado | None) -> None:
        if jogo != self.jogo:
            self._descartar(recarregar=False)
            self._analises.clear()
        self.importar_vazio.setToolTip(dica_segura(self._dica_importar(jogo)))
        self.desinstalar_todos.setToolTip(self._dica_desinstalar_todos(jogo))
        super().definir_jogo(jogo)
        self._caber_no_topo()
        self._mostrar_formato()
        self.repintar()
        # Sem jogo, a aba só mostra como achar um; os botões dessa tela precisam continuar ligados.
        self.barra_topo.setVisible(jogo is not None)
        if jogo is None:
            self.setEnabled(True)
            self.pilha.setCurrentWidget(self.sem_jogo)

    def repintar(self) -> None:
        """O que não vem do QSS e usa a cor de destaque (chamado também quando ela muda)."""
        icone = ""
        if self.jogo and self.jogo.definicao.site_de_mods:
            icone = self.jogo.definicao.icone_de_mods or "baixar.svg"
        self.baixar_mods.setIcon(icone_colorido(icone, tema.DESTAQUE))

    # ---- formato da lista --------------------------------------------------------------
    def _mostrar_formato(self) -> None:
        formatos = self.mm.config().formatos_de_mods
        formato = formatos.get(self.jogo.chave, FormatoDeMods.DETALHES) if self.jogo else FormatoDeMods.DETALHES
        self.formatos[formato].setChecked(True)
        if formato != FormatoDeMods.DETALHES:
            self.vitrine.definir_formato(formato)
        self.lista.setCurrentWidget(self.arvore if formato == FormatoDeMods.DETALHES else self.vitrine)

    def _trocar_formato(self, formato: FormatoDeMods) -> None:
        if not self.jogo:
            return
        config = self.mm.config()
        config.formatos_de_mods = {**config.formatos_de_mods, self.jogo.chave: formato}
        self.mm.salvar_config(config)
        self._mostrar_formato()

    @staticmethod
    def _chave_da_linha(item: QTreeWidgetItem | None) -> str:
        """A chave do mod, ou a do pacote com um prefixo que nenhum mod tem."""
        if item is None:
            return ""
        return item.data(0, _PAPEL_CHAVE) or "pacote:" + item.data(0, _PAPEL_PACOTE)

    def _cartao(self, item: QTreeWidgetItem) -> Cartao:
        s = self._situacoes.get(item.data(0, _PAPEL_CHAVE))
        if s is None:
            return Cartao(item.text(0), item.checkState(0), pacote=True)
        estado = item.text(_COL_ESTADO)
        return Cartao(
            s.addon.nome,
            item.checkState(0),
            autor=s.addon.autor,
            estado=estado,
            cor_estado=item.foreground(_COL_ESTADO).color().name(),
            icone_estado=item.icon(_COL_ESTADO) if estado else None,
            pendente=item.font(_COL_ESTADO).italic(),
            capa=s.addon.capa,
        )

    def _marcar_da_vitrine(self, chave: str) -> None:
        item = self._itens.get(chave)
        if item:
            marcado = item.checkState(0) == Qt.CheckState.Checked
            item.setCheckState(0, Qt.CheckState.Unchecked if marcado else Qt.CheckState.Checked)

    def _menu_da_vitrine(self, pos: QPoint) -> None:
        item = self._itens.get(self.vitrine.chave_em(self.vitrine.itemAt(pos)))
        self._menu_contexto(item, self.vitrine.viewport().mapToGlobal(pos))

    def atualizar(self) -> None:
        """Lê a biblioteca fora da thread da interface e preenche a árvore no fim."""
        jogo = self.jogo
        if not jogo:
            self._preencher([])
            return
        self.rodar(
            t("Carregando mods..."),
            lambda: self.mm.situacao(jogo),
            ao_concluir=lambda linhas: self._preencher(linhas if self.jogo == jogo else []),
            recarregar=False,
        )

    def _preencher(self, linhas: list[SituacaoAddon]) -> None:
        atual = self.arvore.currentItem()
        selecionada = atual.data(0, _PAPEL_CHAVE) if atual else None
        self._situacoes = {s.chave: s for s in linhas}
        self._desejado = {
            c: d for c, d in self._desejado.items() if c in self._situacoes and d != self._situacoes[c].instalado
        }
        self._atualizar_chaves &= set(self._situacoes)
        self.arvore.blockSignals(True)
        self.arvore.clear()
        self._itens = {}
        pais: dict[str, QTreeWidgetItem] = {}
        # Pacote com um mod só, que é o comum, entra sem cabeçalho: ele repetiria o nome do mod e, na grade,
        # deixaria cada um sozinho na linha. Vêm primeiro, para nenhum parecer parte do pacote acima dele.
        por_pacote = Counter(s.pacote.id for s in linhas)
        for s in sorted(linhas, key=lambda s: por_pacote[s.pacote.id] > 1):
            pai = pais.get(s.pacote.id)
            if pai is None and por_pacote[s.pacote.id] > 1:
                pai = QTreeWidgetItem([s.pacote.nome])
                pai.setData(0, _PAPEL_PACOTE, s.pacote.id)
                pai.setFlags(pai.flags() | Qt.ItemFlag.ItemIsAutoTristate | Qt.ItemFlag.ItemIsUserCheckable)
                fonte = pai.font(0)
                fonte.setBold(True)
                pai.setFont(0, fonte)
                self.arvore.addTopLevelItem(pai)
                pais[s.pacote.id] = pai
                self._itens[self._chave_da_linha(pai)] = pai
            item = QTreeWidgetItem([s.addon.nome, s.addon.versao, s.addon.autor, ""])
            item.setData(0, _PAPEL_CHAVE, s.chave)
            item.setData(0, _PAPEL_PACOTE, s.pacote.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            if s.addon.e_opcional:
                item.setToolTip(0, dica_segura(t("Addon de {base}", base=s.addon.addon_de)))
            if pai is None:
                self.arvore.addTopLevelItem(item)
            else:
                pai.addChild(item)
            self._itens[s.chave] = item
            item.setCheckState(0, Qt.CheckState.Checked if self._quer(s.chave) else Qt.CheckState.Unchecked)
            self._pintar_estado(item)
            if s.chave == selecionada:
                self.arvore.setCurrentItem(item)  # mantém a seleção depois de recarregar
        self.arvore.setRootIsDecorated(bool(pais))  # sem pacote para recolher, a seta só deixaria um vão
        self.arvore.expandAll()
        self.arvore.blockSignals(False)
        self.vitrine.preencher([(chave, self._cartao(linha)) for chave, linha in self._itens.items()])
        self.vitrine.escolher(self._chave_da_linha(self.arvore.currentItem()))
        if self.jogo is None:
            self.pilha.setCurrentWidget(self.sem_jogo)
        else:
            self.pilha.setCurrentIndex(1 if linhas else 0)
        self._preencher_categorias()
        self.desinstalar_todos.setEnabled(any(s.instalado for s in linhas))
        self._com_atualizacao = sum(1 for s in linhas if s.tem_atualizacao)
        self.atualizar_todos.setVisible(self._com_atualizacao > 0)
        self._caber_no_topo()
        self._filtrar()
        self._atualizar_barra()
        self._mostrar_detalhes(self.arvore.currentItem())

    def _preencher_categorias(self) -> None:
        """Lista da esquerda com a contagem de cada categoria (as vazias ficam de fora)."""
        contagem: dict[Categoria, int] = {}
        for s in self._situacoes.values():
            contagem[s.categoria] = contagem.get(s.categoria, 0) + 1
        self.categorias.blockSignals(True)
        self.categorias.clear()
        todos = QListWidgetItem(t("Todos ({n})", n=len(self._situacoes)))
        todos.setData(_PAPEL_CHAVE, None)
        self.categorias.addItem(todos)
        atual = todos
        for categoria in Categoria:
            if contagem.get(categoria):
                item = QListWidgetItem("%s (%d)" % (t(NOMES_CATEGORIA[categoria]), contagem[categoria]))
                item.setData(_PAPEL_CHAVE, categoria.value)
                self.categorias.addItem(item)
                if categoria == self._categoria:
                    atual = item
        self.categorias.setCurrentItem(atual)
        self._categoria = Categoria(atual.data(_PAPEL_CHAVE)) if atual.data(_PAPEL_CHAVE) else None
        self.categorias.blockSignals(False)

    def _trocar_categoria(self, item: QListWidgetItem | None, _anterior: QListWidgetItem | None) -> None:
        valor = item.data(_PAPEL_CHAVE) if item else None
        self._categoria = Categoria(valor) if valor else None
        self._filtrar()

    def _quer(self, chave: str) -> bool:
        return self._desejado.get(chave, self._situacoes[chave].instalado)

    def _pintar_estado(self, item: QTreeWidgetItem) -> None:
        chave = item.data(0, _PAPEL_CHAVE)
        s = self._situacoes[chave]
        quer = self._quer(chave)
        # Mudança pendente fica em itálico. O que entra é neutro, e não na cor de destaque: ela pode ser
        # vermelha (cor do jogo) e pareceria "será removido". Cada estado tem também o ícone dele.
        pendente = True
        if chave in self._atualizar_chaves:
            texto, cor, icone = t("será atualizado"), tema.TEXTO, "atualizar"
        elif quer and not s.instalado:
            texto, cor, icone = t("será instalado"), tema.TEXTO, "instalar"
        elif not quer and s.instalado:
            texto, cor, icone = t("será removido"), tema.ERRO, "remover"
        else:
            pendente = False
            if s.orfao:
                texto, cor, icone = t("instalado, pacote removido"), tema.AVISO, "aviso"
            elif s.tem_atualizacao:
                texto, cor, icone = t("atualização disponível"), tema.AVISO, "aviso"
            elif s.instalado:
                texto, cor, icone = t("instalado"), tema.OK, "ok"
            else:
                texto, cor, icone = "", tema.TEXTO_FRACO, ""
        if icone not in self._icones:
            self._icones[icone] = icone_estado(icone) if icone else QIcon()
        fonte = item.font(_COL_ESTADO)
        fonte.setItalic(pendente)
        # Cada mudança numa célula faz o Qt medir de novo as colunas inteiras: marcar um pacote com 300
        # mods travava a tela por segundos. Aqui a árvore só fica sabendo uma vez, no fim.
        modelo = self.arvore.model()
        modelo.blockSignals(True)
        item.setText(_COL_ESTADO, texto)
        item.setToolTip(_COL_ESTADO, texto)
        item.setForeground(_COL_ESTADO, QBrush(QColor(cor)))
        item.setIcon(_COL_ESTADO, self._icones[icone])
        item.setFont(_COL_ESTADO, fonte)
        modelo.blockSignals(False)
        self._acerto_das_colunas.start()

    def _acertar_colunas(self) -> None:
        self.arvore.header().setSectionResizeMode(_COL_ESTADO, QHeaderView.ResizeMode.ResizeToContents)
        self.arvore.viewport().update()

    # ---- marcar, filtrar, pendências ------------------------------------------------------
    def _ao_marcar(self, item: QTreeWidgetItem, coluna: int) -> None:
        chave = item.data(0, _PAPEL_CHAVE)
        if coluna != 0:
            return
        if not chave or chave not in self._situacoes:
            self.vitrine.atualizar(self._chave_da_linha(item), self._cartao(item))  # a caixa do pacote
            return
        quer = item.checkState(0) == Qt.CheckState.Checked
        if quer == self._situacoes[chave].instalado:
            self._desejado.pop(chave, None)
        else:
            self._desejado[chave] = quer
            self._atualizar_chaves.discard(chave)
        self.arvore.blockSignals(True)
        self._pintar_estado(item)
        self.arvore.blockSignals(False)
        self.vitrine.atualizar(chave, self._cartao(item))
        self._atualizar_barra()

    def _duplo_clique(self, item: QTreeWidgetItem, _coluna: int) -> None:
        """Duplo clique num addon marca ou desmarca, igual à caixa (o pacote só abre e fecha)."""
        if item.data(0, _PAPEL_CHAVE):
            novo = Qt.CheckState.Unchecked if item.checkState(0) == Qt.CheckState.Checked else Qt.CheckState.Checked
            item.setCheckState(0, novo)

    def _filtrar(self) -> None:
        texto, filtro = self.busca.text().strip().lower(), self.filtro.currentIndex()
        visiveis: Counter[str] = Counter()  # mods à mostra em cada pacote
        pacotes = []
        for chave, item in self._itens.items():
            s = self._situacoes.get(chave)
            if s is None:
                pacotes.append((chave, item))
                continue
            bate_texto = (
                not texto
                or texto in s.addon.nome.lower()
                or texto in s.addon.autor.lower()
                or texto in s.pacote.nome.lower()
            )
            na_categoria = self._categoria is None or s.categoria == self._categoria
            oculto = not (bate_texto and na_categoria and self._passa_filtro(s, filtro))
            item.setHidden(oculto)
            self.vitrine.esconder(chave, oculto)
            visiveis[item.data(0, _PAPEL_PACOTE)] += not oculto
        for chave, item in pacotes:
            vazio = not visiveis[item.data(0, _PAPEL_PACOTE)]
            item.setHidden(vazio)
            self.vitrine.esconder(chave, vazio)

    def _passa_filtro(self, s: SituacaoAddon, filtro: int) -> bool:
        pendente = s.chave in self._desejado or s.chave in self._atualizar_chaves
        return {
            FILTRO_TODOS: True,
            FILTRO_INSTALADOS: s.instalado,
            FILTRO_NAO_INSTALADOS: not s.instalado,
            FILTRO_ATUALIZACAO: s.tem_atualizacao,
            FILTRO_PENDENTES: pendente,
        }[filtro]

    def _listas_pendentes(self) -> tuple[list[str], list[str]]:
        instalar = sorted({c for c, d in self._desejado.items() if d} | self._atualizar_chaves)
        remover = sorted(c for c, d in self._desejado.items() if not d)
        return instalar, remover

    def _atualizar_barra(self) -> None:
        instalar, remover = self._listas_pendentes()
        self.pendente.setVisible(bool(instalar or remover))
        self.texto_pendente.setText(
            t(
                "Mudanças pendentes: {i} para instalar ou atualizar, {r} para remover. Nada mudou no jogo ainda.",
                i=len(instalar),
                r=len(remover),
            )
        )

    def _descartar(self, *, recarregar: bool = True) -> None:
        """Esquece as marcas pendentes. Com recarregar, a árvore e a barra voltam ao que está no
        jogo; sem ele, quem chamou já vai redesenhar a lista."""
        self._desejado.clear()
        self._atualizar_chaves.clear()
        if recarregar and self._situacoes:
            self._preencher(list(self._situacoes.values()))

    def _revisar(self) -> None:
        jogo = self.jogo
        instalar, remover = self._listas_pendentes()
        if jogo and (instalar or remover):
            self.revisar_e_aplicar(
                lambda: self.mm.prever(jogo, instalar, remover), ao_terminar=lambda: self._descartar(recarregar=False)
            )

    # ---- detalhes --------------------------------------------------------------------------
    def _mostrar_detalhes(self, item: QTreeWidgetItem | None) -> None:
        s = self._situacoes.get(item.data(0, _PAPEL_CHAVE)) if item else None
        for w in (self.selo_estado, self.selo_dll, self.selo_lua):
            w.definir("")
        self.botao_instalar.setVisible(bool(s and not s.instalado))
        self.botao_desinstalar.setVisible(bool(s and s.instalado))
        self.botao_atualizar.setVisible(bool(s and s.tem_atualizacao))
        if not s:
            self.capa.definir(None)
            self.nome.setText(t("Selecione um mod") if self._situacoes else "")
            for w in (self.autor, self.descricao, self.rodape):
                w.setText("")
            return
        a = s.addon
        self.capa.definir(ler_capa(a.capa) if a.capa else None)
        self.nome.setText("%s  %s" % (a.nome, a.versao))
        partes = [t("por {autor}", autor=a.autor)] if a.autor else []
        if a.addon_de:
            partes.append(t("addon de {base}", base=a.addon_de))
        self.autor.setText(" · ".join(partes))
        if s.instalado:
            self.selo_estado.definir(t("instalado"), "ok" if not s.tem_atualizacao else "aviso")
        self.descricao.setText(a.descricao)
        self.rodape.setText(tn("{n} arquivo", "{n} arquivos", len(a.arquivos), n=len(a.arquivos)))
        if not s.orfao:
            self._carregar_analise(s)

    def _carregar_analise(self, s: SituacaoAddon) -> None:
        jogo = self.jogo
        if s.chave in self._analises:
            self._mostrar_analise(s.chave)
        elif jogo:
            self.executor.rodar(
                t("Conferindo arquivos..."),
                lambda: self.mm.analisar(jogo, s.chave),
                lambda a: (self._analises.__setitem__(s.chave, a), self._mostrar_analise(s.chave)),
                lambda _msg: None,
            )

    def _mostrar_analise(self, chave: str) -> None:
        atual = self.arvore.currentItem()
        if not atual or atual.data(0, _PAPEL_CHAVE) != chave:
            return
        a = self._analises[chave]
        if a.nativos:
            self.selo_dll.definir(t("{n} DLL", n=len(a.nativos)), "erro")
            self.selo_dll.setToolTip(t("Código nativo: roda dentro do jogo com as mesmas permissões dele."))
        if a.scripts:
            self.selo_lua.definir(
                tn("{n} script Lua", "{n} scripts Lua", len(a.scripts), n=len(a.scripts)),
                "aviso" if a.com_sinais else "neutro",
            )
        self.rodape.setText(
            tn(
                "{n} arquivo, {tamanho}",
                "{n} arquivos, {tamanho}",
                len(a.arquivos),
                n=len(a.arquivos),
                tamanho=tamanho_legivel(a.tamanho_total),
            )
        )

    # ---- menu de contexto e ações --------------------------------------------------------------
    def _menu_contexto(self, item: QTreeWidgetItem | None, onde: QPoint) -> None:
        if not item or not self.jogo:
            return
        chave, pacote_id = item.data(0, _PAPEL_CHAVE), item.data(0, _PAPEL_PACOTE)
        s = self._situacoes.get(chave) if chave else None
        menu = QMenu(self)
        if s:
            if s.tem_atualizacao:
                menu.addAction(
                    t("Atualizar para {versao}", versao=s.addon.versao), lambda: self._agendar_atualizacao(chave)
                )
            if s.instalado:
                menu.addAction(t("Desinstalar agora..."), lambda: self._desinstalar_um(s))
            else:
                menu.addAction(t("Instalar agora..."), lambda: self._instalar_agora(s))
            menu.addAction(
                t("Marcar para remover") if self._quer(chave) else t("Marcar para instalar"),
                lambda: item.setCheckState(0, Qt.CheckState.Unchecked if self._quer(chave) else Qt.CheckState.Checked),
            )
            self._submenu_categoria(menu, s)
            menu.addSeparator()
        if pacote_id and not (s and s.orfao):
            menu.addAction(
                t("Abrir pasta do pacote"), lambda: abrir_pasta(self.mm.pasta_do_pacote(self.jogo, pacote_id))
            )
            menu.addAction(t("Tirar o pacote da biblioteca..."), lambda: self._remover_pacote(pacote_id))
        if s and s.instalado:
            avancado = menu.addMenu(t("Avançado"))
            avancado.addAction(t("Esquecer registro (não mexe no jogo)..."), lambda: self._esquecer(s))
        menu.exec(onde)

    def _submenu_categoria(self, menu: QMenu, s: SituacaoAddon) -> None:
        sub = menu.addMenu(t("Categoria"))
        automatica = sub.addAction(t("Automática (pelos arquivos)"), lambda: self._mudar_categoria(s, None))
        automatica.setCheckable(True)
        automatica.setChecked(not s.categoria_manual)
        sub.addSeparator()
        for categoria in Categoria:
            acao = sub.addAction(t(NOMES_CATEGORIA[categoria]), lambda c=categoria: self._mudar_categoria(s, c))
            acao.setCheckable(True)
            acao.setChecked(s.categoria_manual and s.categoria == categoria)

    def _mudar_categoria(self, s: SituacaoAddon, categoria: Categoria | None) -> None:
        jogo = self.jogo
        if jogo:
            self.rodar(t("Salvando..."), lambda: self.mm.definir_categoria(jogo, s.chave, categoria))

    # ---- um mod por vez -------------------------------------------------------------------------
    def _agir_no_selecionado(self, acao: Callable[[SituacaoAddon], None]) -> None:
        atual = self.arvore.currentItem()
        s = self._situacoes.get(atual.data(0, _PAPEL_CHAVE)) if atual else None
        if s:
            acao(s)

    def _instalar_agora(self, s: SituacaoAddon) -> None:
        """Prévia só deste mod; as outras marcações continuam como estão."""
        jogo = self.jogo
        if jogo:
            self.revisar_e_aplicar(lambda: self.mm.prever(jogo, [s.chave], []))

    def _atualizar_agora(self, s: SituacaoAddon) -> None:
        jogo = self.jogo
        if jogo:
            self.revisar_e_aplicar(lambda: self.mm.prever(jogo, [s.chave], []))

    def _desinstalar_um(self, s: SituacaoAddon) -> None:
        self._desinstalar([s.chave], s.addon.nome)

    def _desinstalar_todos(self) -> None:
        jogo = self.jogo
        if jogo:
            self._desinstalar(None, "")

    def _desinstalar(self, chaves: list[str] | None, nome: str) -> None:
        """Tira do jogo na hora, depois de confirmar (chaves=None: todos os mods, sem o REFramework)."""
        jogo = self.jogo
        if not jogo:
            return

        def gerar() -> Plano:
            return self.mm.prever_desinstalacao(jogo, self.mm.mods_instalados(jogo) if chaves is None else chaves)

        def confirmar(plano: Plano) -> None:
            if not plano.itens:
                self.mensagem.emit(t("Nada para mudar."))
                return
            arquivos = sum(len(i.arquivos) for i in plano.itens)
            if len(plano.itens) == 1 and nome:
                pergunta = t("Desinstalar {nome}?", nome=nome)
            else:
                pergunta = tn("Desinstalar {n} mod?", "Desinstalar {n} mods?", len(plano.itens), n=len(plano.itens))
            explicacao = tn(
                "{n} arquivo sai do jogo, e o original que ele substituiu volta do backup.",
                "{n} arquivos saem do jogo, e os originais que eles substituíram voltam do backup.",
                arquivos,
                n=arquivos,
            )
            if dialogos.confirmar(self, pergunta + "\n\n" + explicacao, sim=t("Desinstalar")):
                self.rodar(
                    t("Desinstalando..."),
                    lambda: self.mm.aplicar(jogo, plano),
                    ao_concluir=lambda r: (self._relatar(r), self.jogo_alterado.emit()),
                )

        self.rodar(t("Preparando..."), gerar, ao_concluir=self.se_ainda_for(jogo, confirmar), recarregar=False)

    def _desfazer(self) -> None:
        jogo = self.jogo
        if jogo:
            self.rodar(
                t("Preparando..."),
                lambda: self.mm.descrever_desfazer(jogo),
                ao_concluir=self.se_ainda_for(jogo, self._confirmar_desfazer),
                recarregar=False,
            )

    def _confirmar_desfazer(self, volta: Volta | None) -> None:
        jogo = self.jogo
        if not jogo:
            return
        if volta is None:
            dialogos.info(self, t("Ainda não há nada para desfazer neste jogo."), t("Desfazer"))
            return
        quando = quando_legivel(volta.ponto.quando)
        linhas = [
            t(
                "Voltar para como estava em {quando}: {i} para instalar e {r} para desinstalar.",
                quando=quando,
                i=len(volta.instalar),
                r=len(volta.remover),
            )
        ]
        for chave, antes, agora in volta.versoes_perdidas:
            linhas.append(
                t(
                    "• {mod}: a versão {antes} não está mais na biblioteca; fica a {agora}.",
                    mod=chave,
                    antes=antes or "?",
                    agora=agora or "?",
                )
            )
        for chave in volta.sem_pacote:
            linhas.append(t("• {mod}: o pacote saiu da biblioteca; importe de novo para reinstalar.", mod=chave))
        if volta.vazia:
            dialogos.info(self, "\n".join([*linhas, "", t("Nada para mudar.")]), t("Desfazer"))
            return
        if dialogos.confirmar(self, "\n".join(linhas), t("Desfazer"), sim=t("Ver prévia")):
            self.revisar_e_aplicar(
                lambda: self.mm.prever_desfazer(jogo, volta),
                aplicar=lambda plano: self.mm.aplicar_desfazer(jogo, plano, volta),
            )

    def _atualizar_todos(self) -> None:
        jogo = self.jogo
        if jogo:
            self.revisar_e_aplicar(lambda: self.mm.prever_atualizacoes(jogo))

    def _agendar_atualizacao(self, chave: str) -> None:
        self._desejado.pop(chave, None)
        self._atualizar_chaves.add(chave)
        self._preencher(list(self._situacoes.values()))

    # ---- atalhos de teclado (ui/atalhos.py) ----------------------------------------------
    def focar_busca(self) -> None:
        self.busca.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.busca.selectAll()

    def escolher_zip(self) -> None:
        self._importar_zip()

    def revisar_pendentes(self) -> None:
        if any(self._listas_pendentes()):
            self._revisar()

    def _importar_zip(self) -> None:
        caminhos, _ = QFileDialog.getOpenFileNames(self, t("Escolha os mods"), "", t("Pacotes de mod (*.zip)"))
        if caminhos:
            self.importar_varios([Path(c) for c in caminhos])

    def _importar_pasta(self) -> None:
        caminho = QFileDialog.getExistingDirectory(self, t("Escolha a pasta do mod"))
        if caminho:
            self.importar(Path(caminho))

    def importar(self, origem: Path) -> None:
        self.importar_varios([origem])

    def importar_varios(self, origens: list[Path]) -> None:
        """Um ou vários: cada mod entra ou é recusado sozinho, com barra de progresso (por arquivo
        extraído) e botão Cancelar no rodapé."""
        jogo = self.jogo
        if not jogo or not origens:
            return
        n = len(origens)
        cancelar = threading.Event()
        self.rodar(
            t("Importando {nome}...", nome=origens[0].name)
            if n == 1
            else tn("Importando {n} mod...", "Importando {n} mods...", n, n=n),
            lambda progresso: self.mm.importar_varios(jogo, origens, progresso, cancelar),
            ao_concluir=self.se_ainda_for(jogo, self._importados),
            com_progresso=True,
            cancelar=cancelar,
        )

    def _importados(self, lote: ResultadoLote) -> None:
        if lote.cancelado and not lote.importados:
            self.mensagem.emit(t("Importação cancelada. Nada mudou na biblioteca."))
            return
        if lote.total == 1 and not lote.cancelado:  # um só: as mesmas caixas de sempre
            if lote.importados:
                self._importado(lote.importados[0])
            else:
                dialogos.erro(self, lote.falhas[0].motivo)
            return
        self.mensagem.emit(
            tn(
                "{ok} de {total} mod importado.",
                "{ok} de {total} mods importados.",
                lote.total,
                ok=len(lote.importados),
                total=lote.total,
            )
        )
        if lote.falhas or lote.cancelado:
            dialogos.aviso(self, lote.resumo(), t("Alguns mods não foram importados"))
        elif any(r.e_atualizacao for r in lote.importados):
            dialogos.info(self, lote.resumo(), t("Novidades do mod"))

    def _importado(self, r: ResultadoImportacao) -> None:
        if not r.e_atualizacao:
            self.mensagem.emit(
                t("{nome} importado. Marque os addons e clique em Revisar e aplicar.", nome=r.pacote.nome)
            )
            return
        self.mensagem.emit(t("{nome}: versão nova na biblioteca.", nome=r.pacote.nome))
        dialogos.info(self, r.resumo(), t("Novidades do mod"))

    def _remover_pacote(self, pacote_id: str) -> None:
        jogo = self.jogo
        if jogo and dialogos.confirmar(
            self,
            t(
                "Tirar o pacote '{pacote}' da biblioteca? O jogo não é alterado; "
                "para usar de novo, importe o arquivo outra vez.",
                pacote=pacote_id,
            ),
        ):
            self.rodar(t("Removendo pacote..."), lambda: self.mm.remover_pacote(jogo, pacote_id))

    def _esquecer(self, s: SituacaoAddon) -> None:
        jogo = self.jogo
        if jogo and dialogos.confirmar(
            self,
            t(
                "Use só se desinstalar não funciona.\n\nO Mod Manager vai parar de controlar '{nome}'. Os "
                "arquivos ficam no jogo como estão e os backups vão para a pasta 'alterados'.",
                nome=s.addon.nome,
            ),
            sim=t("Esquecer registro"),
        ):
            self.rodar(
                t("Esquecendo registro..."),
                lambda: self.mm.esquecer_registro(jogo, s.chave),
                ao_concluir=lambda msg: (dialogos.info(self, msg), self.jogo_alterado.emit()),
            )

    # ---- arrastar e soltar ------------------------------------------------------------------
    def dragEnterEvent(self, evento: QDragEnterEvent) -> None:
        if evento.mimeData().hasUrls():
            evento.acceptProposedAction()

    def dropEvent(self, evento: QDropEvent) -> None:
        # Todos os itens soltos, não só o primeiro. O que não for .zip nem pasta aparece no resumo
        # como recusado (antes era ignorado calado).
        origens = [Path(url.toLocalFile()) for url in evento.mimeData().urls() if url.isLocalFile()]
        self.importar_varios(origens)
