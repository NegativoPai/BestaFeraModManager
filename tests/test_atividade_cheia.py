"""Aba Atividade com o histórico cheio: trocar de aba não pode parar a janela."""

from __future__ import annotations

import pytest
from conftest import esperar
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QStyledItemDelegate

from bestafera_modmanager.dominio.modelos import EventoAtividade

_EVENTOS = 500  # o máximo que a aba mostra


@pytest.fixture
def janela(app, mm, jogo):
    from bestafera_modmanager.ui.janela import JanelaPrincipal

    config = mm.config()
    config.verificar_atualizacoes = False
    mm.salvar_config(config)
    for n in range(_EVENTOS):
        mm._arm.registrar_atividade(EventoAtividade(1_700_000_000.0 + n, "Resident Evil 2", "Mod %d" % n))
    janela = JanelaPrincipal(mm)
    janela.show()
    esperar(app, janela.executor)
    yield janela
    janela.close()


def _pagina(janela):
    from bestafera_modmanager.ui.paginas.atividade import PaginaAtividade

    return next(p for p in janela.paginas if isinstance(p, PaginaAtividade))


def _sair_e_voltar(app, janela) -> None:
    for pagina in (janela.mods, _pagina(janela)):
        janela.abas.setCurrentWidget(pagina)
        esperar(app, janela.executor)


class _ContaMedidas(QStyledItemDelegate):
    """Conta quantas células o Qt mediu: é o que crescia com o quadrado do histórico."""

    medidas = 0

    def sizeHint(self, opcao, indice):
        self.medidas += 1
        return super().sizeHint(opcao, indice)


def test_voltar_para_a_atividade_mede_cada_celula_poucas_vezes(app, janela, mm):
    tabela = _pagina(janela).tabela
    _sair_e_voltar(app, janela)
    contador = _ContaMedidas(tabela)
    tabela.setItemDelegate(contador)
    contador.medidas = 0
    mm._arm.registrar_atividade(EventoAtividade(1_800_000_000.0, "Resident Evil 2", "Novo"))
    _sair_e_voltar(app, janela)
    assert tabela.item(0, 2).text() == "Novo"
    assert contador.medidas < 10 * _EVENTOS * tabela.columnCount()


def test_voltar_sem_novidade_nao_remonta_a_tabela(app, janela):
    tabela = _pagina(janela).tabela
    _sair_e_voltar(app, janela)
    tabela.item(0, 2).setData(Qt.ItemDataRole.UserRole, "a mesma")
    _sair_e_voltar(app, janela)
    assert tabela.rowCount() == _EVENTOS
    assert tabela.item(0, 2).data(Qt.ItemDataRole.UserRole) == "a mesma"
