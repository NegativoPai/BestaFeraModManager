"""Formatos da lista de mods (botão Exibir): grade, detalhes e lista compacta mostram a mesma coisa."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from conftest import criar_zip
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage
from PySide6.QtTest import QTest

from bestafera_modmanager.dominio.modelos import FormatoDeMods, normalizar_formatos
from bestafera_modmanager.i18n import definir_idioma
from bestafera_modmanager.ui import tema
from bestafera_modmanager.ui.executor import Executor
from bestafera_modmanager.ui.paginas.mods import FILTRO_PENDENTES, PaginaMods
from bestafera_modmanager.ui.vitrine import iniciais
from bestafera_modmanager.ui.widgets import FilaQueEmpilha, ler_capa

MODS = 8
LETRA_LARGA = 13  # px por letra: o que o texto do app ocupa quando não há fonte instalada


@pytest.fixture
def pagina(app, mm, jogo, tmp_path):
    arquivos: dict[str, bytes | str] = {}
    imagem = tmp_path / "capa.png"
    capa = QImage(1280, 720, QImage.Format.Format_RGB32)
    capa.fill(QColor("#336699"))
    assert capa.save(str(imagem))
    for i in range(MODS):
        com_capa = "screenshot=capa.png\n" if i == 0 else ""
        arquivos["m%d/modinfo.ini" % i] = "name=Mod %d\nauthor=Autor %d\nversion=1.0\n%s" % (i, i, com_capa)
        arquivos["m%d/natives/STM/a%d.tex.30" % (i, i)] = b"t%d" % i
    arquivos["m0/capa.png"] = imagem.read_bytes()
    mm.importar(jogo, criar_zip(tmp_path / "pacote.zip", arquivos))
    definir_idioma("pt_BR")
    p = PaginaMods(mm, Executor())
    p.setStyleSheet(tema.qss())
    p.resize(980, 640)
    p.definir_jogo(jogo)
    p._preencher(mm.situacao(jogo))
    p.show()
    app.processEvents()
    yield p
    p.close()


def _mostrar(app, pagina, formato):
    pagina.formatos[formato].trigger()
    app.processEvents()


def _visiveis(vitrine):
    return [vitrine.item(i) for i in range(vitrine.count()) if not vitrine.item(i).isHidden()]


def test_cada_jogo_lembra_o_seu_formato(app, pagina, mm, jogo):
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja

    outro = JogoInstalado(catalogo.por_id("re4"), jogo.pasta, Loja.STEAM)
    assert pagina.lista.currentWidget() is pagina.arvore  # quem nunca escolheu vê a lista de sempre
    _mostrar(app, pagina, FormatoDeMods.GRADE)
    assert pagina.lista.currentWidget() is pagina.vitrine
    pagina.definir_jogo(outro)
    assert pagina.lista.currentWidget() is pagina.arvore
    assert pagina.formatos[FormatoDeMods.DETALHES].isChecked()
    _mostrar(app, pagina, FormatoDeMods.COMPACTA)
    pagina.definir_jogo(jogo)
    assert pagina.vitrine.formato == FormatoDeMods.GRADE
    assert pagina.formatos[FormatoDeMods.GRADE].isChecked()
    assert mm.config().formatos_de_mods == {jogo.chave: FormatoDeMods.GRADE, outro.chave: FormatoDeMods.COMPACTA}


@pytest.mark.parametrize("dados", [None, [], "grade", 3, {"a": "mosaico"}, {"a": ["grade"]}, {"a": None}])
def test_formato_estranho_no_config_e_ignorado(arm, dados):
    assert normalizar_formatos(dados) == {}
    (arm.raiz / "config.json").write_text(json.dumps({"formatos_de_mods": dados}), encoding="utf-8")
    assert arm.carregar_config().formatos_de_mods == {}


@pytest.mark.parametrize("formato", [FormatoDeMods.GRADE, FormatoDeMods.COMPACTA])
def test_clicar_na_caixa_marca_e_clicar_fora_so_seleciona(app, pagina, formato):
    _mostrar(app, pagina, formato)
    v = pagina.vitrine
    item = v.item(2)  # 0 é o pacote
    chave, cartao = item.data(Qt.ItemDataRole.UserRole)
    area = v.visualItemRect(item)
    QTest.mouseClick(v.viewport(), Qt.MouseButton.LeftButton, pos=area.bottomRight() - QPoint(12, 8))
    assert pagina._listas_pendentes() == ([], [])
    assert pagina.nome.text().startswith(cartao.nome)
    assert pagina.arvore.currentItem() is pagina._itens[chave]

    QTest.mouseClick(v.viewport(), Qt.MouseButton.LeftButton, pos=v.caixa(area, cartao).center())
    assert pagina._listas_pendentes() == ([chave], [])
    novo = v.item(2).data(Qt.ItemDataRole.UserRole)[1]
    assert (novo.marcado, novo.estado, novo.pendente) == (Qt.CheckState.Checked, "será instalado", True)
    assert novo.icone_estado is not None
    assert v.item(0).data(Qt.ItemDataRole.UserRole)[1].marcado == Qt.CheckState.PartiallyChecked

    QTest.keyClick(v, Qt.Key.Key_Space)
    assert pagina._listas_pendentes() == ([], [])
    QTest.mouseDClick(v.viewport(), Qt.MouseButton.LeftButton, pos=area.bottomRight() - QPoint(12, 8))
    assert pagina._listas_pendentes() == ([chave], [])


def test_caixa_do_pacote_marca_todos_e_descartar_desmarca(app, pagina):
    _mostrar(app, pagina, FormatoDeMods.GRADE)
    v = pagina.vitrine
    cabecalho = v.item(0)
    alvo = v.caixa(v.visualItemRect(cabecalho), cabecalho.data(Qt.ItemDataRole.UserRole)[1]).center()
    QTest.mouseClick(v.viewport(), Qt.MouseButton.LeftButton, pos=alvo)
    assert len(pagina._listas_pendentes()[0]) == MODS
    marcados = [v.item(i).data(Qt.ItemDataRole.UserRole)[1].marcado for i in range(v.count())]
    assert set(marcados) == {Qt.CheckState.Checked}
    pagina.botao_descartar.click()
    marcados = [v.item(i).data(Qt.ItemDataRole.UserRole)[1].marcado for i in range(v.count())]
    assert set(marcados) == {Qt.CheckState.Unchecked}


def test_busca_e_filtro_valem_na_vitrine(app, pagina):
    _mostrar(app, pagina, FormatoDeMods.GRADE)
    pagina.busca.setText("mod 3")
    nomes = [i.data(Qt.ItemDataRole.UserRole)[1].nome for i in _visiveis(pagina.vitrine)]
    assert nomes[1:] == ["Mod 3"]  # o cabeçalho do pacote e o mod
    pagina.busca.setText("nada com este nome")
    assert _visiveis(pagina.vitrine) == []
    pagina.busca.clear()
    pagina.filtro.setCurrentIndex(FILTRO_PENDENTES)
    assert _visiveis(pagina.vitrine) == []


@pytest.mark.parametrize("largura", [720, 980, 1400, 2200])
@pytest.mark.parametrize("formato", [FormatoDeMods.GRADE, FormatoDeMods.COMPACTA])
def test_as_colunas_ocupam_a_largura_toda(app, pagina, formato, largura):
    """Se a conta da largura não bate com a do Qt, sobra uma coluna vazia à direita."""
    _mostrar(app, pagina, formato)
    pagina.resize(largura, 640)
    app.processEvents()
    v = pagina.vitrine
    areas = [v.visualItemRect(v.item(i)) for i in range(v.count())]
    primeira_linha = [a for a in areas[1:] if a.top() == areas[1].top()]
    esperadas = min(MODS, v.width() // areas[1].width())
    assert len(primeira_linha) == esperadas >= 2
    assert areas[1].top() > areas[0].top()  # o cabeçalho do pacote tem a linha só para ele
    assert max(a.right() for a in areas) <= v.viewport().width()


def test_capa_chega_reduzida_e_quem_nao_tem_mostra_iniciais(app, pagina):
    _mostrar(app, pagina, FormatoDeMods.GRADE)
    v = pagina.vitrine
    caminho = next(s.addon.capa for s in pagina._situacoes.values() if s.addon.capa)
    limite = time.monotonic() + 5
    while v._miniaturas.get(caminho) is None and time.monotonic() < limite:
        v.grab()
        app.processEvents()
    assert v._miniaturas[caminho].size().toTuple() == (480, 270)
    assert list(v._miniaturas) == [caminho]
    nomes = ("No Film Grain", "Lanterna", "[4K] Chuva", "Skins-Unlocker", "...", "")
    assert [iniciais(n) for n in nomes] == ["NF", "L", "4C", "SU", "", ""]


def test_capa_falsa_ou_gigante_nao_e_lida(tmp_path):
    falsa = tmp_path / "a.png"
    falsa.write_bytes(b"GIF89a isto nao e png")
    outra = tmp_path / "a.svg"
    outra.write_text("<svg/>")
    gigante = tmp_path / "b.png"
    assert QImage(4097, 1, QImage.Format.Format_RGB32).save(str(gigante))
    assert [ler_capa(c, 480) for c in (falsa, outra, gigante, tmp_path / "sumiu.png")] == [None] * 4


@pytest.mark.parametrize("idioma", ["pt_BR", "en_US", "es_419"])
def test_botoes_do_topo_cabem_na_janela_minima(app, mm, jogo, idioma):
    """O pior caso: atualização para vários mods num jogo que também tem o botão Baixar mods."""
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja

    definir_idioma(idioma)
    try:
        p = PaginaMods(mm, Executor())
        p.setStyleSheet(tema.qss())
        p.setMinimumSize(1, 1)  # como dentro da janela: quem manda no tamanho é ela, não os botões
        p.resize(980 - 260, 460)
        p.definir_jogo(JogoInstalado(catalogo.por_id("payday2"), jogo.pasta, Loja.STEAM))
        p.show()
        p.atualizar_todos.setText(p.atualizar_todos.text() or "Actualizar todos (88)...")
        p.atualizar_todos.show()
        p.atualizar_todos.setMinimumWidth(p.atualizar_todos.sizeHint().width())
        p._caber_no_topo()
        app.processEvents()
        assert p.barra_topo.minimumSizeHint().width() <= p.barra_topo.width()
        assert p.baixar_no_menu.isVisible() == p.baixar_mods.isHidden()  # sempre num lugar só
        assert p.exibir.accessibleName()
        p.resize(2000, 460)  # larga para qualquer fonte: sem fonte instalada, cada letra ocupa um quadrado
        app.processEvents()
        assert p.baixar_mods.isVisible() and p.exibir.text() and not p.baixar_no_menu.isVisible()
        p.close()
    finally:
        definir_idioma("pt_BR")


def test_botoes_sem_espaco_ficam_um_embaixo_do_outro(app):
    botoes = [QtWidgets.QPushButton(x) for x in ("Atualizar...", "Desinstalar")]
    fila = FilaQueEmpilha(botoes)
    fila.show()
    maior = max(b.minimumSizeHint().width() for b in botoes)
    for largura, empilhados in ((1000, False), (maior + 5, True), (1000, False)):
        fila.setFixedWidth(largura)
        app.processEvents()
        assert (botoes[0].y() < botoes[1].y()) is empilhados
        assert all(b.geometry().right() < fila.width() for b in botoes)
    fila.setFixedWidth(maior + 5)
    botoes[0].hide()  # sozinho, não precisa empilhar
    app.processEvents()
    assert botoes[1].height() <= botoes[1].sizeHint().height()
    fila.close()


def test_topo_encolhe_uma_peca_de_cada_vez(app, mm, jogo):
    """Ordem: Exibir, Baixar mods, Atualizar todos; "Baixar mods" só vai para o menu Mais no fim."""
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja

    p = PaginaMods(mm, Executor())
    p.setStyleSheet(tema.qss())
    p.definir_jogo(JogoInstalado(catalogo.por_id("payday2"), jogo.pasta, Loja.STEAM))
    p.show()
    p._com_atualizacao = 88
    p.atualizar_todos.show()
    etapas = []
    for largura in range(1800, 300, -5):
        p.setMinimumSize(1, 1)
        p.resize(largura, 460)
        app.processEvents()
        etapa = (
            bool(p.exibir.text()),
            bool(p.baixar_mods.text()),
            "..." in p.atualizar_todos.text(),
            p.baixar_mods.isVisible(),
        )
        assert p.baixar_no_menu.isVisible() is not etapa[3]  # sempre num lugar só
        if not etapas or etapas[-1] != etapa:
            etapas.append(etapa)
    assert etapas == [
        (True, True, True, True),
        (False, True, True, True),
        (False, False, True, True),
        (False, False, False, True),
        (False, False, False, False),
    ]
    assert p.baixar_mods.accessibleName() and p.baixar_mods.toolTip() and not p.baixar_mods.icon().isNull()
    p.close()


def test_selos_e_botoes_nao_empurram_a_lista_sobre_os_detalhes(app, mm):
    p = PaginaMods(mm, Executor())
    p.setStyleSheet(tema.qss())
    p.setMinimumSize(1, 1)
    p.pilha.setCurrentWidget(p.divisor)
    for selo, texto in ((p.selo_estado, "será instalado"), (p.selo_dll, "12 DLLs"), (p.selo_lua, "12 scripts Lua")):
        selo.definir(texto)
    p.botao_atualizar.show()
    p.botao_desinstalar.show()
    p.show()
    p.resize(980 - 260, 460)
    app.processEvents()
    categorias, lista, detalhes = (p.divisor.widget(i).geometry() for i in range(3))
    assert categorias.right() < lista.left() and lista.right() < detalhes.left()
    assert detalhes.right() < p.divisor.width()
    assert all(s.geometry().right() < p.selos.width() for s in (p.selo_estado, p.selo_dll, p.selo_lua))
    p.close()


@pytest.mark.parametrize("idioma", ["pt_BR", "en_US", "es_419"])
def test_topo_cabe_na_janela_minima_com_letra_larga(app, mm, jogo, idioma):
    """Sem fonte instalada, como no Qt offscreen do Windows, cada letra ocupa um quadrado inteiro."""
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja

    definir_idioma(idioma)
    try:
        p = PaginaMods(mm, Executor())
        p.setStyleSheet(tema.qss())
        p.show()
        letra = QFontMetrics(p.busca.font()).horizontalAdvance("Atualizar") / len("Atualizar")
        falta = max(0, round(LETRA_LARGA - letra))
        p.setStyleSheet(tema.qss() + "* { letter-spacing: %dpx; }" % falta)
        p.definir_jogo(JogoInstalado(catalogo.por_id("payday2"), jogo.pasta, Loja.STEAM))
        p._com_atualizacao = 88
        p.atualizar_todos.show()
        p.resize(980 - 260, 460)
        app.processEvents()
        assert p.width() == 980 - 260  # os botões não seguram a largura da página
        assert p.barra_topo.minimumSizeHint().width() <= p.barra_topo.width()
        assert p.atualizar_todos.text() == "(88)" and not p.atualizar_todos.icon().isNull()
        assert "88" in p.atualizar_todos.accessibleName() and len(p.atualizar_todos.accessibleName()) > 10
        p.resize(2400, 460)
        app.processEvents()
        assert p.atualizar_todos.text() == p.atualizar_todos.accessibleName()
        assert p.atualizar_todos.icon().isNull()
        p.close()
    finally:
        definir_idioma("pt_BR")


@pytest.mark.parametrize("formato", [FormatoDeMods.GRADE, FormatoDeMods.COMPACTA])
def test_mod_sem_cabecalho_tem_tudo_no_proprio_menu(app, mm, jogo, tmp_path, monkeypatch, formato):
    """Sem a linha do pacote, instalar, desinstalar e tirar da biblioteca precisam estar no mod."""
    from bestafera_modmanager.ui.paginas import mods as pagina_mods

    mm.importar(jogo, criar_zip(tmp_path / "Skins-Unlocker.zip", {"reframework/autorun/s.lua": "--"}))
    p = PaginaMods(mm, Executor())
    p.definir_jogo(jogo)
    menus: list[list[str]] = []

    class Menu(QtWidgets.QMenu):
        def exec(self, *_a):
            menus.append([a.text() for a in self.actions()])

    p.show()
    _mostrar(app, p, formato)
    monkeypatch.setattr(pagina_mods, "QMenu", Menu)
    for instalado in (False, True):
        p._preencher(mm.situacao(jogo))
        app.processEvents()
        p._menu_da_vitrine(p.vitrine.visualItemRect(p.vitrine.item(0)).center())
        textos = menus.pop()
        assert ("Desinstalar agora..." if instalado else "Instalar agora...") in textos
        assert {"Abrir pasta do pacote", "Tirar o pacote da biblioteca..."} <= set(textos)
        p.vitrine.setCurrentRow(0)
        assert p.botao_desinstalar.isVisible() is instalado
        mm.instalar(jogo, p.vitrine.chave_em(p.vitrine.item(0)))
    p.close()


@pytest.mark.parametrize("formato", [FormatoDeMods.GRADE, FormatoDeMods.COMPACTA])
def test_pacotes_de_um_mod_ficam_lado_a_lado(app, pagina, mm, jogo, tmp_path, formato):
    """O comum é um zip por mod. Com um cabeçalho para cada um, a grade virava uma coluna só."""
    for i in range(5):
        mm.importar(jogo, criar_zip(tmp_path / ("solto %d.zip" % i), {"reframework/autorun/s%d.lua" % i: "--"}))
    pagina._preencher(mm.situacao(jogo))
    _mostrar(app, pagina, formato)
    v = pagina.vitrine
    cartoes = [v.item(i).data(Qt.ItemDataRole.UserRole)[1] for i in range(v.count())]
    assert [c.nome for c in cartoes[:5]] == ["solto %d" % i for i in range(5)]
    assert [c.pacote for c in cartoes] == [False] * 5 + [True] + [False] * MODS  # só o pacote com vários
    na_arvore = [pagina.arvore.topLevelItem(i) for i in range(pagina.arvore.topLevelItemCount())]
    assert [(i.text(0), i.childCount()) for i in na_arvore[:5]] == [("solto %d" % i, 0) for i in range(5)]
    assert [i.childCount() for i in na_arvore[5:]] == [MODS]
    areas = [v.visualItemRect(v.item(i)) for i in range(5)]
    assert areas[0].top() == areas[1].top() and areas[0].right() < areas[1].left()

    chave = v.chave_em(v.item(0))
    pagina._marcar_da_vitrine(chave)
    assert pagina._listas_pendentes() == ([chave], [])


@pytest.mark.parametrize(("largura", "altura", "inteira"), [(600, 900, True), (800, 800, True), (1280, 720, False)])
def test_capa_em_pe_aparece_inteira(app, pagina, largura, altura, inteira):
    """O topo da imagem é vermelho e o resto azul: cortada pelo meio, uma capa em pé perderia o vermelho."""
    from bestafera_modmanager.ui.vitrine import Cartao

    imagem = QImage(largura, altura, QImage.Format.Format_RGB32)
    imagem.fill(QColor("#0000ff"))
    for x in range(largura):
        for y in range(altura // 10):
            imagem.setPixelColor(x, y, QColor("#ff0000"))
    _mostrar(app, pagina, FormatoDeMods.GRADE)
    v = pagina.vitrine
    caminho = pagina.mm.pasta_do_pacote(pagina.jogo, "x") / "a.png"
    v.preencher([("a", Cartao("A", Qt.CheckState.Unchecked, capa=caminho))])
    v._miniaturas[caminho] = imagem
    app.processEvents()
    foto = v.viewport().grab().toImage()
    area = v.visualItemRect(v.item(0))
    escala = foto.devicePixelRatio()
    capa = round((area.width() - 16) * 9 / 16)
    meio, topo = area.center().x(), area.top() + 8
    assert foto.pixelColor(round(meio * escala), round((topo + 2) * escala)).red() > 200
    assert foto.pixelColor(round(meio * escala), round((topo + capa - 3) * escala)).blue() > 200
    beirada = foto.pixelColor(round((area.right() - 11) * escala), round((topo + capa // 2) * escala))
    assert (beirada.blue() < 150) is inteira  # do lado da imagem inteira sobra o fundo escurecido


def test_tela_com_mais_capas_que_o_limite_nao_rele_sem_parar(app, tmp_path, monkeypatch):
    """Descartar uma capa que está na tela faria a pintura pedir a leitura dela outra vez, para sempre."""
    from bestafera_modmanager.ui import vitrine as modulo

    lidas: list[Path] = []
    monkeypatch.setattr(modulo, "_MAX_MINIATURAS", 5)
    monkeypatch.setattr(modulo, "ler_capa", lambda caminho, _largura: lidas.append(caminho))
    v = modulo.Vitrine()
    v.resize(1200, 900)
    v.preencher(
        [(str(i), modulo.Cartao("M", Qt.CheckState.Unchecked, capa=tmp_path / ("%d.png" % i))) for i in range(30)]
    )
    v.show()
    for _ in range(400):
        app.processEvents()
    assert len(lidas) == 30
    v.close()
