"""Temas e cor de destaque: legíveis em toda combinação, e estado que não depende só da cor."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import Qt

from bestafera_modmanager.dominio import catalogo
from bestafera_modmanager.dominio.modelos import Configuracao, JogoInstalado, Loja
from bestafera_modmanager.ui import tema

AA = 4.5


def _combinacoes():
    for nome_tema in tema.TEMAS:
        for cor in (tema.COR_DO_TEMA, *tema.DESTAQUES):
            yield nome_tema, cor, ""
        for jogo in tema.CORES_POR_JOGO:
            yield nome_tema, tema.COR_DO_JOGO, jogo


@pytest.mark.parametrize(("nome_tema", "cor", "jogo"), list(_combinacoes()))
def test_toda_combinacao_e_legivel(nome_tema, cor, jogo):
    tema.definir(nome_tema, cor, jogo)
    for superficie in (tema.FUNDO, tema.PAINEL, tema.ELEVADO):
        assert tema.contraste(tema.DESTAQUE, superficie) >= AA  # links, aba e texto na cor de destaque
        assert tema.contraste(tema.TEXTO_APAGADO, superficie) >= AA
        assert tema.contraste(tema.TEXTO_FRACO, superficie) >= AA
    for fundo in (tema.DESTAQUE, tema.DESTAQUE_HOVER):
        assert tema.contraste(tema.SOBRE_DESTAQUE, fundo) >= AA  # texto do botão principal
    assert tema.contraste(tema.TEXTO, tema.DESTAQUE_FUNDO) >= AA  # linha selecionada
    assert tema.contraste(tema.TEXTO_SOBRE_CAPA, tema.DESTAQUE_FUNDO) >= AA  # a loja do jogo selecionado


def test_todo_jogo_do_catalogo_tem_cor():
    principais = {j.id for j in catalogo.JOGOS if j.id not in catalogo.VERSOES}
    assert principais == set(tema.CORES_POR_JOGO)


def test_versao_do_mesmo_jogo_tem_a_mesma_cor():
    tema.definir("grafite", tema.COR_DO_JOGO, "payday2")
    cor = tema.DESTAQUE
    assert not tema.definir("grafite", tema.COR_DO_JOGO, "payday2_legacy")  # nada a redesenhar
    assert cor == tema.DESTAQUE


def test_sem_jogo_vale_a_cor_do_tema():
    tema.definir("neon", tema.COR_DO_JOGO)
    assert tema.TEMAS["neon"].destaque == tema.DESTAQUE


def test_config_de_antes_mantem_a_cor_escolhida(arm):
    """Quem já usava o app tem a cor gravada e nenhum tema: nada muda para essa pessoa."""
    (arm.raiz / "config.json").write_text('{"cor_destaque": "azul"}', encoding="utf-8")
    config = arm.carregar_config()
    assert config == Configuracao(cor_destaque="azul")
    tema.definir(config.tema, config.cor_destaque, "re4")
    assert tema.DESTAQUES["azul"][0] == tema.DESTAQUE


def test_janela_troca_a_cor_com_o_jogo_e_respeita_a_cor_fixa(app, mm, tmp_path, monkeypatch):
    from bestafera_modmanager.ui.janela import JanelaPrincipal

    monkeypatch.setattr(mm, "reframework_downloads", lambda _jogo: [])
    jogos = [JogoInstalado(catalogo.por_id(i), tmp_path / i, Loja.STEAM) for i in ("cyberpunk2077", "re4")]
    for jogo in jogos:
        jogo.pasta.mkdir()
    janela = JanelaPrincipal(mm)
    janela.executor._pool.waitForDone(5000)
    app.processEvents()
    janela._mostrar_jogos(jogos, selecionar=jogos[0].chave)
    assert tema.CORES_POR_JOGO["cyberpunk2077"] == tema.DESTAQUE
    assert tema.DESTAQUE in janela.styleSheet()
    janela._mostrar_jogos(jogos, selecionar=jogos[1].chave)
    assert tema.CORES_POR_JOGO["re4"] == tema.DESTAQUE
    assert tema.DESTAQUE in janela.styleSheet()
    # cor fixa nas Configurações: vale na hora e não muda mais com o jogo
    config = janela.config
    config.combo_cor.setCurrentIndex(config.combo_cor.findData("roxo"))
    assert tema.DESTAQUES["roxo"][0] in janela.styleSheet()
    janela._mostrar_jogos(jogos, selecionar=jogos[0].chave)
    assert tema.DESTAQUES["roxo"][0] == tema.DESTAQUE
    # escolher um tema traz a cor dele no lugar da fixa
    config.combo_tema.setCurrentIndex(config.combo_tema.findData("cofre"))
    assert config.combo_cor.currentData() == tema.COR_DO_TEMA
    assert (mm.config().tema, mm.config().cor_destaque) == ("cofre", tema.COR_DO_TEMA)
    assert tema.TEMAS["cofre"].fundo in janela.styleSheet()
    # quem acompanha o jogo continua acompanhando ao trocar de tema
    config.combo_cor.setCurrentIndex(config.combo_cor.findData(tema.COR_DO_JOGO))
    config.combo_tema.setCurrentIndex(config.combo_tema.findData("neon"))
    assert mm.config().cor_destaque == tema.COR_DO_JOGO
    janela.close()


def test_cada_estado_tem_uma_forma_propria(app):
    """Pintados da mesma cor, os ícones ainda precisam ser diferentes entre si."""
    from bestafera_modmanager.ui.widgets import icone_colorido

    arquivos = ["mais.svg", *("estado_%s.svg" % e for e in ("ok", "aviso", "erro", "remover", "atualizar"))]
    desenhos = []
    for arquivo in arquivos:
        icone = icone_colorido(arquivo, "#ffffff", 12)
        assert not icone.isNull(), arquivo
        desenhos.append(icone.pixmap(12, 12).toImage())
    for i, um in enumerate(desenhos):
        assert all(um != outro for outro in desenhos[i + 1 :]), arquivos[i]


def test_o_que_entra_e_o_que_sai_nao_dependem_da_cor_do_jogo(app, mm, jogo, tmp_path):
    from conftest import criar_zip

    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.mods import PaginaMods

    for nome in ("entra", "sai"):
        mm.importar(jogo, criar_zip(tmp_path / (nome + ".zip"), {"reframework/autorun/%s.lua" % nome: "--"}))
    situacoes = mm.situacao(jogo)
    sai = next(s for s in situacoes if s.pacote.nome == "sai")
    mm.instalar(jogo, sai.chave)
    tema.definir("grafite", tema.COR_DO_JOGO, "re4")  # destaque vermelho
    pagina = PaginaMods(mm, Executor())
    pagina.definir_jogo(jogo)
    pagina._preencher(mm.situacao(jogo))
    linhas = {}
    for i in range(pagina.arvore.topLevelItemCount()):
        item = pagina.arvore.topLevelItem(i)
        pagina._duplo_clique(item, 0)
        linhas[item.text(3)] = item
    assert set(linhas) == {"será instalado", "será removido"}
    assert linhas["será instalado"].foreground(3).color().name() == tema.TEXTO
    assert linhas["será removido"].foreground(3).color().name() == tema.ERRO
    assert all(not item.icon(3).isNull() for item in linhas.values())


def test_trilho_da_rolagem_nao_fica_pontilhado(app):
    """O estilo do Windows pinta o trilho com um xadrez quando o QSS não diz nada sobre ele."""
    barra = QtWidgets.QScrollBar(Qt.Orientation.Vertical)
    estilo = QtWidgets.QStyleFactory.create("Windows")
    barra.setStyle(estilo)
    barra.setStyleSheet(tema.qss())
    barra.setRange(0, 100)
    barra.resize(10, 200)
    foto = barra.grab().toImage()
    trilho = {foto.pixelColor(x, y).rgba() for x in range(3, 7) for y in range(150, 190)}
    assert len(trilho) == 1
    barra.close()
