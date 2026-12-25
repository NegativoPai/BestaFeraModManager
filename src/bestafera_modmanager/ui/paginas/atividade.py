"""Aba Atividade: tudo o que o Mod Manager fez, em ordem, no idioma escolhido. Transparência."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...aplicacao import EventoAtividade, ModManager
from ...dominio.modelos import JogoInstalado
from ...i18n import marcar, t
from ..executor import Executor
from ..widgets import EstadoVazio, abrir_pasta, botao, dica_segura, linha, quando_legivel, rotulo
from .base import Pagina


class PaginaAtividade(Pagina):
    titulo = marcar("Atividade")

    def __init__(self, mm: ModManager, executor: Executor, parent: QWidget | None = None):
        super().__init__(mm, executor, parent)
        self._mostrados: list[EventoAtividade] = []  # o que já está na tabela
        self.tabela = QTableWidget(0, 3)
        self.tabela.setHorizontalHeaderLabels([t("Quando"), t("Jogo"), t("O que o Mod Manager fez")])
        self.tabela.verticalHeader().hide()
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setAlternatingRowColors(True)
        self.tabela.setWordWrap(True)
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._ajustar_colunas(QHeaderView.ResizeMode.ResizeToContents)
        pasta = botao(t("Abrir pasta de dados"))
        pasta.clicked.connect(lambda: abrir_pasta(self.mm.pasta_dados))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        layout.addWidget(
            rotulo(
                t(
                    "Registro local de tudo que o Mod Manager fez nos seus jogos, com hash dos arquivos de "
                    "origem. Fica só no seu PC."
                ),
                "fraco",
                quebra=True,
            )
        )
        layout.addLayout(linha(pasta))
        self.vazio = EstadoVazio(
            t("Nada por aqui ainda"),
            t("Cada mod que você instalar ou tirar fica anotado aqui."),
            desenho="vazio_atividade.svg",
        )
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.tabela)
        self.pilha.addWidget(self.vazio)
        layout.addWidget(self.pilha, 1)

    def definir_jogo(self, jogo: JogoInstalado | None) -> None:
        self.jogo = jogo  # o histórico é do app inteiro: a aba vale mesmo sem jogo

    def atualizar(self) -> None:
        eventos = self.mm.atividade()
        self.pilha.setCurrentWidget(self.tabela if eventos else self.vazio)
        if eventos != self._mostrados:  # nada novo desde a última visita: a tabela já está certa
            self._preencher(eventos)
            self._mostrados = eventos
        self.tabela.resizeRowsToContents()  # a janela pode ter mudado de largura desde a última visita

    def _ajustar_colunas(self, modo: QHeaderView.ResizeMode) -> None:
        for coluna in (0, 1):
            self.tabela.horizontalHeader().setSectionResizeMode(coluna, modo)

    def _preencher(self, eventos: list[EventoAtividade]) -> None:
        # Com a largura automática ligada, o Qt mede a tabela de novo a cada célula posta, e a janela
        # fica parada por vários segundos com o histórico cheio. Aqui ele mede uma vez só, no fim.
        self._ajustar_colunas(QHeaderView.ResizeMode.Fixed)
        self.tabela.setRowCount(len(eventos))
        for linha_n, e in enumerate(eventos):
            texto = t(e.texto, **e.valores) if e.valores else t(e.texto)
            for col, valor in enumerate((quando_legivel(e.quando), e.jogo, texto)):
                celula = QTableWidgetItem(valor)
                celula.setToolTip(dica_segura(valor))
                self.tabela.setItem(linha_n, col, celula)
        self._ajustar_colunas(QHeaderView.ResizeMode.ResizeToContents)
