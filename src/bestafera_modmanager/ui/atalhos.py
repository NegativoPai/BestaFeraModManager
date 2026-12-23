"""Os atalhos de teclado do app e a janela que os lista (F1).

A janela principal liga as teclas a partir desta mesma lista: atalho novo entra aqui e aparece
sozinho na tela. Nenhum deles muda o jogo direto; o que mexe em arquivo passa sempre pela prévia.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from ..i18n import marcar, t
from .widgets import botao, rotulo

LATERAL = "Ctrl+B"
BUSCA = "Ctrl+F"
IMPORTAR = "Ctrl+O"
PREVIA = "Ctrl+Enter"
PROCURAR = "F5"
AJUDA = "F1"
MAXIMO_DE_ABAS = 7


@dataclass(frozen=True)
class Atalho:
    teclas: str
    texto: str  # texto-fonte em português; a tela traduz


ATALHOS = (
    Atalho(LATERAL, marcar("Recolher ou abrir a barra lateral")),
    Atalho(BUSCA, marcar("Buscar um mod")),
    Atalho(IMPORTAR, marcar("Importar mods em .zip")),
    Atalho("Espaço", marcar("Marcar ou desmarcar o mod selecionado")),
    Atalho(PREVIA, marcar("Ver a prévia das mudanças pendentes")),
    Atalho("Ctrl+1 … Ctrl+%d" % MAXIMO_DE_ABAS, marcar("Ir para uma aba, na ordem em que aparecem")),
    Atalho(PROCURAR, marcar("Procurar jogos")),
    Atalho(AJUDA, marcar("Abrir esta lista")),
)


class DialogoAtalhos(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(t("Atalhos de teclado"))
        grade = QGridLayout()
        grade.setHorizontalSpacing(24)
        grade.setVerticalSpacing(10)
        grade.setColumnStretch(1, 1)
        for linha, atalho in enumerate(ATALHOS):
            teclas = t("Espaço") if atalho.teclas == "Espaço" else atalho.teclas
            grade.addWidget(rotulo(teclas, "tecla"), linha, 0, Qt.AlignmentFlag.AlignLeft)
            grade.addWidget(rotulo(t(atalho.texto)), linha, 1)
        fechar = botao(t("Fechar"), "primario")
        fechar.clicked.connect(self.accept)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        rodape.addWidget(fechar)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 16)
        v.setSpacing(16)
        v.addWidget(rotulo(t("Atalhos de teclado"), "titulo"))
        v.addLayout(grade)
        v.addLayout(rodape)
