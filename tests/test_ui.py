"""Fumaça da interface (Qt sem janela): monta tudo em cada idioma e garante texto puro."""

from __future__ import annotations

import itertools
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from conftest import esperar
from PySide6 import QtGui
from PySide6.QtCore import Qt

from bestafera_modmanager.dominio import catalogo
from bestafera_modmanager.i18n import definir_idioma


def test_texto_de_mod_nunca_vira_html(app):
    from bestafera_modmanager.ui.widgets import Selo, dica_segura, rotulo

    assert rotulo("<img src=x>").textFormat() == Qt.TextFormat.PlainText
    assert Selo("<b>x</b>").textFormat() == Qt.TextFormat.PlainText
    assert "<img" not in dica_segura("<img src=x>")


@pytest.mark.parametrize("idioma", ["pt_BR", "en_US", "es_419"])
def test_janela_monta_em_cada_idioma(app, mm, jogo, idioma, zip_modinfo, monkeypatch):
    from bestafera_modmanager.ui.janela import JanelaPrincipal
    from bestafera_modmanager.ui.previa import DialogoPrevia

    monkeypatch.setattr(mm, "reframework_downloads", lambda _jogo: [])  # teste nunca usa a internet
    try:
        definir_idioma(idioma)
        mm.importar(jogo, zip_modinfo)
        janela = JanelaPrincipal(mm)
        for i in range(janela.abas.count()):
            janela.abas.setCurrentIndex(i)
            app.processEvents()
        janela.executor._pool.waitForDone(5000)
        app.processEvents()
        chaves = [s.chave for s in mm.situacao(jogo)]
        DialogoPrevia(mm.prever(jogo, chaves, []), janela)
        janela.close()
    finally:
        definir_idioma("pt_BR")


def test_links_so_para_sites_permitidos():
    from bestafera_modmanager.ui.widgets import link_permitido

    assert link_permitido("https://github.com/NegativoPai/BestaFeraModManager")
    assert link_permitido("https://www.virustotal.com/gui/file/abc")
    assert not link_permitido("http://github.com/x")
    assert not link_permitido("https://github.com.evil.example/x")
    assert not link_permitido("file:///C:/Windows/system32/calc.exe")


def test_aba_frameworks_sem_botoes_onde_o_app_nao_instala(app, mm, tmp_path):
    """Atomic Heart: o UE4SS é instalado à mão, então a aba só explica e oferece o link."""
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.frameworks import PaginaFrameworks

    jogo = JogoInstalado(catalogo.por_id("atomicheart"), tmp_path / "ah", Loja.STEAM)
    (jogo.pasta / "AtomicHeart" / "Binaries" / "Win64").mkdir(parents=True)
    pagina = PaginaFrameworks(mm, Executor())
    pagina.definir_jogo(jogo)
    pagina.atualizar()
    assert pagina.instalar.isHidden() and pagina.desinstalar.isHidden()
    assert not pagina.aviso.isVisibleTo(pagina)  # explicação curta na lista, sem aviso grande
    assert "versão da comunidade" in pagina.lista.item(0).text()
    assert pagina.projeto.text() == "Abrir o site oficial"


def test_link_de_framework_que_o_app_nao_instala_abre():
    """Framework que o app não instala só serve se o botão levar mesmo à página oficial dele."""
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.nucleo import frameworks
    from bestafera_modmanager.ui.widgets import link_permitido

    links = [
        fw.link_nao_serve for jogo in catalogo.JOGOS for fw in frameworks.frameworks_do_jogo(jogo) if fw.link_nao_serve
    ]
    assert links  # o Atomic Heart tem um
    assert all(link_permitido(link) for link in links)


@pytest.mark.parametrize("idioma", ["pt_BR", "en_US", "es_419"])
def test_traducao_do_qt_carrega(app, idioma):
    from bestafera_modmanager.ui import traducao_qt

    try:
        definir_idioma(idioma)
        traducao_qt.instalar(app)
        esperado = idioma != "en_US"  # o inglês é o texto original do Qt
        assert (traducao_qt._ativo is not None) == esperado
    finally:
        definir_idioma("pt_BR")
        traducao_qt.instalar(app)


def _dialogo_desinstalacao(mm, jogo, pasta_jogo, tmp_path):
    from conftest import criar_zip

    from bestafera_modmanager.ui.desinstalacao import DialogoDesinstalacao

    original = pasta_jogo / "reframework/autorun/a.lua"
    original.parent.mkdir(parents=True, exist_ok=True)
    original.write_text("ORIGINAL")
    mm.importar(jogo, criar_zip(tmp_path / "m.zip", {"reframework/autorun/a.lua": "MOD"}))
    mm.instalar(jogo, mm.situacao(jogo)[0].chave)
    return DialogoDesinstalacao(mm, mm.instalado_nos_jogos()), original


def test_desinstalacao_restaurar_libera_apagar(app, mm, jogo, pasta_jogo, tmp_path):
    from bestafera_modmanager.aplicacao import SaidaDesinstalacao

    dialogo, original = _dialogo_desinstalacao(mm, jogo, pasta_jogo, tmp_path)
    assert dialogo.saida == SaidaDesinstalacao.MANTER_DADOS  # fechar sem escolher não apaga nada
    dialogo._restaurar()
    assert dialogo.saida == SaidaDesinstalacao.APAGAR_DADOS
    assert original.read_text() == "ORIGINAL"


def test_manter_os_mods_guarda_os_dados_e_a_nova_instalacao_reconhece(app, arm, mm, jogo, pasta_jogo, tmp_path):
    """Apagar os dados aqui fazia o app instalado de novo ver os próprios mods como de outro
    gerenciador, e os arquivos originais do jogo se perdiam."""
    from bestafera_modmanager.aplicacao import ModManager, SaidaDesinstalacao
    from bestafera_modmanager.infra.armazenamento import Armazenamento
    from bestafera_modmanager.nucleo import mods_de_fora

    dialogo, original = _dialogo_desinstalacao(mm, jogo, pasta_jogo, tmp_path)
    assert str(arm.raiz) in dialogo.explicacao.text()  # diz onde os dados ficam
    dialogo.botoes.itemAt(1).widget().click()
    assert dialogo.saida == SaidaDesinstalacao.MANTER_MODS

    de_novo = Armazenamento(arm.raiz)
    assert mods_de_fora.procurar(jogo, de_novo.carregar_estado(jogo)) == []
    outro = ModManager(de_novo)
    outro.desinstalar(jogo, outro.situacao(jogo)[0].chave)
    assert original.read_text() == "ORIGINAL"


def test_previa_mostra_a_frase_inteira_nas_tres_linguas(app, mm, jogo, pasta_jogo, tmp_path):
    from conftest import criar_zip
    from PySide6.QtWidgets import QTreeWidget

    from bestafera_modmanager.ui.previa import DialogoPrevia

    original = pasta_jogo / "natives/STM/a.tex"
    original.parent.mkdir(parents=True)
    original.write_text("ORIGINAL")
    mm.importar(jogo, criar_zip(tmp_path / "m.zip", {"natives/STM/a.tex": "MOD"}))
    try:
        for idioma in ("pt_BR", "en_US", "es_419"):
            definir_idioma(idioma)
            dialogo = DialogoPrevia(mm.prever(jogo, [mm.situacao(jogo)[0].chave], []))
            dialogo.show()
            arvore = dialogo.findChild(QTreeWidget)
            assert arvore.columnWidth(1) >= arvore.sizeHintForColumn(1)
            dialogo.close()
            alinhamento = arvore.model().headerData(3, Qt.Orientation.Horizontal, Qt.ItemDataRole.TextAlignmentRole)
            assert Qt.AlignmentFlag(alinhamento) & Qt.AlignmentFlag.AlignVCenter  # na altura dos outros títulos
    finally:
        definir_idioma("pt_BR")


def test_desinstalacao_com_falha_oferece_tentar_de_novo(app, mm, jogo, pasta_jogo, tmp_path, monkeypatch):
    from bestafera_modmanager.aplicacao import ModManager, SaidaDesinstalacao

    dialogo, original = _dialogo_desinstalacao(mm, jogo, pasta_jogo, tmp_path)

    def jogo_aberto(*_args, **_kwargs):
        raise OSError("arquivo em uso")

    monkeypatch.setattr(ModManager, "aplicar", jogo_aberto)
    dialogo._restaurar()
    textos = [dialogo.botoes.itemAt(i).widget().text() for i in range(1, dialogo.botoes.count())]
    assert len(textos) == 3 and dialogo.saida == SaidaDesinstalacao.MANTER_DADOS
    assert original.read_text() == "MOD"


def test_diagnostico_e_de_cada_jogo(app, mm, arm, jogo, tmp_path):
    """Trocar de jogo mostra o diagnóstico do outro; voltar mostra o do primeiro; resultado atrasado
    de um jogo nunca aparece no outro."""
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import Gravidade, JogoInstalado, Loja, Verificacao
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.diagnostico import PaginaDiagnostico

    outro = JogoInstalado(catalogo.por_id("re3"), tmp_path / "re3", Loja.STEAM)
    pagina = PaginaDiagnostico(mm, Executor())

    def titulos() -> list[str]:
        app.processEvents()
        cartoes = (pagina.lista_cartoes.itemAt(i).widget() for i in range(pagina.lista_cartoes.count()))
        rotulos = (r for w in cartoes if w is not None for r in w.findChildren(QtWidgets.QLabel))
        return [r.text() for r in rotulos if r.property("verificacao")]

    def resultado(texto: str) -> tuple:
        return ([Verificacao(texto, Gravidade.OK, "")], [])

    pagina.definir_jogo(jogo)
    pagina._guardar(jogo, resultado("do RE2"))
    assert titulos() == ["do RE2"]

    pagina.definir_jogo(outro)
    assert "do RE2" not in titulos()  # nada do jogo anterior
    pagina._guardar(jogo, resultado("RE2 atrasado"))  # verificação do RE2 que terminou depois da troca
    assert "RE2 atrasado" not in titulos()
    pagina._guardar(outro, resultado("do RE3"))
    assert titulos() == ["do RE3"]

    pagina.definir_jogo(jogo)
    assert titulos() == ["RE2 atrasado"]  # volta com o último diagnóstico do RE2
    pagina.definir_jogo(outro)
    assert titulos() == ["do RE3"]


def test_aba_mods_categorias_duplo_clique_e_desinstalar(app, mm, jogo, pasta_jogo, tmp_path, monkeypatch):
    from conftest import criar_zip

    from bestafera_modmanager.ui import dialogos
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.mods import PaginaMods

    mm.importar(jogo, criar_zip(tmp_path / "script.zip", {"reframework/autorun/a.lua": "--"}))
    mm.importar(jogo, criar_zip(tmp_path / "roupa.zip", {"natives/STM/ch/a.tex.30": b"t"}))
    executor = Executor()
    pagina = PaginaMods(mm, executor)
    pagina.definir_jogo(jogo)
    pagina.atualizar()
    esperar(app, executor)

    nomes = [pagina.categorias.item(i).text() for i in range(pagina.categorias.count())]
    assert nomes == ["Todos (2)", "Scripts (1)", "Texturas (1)"]
    pagina.categorias.setCurrentRow(1)  # só Scripts
    visiveis = [
        pagina.arvore.topLevelItem(i).text(0)
        for i in range(pagina.arvore.topLevelItemCount())
        if not pagina.arvore.topLevelItem(i).isHidden()
    ]
    assert visiveis == ["script"]

    addon = pagina.arvore.topLevelItem(0)
    pagina._duplo_clique(addon, 0)
    assert pagina._listas_pendentes()[0] == [addon.data(0, Qt.ItemDataRole.UserRole)]
    pagina._duplo_clique(addon, 0)
    assert pagina._listas_pendentes() == ([], [])

    chave = addon.data(0, Qt.ItemDataRole.UserRole)
    mm.instalar(jogo, chave)
    pagina.atualizar()
    esperar(app, executor)
    perguntas: list[str] = []
    monkeypatch.setattr(dialogos, "confirmar", lambda _pai, pergunta, **_k: perguntas.append(pergunta) or True)
    pagina._desinstalar([chave], "script")
    esperar(app, executor)
    assert perguntas and "script" in perguntas[0]
    assert not any(s.instalado for s in mm.situacao(jogo))


def test_configuracoes_mostram_espaco_e_salvam(app, mm, monkeypatch):
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.configuracoes import PaginaConfiguracoes

    executor = Executor()
    pagina = PaginaConfiguracoes(mm, executor)
    pagina.atualizar()
    esperar(app, executor)
    assert "MB" in pagina.uso.text() or "KB" in pagina.uso.text() or "B" in pagina.uso.text()
    pagina.combo_cor.setCurrentIndex(pagina.combo_cor.findData("rosa"))
    pagina.combo_jogar.setCurrentIndex(pagina.combo_jogar.findData("minimizar"))
    pagina.combo_escala.setCurrentIndex(pagina.combo_escala.findData(110))
    config = mm.config()
    assert (config.cor_destaque, config.ao_jogar, config.escala) == ("rosa", "minimizar", 110)


def test_atualizar_todos_aparece_so_com_atualizacao(app, mm, jogo, tmp_path, monkeypatch):
    from conftest import criar_zip

    from bestafera_modmanager.ui.janela import JanelaPrincipal

    monkeypatch.setattr(mm, "reframework_downloads", lambda _jogo: [])
    modinfo = "MeuMod/modinfo.ini"
    mm.importar(
        jogo,
        criar_zip(
            tmp_path / "Mod-5-1-0-1700000000.zip",
            {modinfo: "name=M\nversion=1", "MeuMod/reframework/autorun/a.lua": "1"},
        ),
    )
    [s] = mm.situacao(jogo)
    mm.instalar(jogo, s.chave)
    janela = JanelaPrincipal(mm)
    janela.executor._pool.waitForDone(5000)
    app.processEvents()
    assert janela.mods.atualizar_todos.isHidden()
    mm.importar(
        jogo,
        criar_zip(
            tmp_path / "Mod-5-1-1-1800000000.zip",
            {modinfo: "name=M\nversion=2", "MeuMod/reframework/autorun/a.lua": "2"},
        ),
    )
    janela.mods.atualizar()
    janela.executor._pool.waitForDone(5000)
    app.processEvents()
    assert not janela.mods.atualizar_todos.isHidden()
    assert "(1)" in janela.mods.atualizar_todos.text()
    janela.close()


def test_diagnostico_junta_o_que_passou_e_destaca_problemas(app, mm, jogo):
    from bestafera_modmanager.dominio.modelos import Gravidade, Verificacao
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.diagnostico import PaginaDiagnostico

    pagina = PaginaDiagnostico(mm, Executor())
    pagina.definir_jogo(jogo)
    checagens = [
        Verificacao("ok 1", Gravidade.OK, "detalhe 1"),
        Verificacao("problema", Gravidade.AVISO, ""),
        Verificacao("ok 2", Gravidade.OK, ""),
    ]
    pagina._guardar(jogo, (checagens, []))
    cartoes = [pagina.lista_cartoes.itemAt(i).widget() for i in range(pagina.lista_cartoes.count())]
    cartoes = [c for c in cartoes if c is not None]
    assert len(cartoes) == 2  # o problema sozinho em cima, os dois OK juntos num cartão só
    textos = [[r.text() for r in c.findChildren(QtWidgets.QLabel) if r.text()] for c in cartoes]
    assert textos[0] == ["problema"]
    assert textos[1][1:] == ["ok 1", "ok 2"]
    ok_1 = next(r for r in cartoes[1].findChildren(QtWidgets.QLabel) if r.text() == "ok 1")
    assert ok_1.toolTip()  # o detalhe fica na dica


def test_lateral_agrupa_por_serie_quando_ha_muitos_jogos(app, mm, arm, jogo, tmp_path, monkeypatch):
    """Com 5 jogos ou mais, a lista ganha cabeçalhos de série (que não são selecionáveis) e a seleção
    continua apontando para o jogo certo, mesmo com as linhas extras."""
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja
    from bestafera_modmanager.ui.janela import AGRUPAR_A_PARTIR_DE, JanelaPrincipal

    monkeypatch.setattr(mm, "reframework_downloads", lambda _jogo: [])
    ids = ["dmc5", "mhwilds", "re4", "sf6", "re3"]
    assert len(ids) + 1 >= AGRUPAR_A_PARTIR_DE
    outros = [JogoInstalado(catalogo.por_id(i), tmp_path / i, Loja.STEAM) for i in ids]
    arm.salvar_jogos([jogo, *outros])
    janela = JanelaPrincipal(mm)
    lista = janela.lista_jogos
    linhas = [lista.item(i) for i in range(lista.count())]
    cabecalhos = [it.text() for it in linhas if janela._indice(it) == -1]
    assert cabecalhos == ["Resident Evil", "Monster Hunter", "Outros jogos"]
    assert all(not it.flags() & Qt.ItemFlag.ItemIsSelectable for it in linhas if janela._indice(it) == -1)
    nomes = [it.text() for it in linhas if janela._indice(it) != -1]
    assert nomes == [
        "Resident Evil 2",
        "Resident Evil 3",
        "Resident Evil 4",
        "Monster Hunter Wilds",
        "Devil May Cry 5",
        "Street Fighter 6",
    ]
    alvo = next(it for it in linhas if it.text() == "Devil May Cry 5")
    lista.setCurrentItem(alvo)
    app.processEvents()
    assert janela._jogo_atual().id == "dmc5" and janela.titulo.text() == "Devil May Cry 5"
    janela.close()


def test_lateral_sem_cabecalho_com_poucos_jogos(app, mm, jogo, monkeypatch):
    from bestafera_modmanager.ui.janela import JanelaPrincipal

    monkeypatch.setattr(mm, "reframework_downloads", lambda _jogo: [])
    janela = JanelaPrincipal(mm)
    lista = janela.lista_jogos
    assert lista.count() == 1 and janela._indice(lista.item(0)) == 0
    assert janela._jogo_atual() == jogo
    janela.close()


def test_aba_frameworks_so_no_cyberpunk_e_lista_na_ordem(app, mm, jogo, tmp_path, monkeypatch):
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.frameworks import PaginaFrameworks

    cp = JogoInstalado(catalogo.por_id("cyberpunk2077"), tmp_path / "cp", Loja.STEAM)
    (cp.pasta / "bin" / "x64").mkdir(parents=True)
    pagina = PaginaFrameworks(mm, Executor())
    assert not pagina.aplica_a(jogo) and not pagina.aplica_a(None)  # RE Engine tem a aba REFramework
    assert pagina.aplica_a(cp)

    pagina.definir_jogo(cp)
    pagina.atualizar()
    textos = [pagina.lista.item(i).text() for i in range(pagina.lista.count())]
    assert [t.split("  ·  ")[0] for t in textos] == [
        "Cyber Engine Tweaks",
        "RED4ext",
        "redscript",
        "ArchiveXL",
        "TweakXL",
        "Codeware",
    ]
    assert "Precisa também de: RED4ext, redscript" in textos[3]
    # CET suspenso (Defender): aparece na lista, com o motivo no aviso e sem deixar instalar
    pagina.lista.setCurrentRow(0)
    assert pagina.aviso.isVisibleTo(pagina) and "Suspenso" in pagina.aviso_texto.text()
    assert not pagina.instalar.isEnabled()
    pagina.lista.setCurrentRow(1)
    assert not pagina.aviso.isVisibleTo(pagina) and pagina.instalar.isEnabled()
    pagina.lista.setCurrentRow(0)
    assert not pagina.instalar.isEnabled() and not pagina.desinstalar.isEnabled()
    pagina.lista.setCurrentRow(1)
    assert pagina.instalar.isEnabled() and not pagina.desinstalar.isEnabled()  # nada instalado por aqui

    pedidos = []
    monkeypatch.setattr(mm, "framework_ultima_versao", lambda _j, fw_id: pedidos.append(fw_id) or 1 / 0)
    monkeypatch.setattr("bestafera_modmanager.ui.dialogos.erro", lambda *_a: pedidos.append("erro"))
    pagina.lista.setCurrentRow(1)
    pagina._consultar()
    esperar(app, pagina.executor)
    assert pedidos == ["red4ext", "erro"]  # falha de rede vira mensagem, nunca instala


# Regra para todo jogo novo de outro motor: nada da RE Engine aparece na tela dele.
_SO_DO_RE_ENGINE = ("REFramework", "natives/", "modinfo.ini", "dinput8")


def _textos_visiveis(janela) -> list[str]:
    """Textos e dicas das abas visíveis (rótulos, botões, itens de lista e ações de menu)."""
    textos = [janela.titulo.text(), janela.subtitulo.text(), janela.selo_rf.text(), janela.selo_rf.toolTip()]
    for i, pagina in enumerate(janela.paginas):
        # Configurações fala do app (créditos, privacidade), não do jogo selecionado.
        if not janela.abas.isTabVisible(i) or pagina is janela.config:
            continue
        textos.append(janela.abas.tabText(i))
        for w in pagina.findChildren(QtWidgets.QWidget):
            if not w.isVisibleTo(pagina):
                continue
            if isinstance(w, QtWidgets.QLabel | QtWidgets.QAbstractButton):
                textos.append(w.text())
            textos.append(w.toolTip())
            if isinstance(w, QtWidgets.QListWidget):
                textos += [w.item(n).text() for n in range(w.count())]
        for a in pagina.findChildren(QtGui.QAction):
            textos += [a.text(), a.toolTip()]
    return textos


@pytest.mark.parametrize("jogo_id", [j.id for j in catalogo.JOGOS if not j.usa_reframework])
def test_jogo_de_outro_motor_nao_mostra_nada_da_re_engine(app, tmp_path, monkeypatch, jogo_id):
    from bestafera_modmanager.aplicacao import ModManager
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja
    from bestafera_modmanager.infra.armazenamento import Armazenamento
    from bestafera_modmanager.ui.janela import JanelaPrincipal

    definicao = catalogo.por_id(jogo_id)
    raiz = tmp_path / definicao.nome
    pasta_exe = raiz / definicao.subpasta_executavel if definicao.subpasta_executavel else raiz
    pasta_exe.mkdir(parents=True)
    (pasta_exe / definicao.executaveis[0]).write_bytes(b"exe")
    (raiz / "re2_framework_log.txt").write_text("[error] REFramework nao devia aparecer aqui")
    arm = Armazenamento(tmp_path / "dados")
    arm.salvar_jogos([JogoInstalado(definicao, raiz, Loja.STEAM)])
    mm = ModManager(arm)
    monkeypatch.setattr(mm, "framework_ultima_versao", lambda *_a: 1 / 0)  # nunca usa a internet

    janela = JanelaPrincipal(mm)
    for i in range(janela.abas.count()):
        if janela.abas.isTabVisible(i):
            janela.abas.setCurrentIndex(i)
            app.processEvents()
    esperar(app, janela.executor)
    achados = [t for t in _textos_visiveis(janela) if any(p.lower() in t.lower() for p in _SO_DO_RE_ENGINE)]
    janela.close()
    assert not achados


def test_aba_frameworks_do_payday2_legacy_mostra_o_site_oficial(app, mm, tmp_path, monkeypatch):
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas import frameworks as pagina_fw

    abertos = []
    monkeypatch.setattr(pagina_fw, "abrir_link", abertos.append)
    pagina = pagina_fw.PaginaFrameworks(mm, Executor())
    for jogo_id, exe in (("payday2_legacy", "payday2_win32_release.exe"), ("payday2", "PAYDAY2.exe")):
        jogo = JogoInstalado(catalogo.por_id(jogo_id), tmp_path / jogo_id, Loja.STEAM)
        jogo.pasta.mkdir()
        (jogo.pasta / exe).write_bytes(b"exe")
        pagina.definir_jogo(jogo)
        pagina.atualizar()
        pagina._abrir_projeto()
    legacy, atual = abertos
    assert legacy == "https://superblt.znix.xyz/#legacy-branch-32-bit-payday-2"
    assert atual == "https://github.com/diesel-modding/PAYDAY2-SuperBLT"
    assert pagina.projeto.text() == "Ver o projeto oficial no GitHub" and pagina.instalar.isEnabled()


def test_botao_baixar_mods_so_no_jogo_com_site(app, mm, jogo, tmp_path, monkeypatch):
    from bestafera_modmanager.dominio import catalogo
    from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas import mods as pagina_mods

    abertos = []
    monkeypatch.setattr(pagina_mods, "abrir_link", abertos.append)
    pagina = pagina_mods.PaginaMods(mm, Executor())
    pagina.resize(980, 520)
    pagina.definir_jogo(jogo)
    assert pagina.baixar_mods.isHidden()  # RE Engine: sem site fixo
    pd2 = JogoInstalado(catalogo.por_id("payday2_legacy"), tmp_path / "pd2", Loja.STEAM)
    pagina.definir_jogo(pd2)
    assert not pagina.baixar_mods.isHidden()
    assert not pagina.baixar_mods.icon().isNull()  # o PAYDAY 2 tem ícone próprio no botão
    pagina.baixar_mods.click()
    assert abertos == ["https://modworkshop.net/g/payday-2"]
    pagina.definir_jogo(jogo)
    assert pagina.baixar_mods.icon().isNull()  # jogo sem ícone não herda o do anterior


def test_botao_descartar_limpa_as_marcas_e_esconde_a_barra(app, mm, jogo, tmp_path):
    """O clique manda o estado do botão como argumento; se ele cair no `recarregar`, a árvore
    continua marcada e a barra de pendentes continua na tela."""
    from conftest import criar_zip

    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.mods import PaginaMods

    chave = mm.importar(jogo, criar_zip(tmp_path / "roupa.zip", {"natives/STM/ch/a.tex.30": b"t"}))
    mm.instalar(jogo, mm.situacao(jogo)[0].chave)
    executor = Executor()
    pagina = PaginaMods(mm, executor)
    pagina.definir_jogo(jogo)
    pagina.atualizar()
    esperar(app, executor)
    assert chave  # o pacote entrou na biblioteca

    addon = pagina.arvore.topLevelItem(0)
    pagina._duplo_clique(addon, 0)  # marca para remover
    assert pagina._listas_pendentes()[1] == [addon.data(0, Qt.ItemDataRole.UserRole)]
    assert pagina.pendente.isVisibleTo(pagina)

    pagina.botao_descartar.click()
    app.processEvents()
    assert pagina._listas_pendentes() == ([], [])
    de_novo = pagina.arvore.topLevelItem(0)  # a árvore foi redesenhada
    assert de_novo.checkState(0) == Qt.CheckState.Checked  # voltou ao que está no jogo
    assert not pagina.pendente.isVisibleTo(pagina)


def _janela_com_grupos(mm, jogos):
    from bestafera_modmanager.ui.janela import JanelaPrincipal

    janela = JanelaPrincipal(mm)
    janela._mostrar_jogos(jogos)
    return janela


def _linhas(janela):
    lista = janela.lista_jogos
    return [lista.item(i).text() for i in range(lista.count())]


def test_lateral_mostra_o_grupo_da_pessoa_e_deixa_mover(app, mm, jogo):
    """Grupo criado pela pessoa aparece como cabeçalho, com o jogo dentro, e continua lá vazio."""
    from bestafera_modmanager.dominio.modelos import GrupoDeJogos

    janela = _janela_com_grupos(mm, [jogo])
    assert "Para zerar" not in _linhas(janela)
    janela._salvar_grupos((GrupoDeJogos("Para zerar", (jogo.chave,)),))
    assert _linhas(janela)[0] == "Para zerar"
    assert mm.config().grupos_de_jogos[0].jogos == (jogo.chave,)
    # soltar o jogo fora de qualquer grupo tira ele de lá; o grupo fica, com a dica no lugar do jogo
    janela._soltar_no_grupo(0, "")
    assert _linhas(janela)[:2] == ["Para zerar", "Arraste um jogo para cá"]
    assert mm.config().grupos_de_jogos[0].jogos == ()
    janela.close()


def test_grupo_novo_aparece_vazio_e_aceita_o_jogo_na_dica(app, mm, jogo, monkeypatch):
    """O caminho inteiro: botão +, grupo vazio na lateral e o jogo solto em cima da dica."""
    from PySide6.QtCore import QMimeData, QPointF

    from bestafera_modmanager.ui import dialogos

    janela = _janela_com_grupos(mm, [jogo])
    monkeypatch.setattr(dialogos, "pedir_texto", lambda *_a, **_k: "Para zerar")
    janela.executor._pool.waitForDone(5000)  # com tarefa rodando, a lateral fica desligada
    app.processEvents()
    janela.novo_grupo.click()
    lista = janela.lista_jogos
    assert _linhas(janela)[:2] == ["Para zerar", "Arraste um jogo para cá"]
    assert janela._jogo_atual() == jogo  # a dica não rouba a seleção
    menu_da_dica = [a.text() for a in janela._montar_menu_jogo(lista.item(1)).actions()]
    assert menu_da_dica == ["Renomear grupo...", "Apagar grupo"]

    class Soltar(QtGui.QDropEvent):
        def source(self):  # fora de um arrasto de verdade, o Qt não sabe de onde o jogo veio
            return lista

    centro = QPointF(lista.visualItemRect(lista.item(1)).center())
    sem_tecla, esquerdo = Qt.KeyboardModifier.NoModifier, Qt.MouseButton.LeftButton
    lista.dropEvent(Soltar(centro, Qt.DropAction.CopyAction, QMimeData(), esquerdo, sem_tecla))
    assert _linhas(janela)[:2] == ["Para zerar", jogo.definicao.nome]
    assert mm.config().grupos_de_jogos[0].jogos == (jogo.chave,)
    janela.close()


def test_apagar_grupo_automatico_e_trazer_de_volta(app, mm, jogo):
    janela = _janela_com_grupos(mm, [jogo])
    janela._apagar_serie("Resident Evil")
    assert mm.config().series_ocultas == ("Resident Evil",)
    janela._voltar_series()
    assert mm.config().series_ocultas == ()
    janela.close()


def test_menu_da_lateral_muda_conforme_a_linha(app, mm, jogo):
    """O menu da direita vale em cima de jogo, de cabeçalho e do vazio (antes, só de jogo)."""
    from bestafera_modmanager.dominio.modelos import GrupoDeJogos

    janela = _janela_com_grupos(mm, [jogo])
    janela._salvar_grupos((GrupoDeJogos("Para zerar", (jogo.chave,)),))
    lista = janela.lista_jogos

    def acoes(item):
        return [a.text() for a in janela._montar_menu_jogo(item).actions()]

    assert acoes(lista.item(0)) == ["Renomear grupo...", "Apagar grupo"]  # cabeçalho do grupo dela
    do_jogo = acoes(lista.item(1))
    assert "Abrir pasta do jogo" in do_jogo and "Pôr no grupo" in do_jogo and "Tirar do grupo" in do_jogo
    assert acoes(None) == ["Novo grupo..."]  # vazio embaixo da lista
    janela._apagar_serie("Resident Evil")
    assert "Trazer de volta os grupos automáticos" in acoes(None)
    janela.close()


# ---- cabeçalho com a capa e telas vazias ---------------------------------------------------
def _luminancia(cor) -> float:
    canais = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in cor.getRgbF()[:3]]
    return 0.2126 * canais[0] + 0.7152 * canais[1] + 0.0722 * canais[2]


def _menor_contraste(cabecalho) -> float:
    """O pior ponto do fundo pintado contra o texto fraco do cabeçalho (WCAG)."""
    from bestafera_modmanager.ui import tema

    imagem = cabecalho.grab().toImage()
    texto = _luminancia(QtGui.QColor(tema.TEXTO_SOBRE_CAPA))
    pontos = ((x, y) for x in range(0, imagem.width(), 10) for y in range(0, imagem.height() - 1, 8))
    return min((texto + 0.05) / (_luminancia(imagem.pixelColor(x, y)) + 0.05) for x, y in pontos)


def _cabecalho_solto():
    from bestafera_modmanager.ui import tema
    from bestafera_modmanager.ui.cabecalho import ALTURA, Cabecalho

    cabecalho = Cabecalho()
    cabecalho.setStyleSheet("QFrame#cabecalho { background: %s; }" % tema.FUNDO)
    cabecalho.resize(980, ALTURA)
    return cabecalho


@pytest.mark.parametrize("nome_tema", ["grafite", "neon", "cofre", "nevoa"])
def test_capa_de_todo_jogo_deixa_o_texto_legivel(app, nome_tema):
    from bestafera_modmanager.ui import tema

    tema.definir(nome_tema, "tema")
    cabecalho = _cabecalho_solto()
    for jogo_id in sorted({d.id for d in catalogo.JOGOS}):
        cabecalho.definir_jogo(jogo_id)
        assert cabecalho.tem_capa, "falta a capa de " + jogo_id
        assert _menor_contraste(cabecalho) >= 4.5, jogo_id


def test_capa_toda_branca_tambem_deixa_o_texto_legivel(app, tmp_path, monkeypatch):
    from bestafera_modmanager.ui import cabecalho as modulo

    branca = QtGui.QImage(460, 215, QtGui.QImage.Format.Format_RGB32)
    branca.fill(Qt.GlobalColor.white)
    assert branca.save(str(tmp_path / "branca.png"))
    monkeypatch.setattr(modulo, "capa", lambda _id: tmp_path / "branca.png")
    cabecalho = _cabecalho_solto()
    cabecalho.definir_jogo("branca")
    assert cabecalho.tem_capa
    assert _menor_contraste(cabecalho) >= 4.5


def test_jogo_sem_capa_fica_com_o_fundo_liso(app):
    cabecalho = _cabecalho_solto()
    cabecalho.definir_jogo("re2")
    cabecalho.definir_jogo("jogo-que-nao-tem-capa")
    assert not cabecalho.tem_capa
    cabecalho.definir_jogo("")
    assert not cabecalho.tem_capa


def test_desenho_acompanha_a_cor_de_destaque(app):
    """O arquivo tem a cor padrão; na tela ela vira a que a pessoa escolheu."""
    from PySide6.QtCore import QSize

    from bestafera_modmanager.ui import tema
    from bestafera_modmanager.ui.widgets import Desenho

    def cores(arquivo):
        imagem = Desenho(arquivo, QSize(175, 112)).grab().toImage()
        return {imagem.pixelColor(x, y).name() for x in range(imagem.width()) for y in range(imagem.height())}

    for arquivo in ("vazio_mods.svg", "vazio_jogo.svg", "vazio_atividade.svg", "vazio_perfis.svg"):
        tema.definir("grafite", "azul")
        assert tema.DESTAQUES["azul"][0] in cores(arquivo)
        tema.definir("neon", "rosa")
        assert {tema.DESTAQUES["rosa"][0], tema.TEMAS["neon"].borda_forte} <= cores(arquivo)
        assert tema.DESTAQUES["azul"][0] not in cores(arquivo)


def test_sem_jogo_a_aba_mods_oferece_procurar_e_adicionar(app, mm, jogo, monkeypatch):
    from bestafera_modmanager.ui.janela import JanelaPrincipal

    monkeypatch.setattr(mm, "detectar_jogos", lambda: [])
    janela = JanelaPrincipal(mm)
    janela.executor._pool.waitForDone(5000)
    app.processEvents()
    pedidos = []
    monkeypatch.setattr(janela, "_carregar_jogos", lambda detectar: pedidos.append(detectar))
    janela._mostrar_jogos([])
    mods = janela.mods
    assert mods.pilha.currentWidget() is mods.sem_jogo
    assert not mods.barra_topo.isVisibleTo(janela)
    botoes = mods.sem_jogo.findChildren(QtWidgets.QPushButton)
    assert [b.text() for b in botoes] == ["Procurar jogos", "Adicionar pasta..."]
    botoes[0].click()
    assert pedidos == [True]
    # com um jogo de volta, a aba volta ao normal
    janela._mostrar_jogos([jogo])
    janela.executor._pool.waitForDone(5000)
    app.processEvents()
    assert mods.pilha.currentWidget() is mods.vazio
    assert mods.barra_topo.isVisibleTo(janela)
    janela.close()


def test_atividade_vazia_vira_tela_vazia_e_volta_a_ser_tabela(app, mm, monkeypatch):
    from bestafera_modmanager.dominio.modelos import EventoAtividade
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.atividade import PaginaAtividade

    eventos = []
    monkeypatch.setattr(mm, "atividade", lambda: eventos)
    pagina = PaginaAtividade(mm, Executor())
    pagina.atualizar()
    assert pagina.pilha.currentWidget() is pagina.vazio
    eventos.append(EventoAtividade(quando=0.0, jogo="", texto="Importado"))
    pagina.atualizar()
    assert pagina.pilha.currentWidget() is pagina.tabela
    assert pagina.tabela.rowCount() == 1


def test_o_exe_leva_as_capas():
    """O app lê as capas de docs/assets/capas; no .exe elas só existem se o PyInstaller as levar."""
    from pathlib import Path

    script = (Path(__file__).resolve().parents[1] / "ferramentas" / "gerar_exe.py").read_text(encoding="utf-8")
    assert '"%s%scapas" % (RAIZ / "docs" / "assets" / "capas", sep)' in script


@pytest.mark.parametrize("idioma", ["pt_BR", "en_US", "es_419"])
def test_na_janela_minima_a_lista_de_mods_nao_cobre_os_detalhes(app, mm, idioma):
    """A capa do mod exigia 320 px e a lista passava por cima dela na largura mínima da janela."""
    from PySide6.QtGui import QImage

    from bestafera_modmanager.ui import tema
    from bestafera_modmanager.ui.executor import Executor
    from bestafera_modmanager.ui.paginas.mods import _COL_AUTOR, PaginaMods

    definir_idioma(idioma)
    try:
        # A página sozinha, sem a carga em segundo plano da janela, que trocaria de tela no meio do teste.
        pagina = PaginaMods(mm, Executor())
        pagina.setStyleSheet(tema.qss())
        minima, folgada = 980 - 260, 1240 - 260  # a janela menos a barra lateral
        pagina.pilha.setCurrentWidget(pagina.divisor)
        capa = QImage(1280, 720, QImage.Format.Format_RGB32)
        capa.fill(0)
        pagina.capa.definir(capa)
        pagina.botao_atualizar.show()  # o par de botões mais largo que aparece junto
        pagina.botao_desinstalar.show()
        divisor = pagina.divisor
        pagina.show()
        for largura, sem_autor in ((minima, True), (folgada, False), (minima, True)):
            pagina.resize(largura, 460)
            app.processEvents()
            assert divisor.isVisible()
            partes = [divisor.widget(i).geometry() for i in range(divisor.count())]
            assert all(a.right() < b.left() for a, b in itertools.pairwise(partes)), partes
            assert partes[-1].right() < divisor.width()
            assert partes[-1].width() >= divisor.widget(2).minimumSizeHint().width()
            assert pagina.arvore.isColumnHidden(_COL_AUTOR) is sem_autor
            assert pagina.capa.height() == min(170, round(pagina.capa.width() * 720 / 1280))
        pagina.close()
    finally:
        definir_idioma("pt_BR")


@pytest.mark.parametrize("idioma", ["pt_BR", "en_US", "es_419"])
def test_previa_nao_corta_nenhuma_situacao(app, mm, jogo, tmp_path, idioma):
    """A frase do arquivo que substitui o de outro mod passava da largura máxima da coluna.

    Sem fonte instalada (o Qt sem janela no Windows), cada letra vira um quadrado largo e a medida em
    pixels não vale: ali o que segura a coluna é o limite de letras."""
    import dataclasses

    from conftest import criar_zip
    from PySide6.QtWidgets import QTreeWidget

    from bestafera_modmanager.nucleo.plano import Situacao
    from bestafera_modmanager.ui import tema
    from bestafera_modmanager.ui.previa import DialogoPrevia, _texto_situacao

    mm.importar(jogo, criar_zip(tmp_path / "m.zip", {"natives/STM/a.tex": "MOD"}))
    plano = mm.prever(jogo, [mm.situacao(jogo)[0].chave], [])
    item = plano.itens[0]
    item.arquivos = [dataclasses.replace(item.arquivos[0], situacao=s) for s in Situacao]
    definir_idioma(idioma)
    try:
        assert all(len(_texto_situacao(s)) <= 60 for s in Situacao)
        metricas = QtGui.QFontMetrics(app.font())
        if metricas.horizontalAdvance("i") == metricas.horizontalAdvance("M"):
            return
        dialogo = DialogoPrevia(plano)
        dialogo.setStyleSheet(tema.qss())  # a do app: aumenta a fonte e o espaço das linhas
        dialogo.show()
        app.processEvents()
        arvore = dialogo.findChild(QTreeWidget)
        assert arvore.columnWidth(1) >= arvore.sizeHintForColumn(1)
        assert arvore.columnWidth(0) >= 200  # o caminho do arquivo continua legível ao lado
        dialogo.close()
    finally:
        definir_idioma("pt_BR")


def test_lateral_recolhida_mostra_so_os_icones_e_fica_lembrada(app, mm, jogo):
    from bestafera_modmanager.dominio.modelos import GrupoDeJogos
    from bestafera_modmanager.ui.janela import _LARGURA_LATERAL, _LARGURA_RECOLHIDA, JanelaPrincipal

    janela = _janela_com_grupos(mm, [jogo])
    janela._salvar_grupos((GrupoDeJogos("Para zerar", (jogo.chave,)),))
    assert janela.barra_lateral.width() == _LARGURA_LATERAL
    esperar(app, janela.executor)  # a lateral fica desligada durante as tarefas
    atual, linhas = janela._jogo_atual(), _linhas(janela)

    janela.recolher.click()
    assert janela.barra_lateral.maximumWidth() == _LARGURA_RECOLHIDA
    assert all(w.isHidden() for w in janela._so_na_lateral_aberta)
    assert not janela.recolher.isHidden() and janela.recolher.accessibleName() == "Abrir a barra lateral"
    assert janela._jogo_atual() == atual and _linhas(janela) == linhas  # nada muda na lista
    cabecalho, item = janela.lista_jogos.item(0), janela.lista_jogos.item(1)
    assert "Para zerar" in cabecalho.toolTip()
    assert jogo.definicao.nome in item.toolTip()  # sem o nome escrito, a dica diz qual é o jogo
    janela.close()

    outra = JanelaPrincipal(mm)
    assert outra.barra_lateral.maximumWidth() == _LARGURA_RECOLHIDA
    outra._alternar_lateral()
    assert not any(w.isHidden() for w in outra._so_na_lateral_aberta)
    assert mm.config().lateral_recolhida is False
    outra.close()


def test_lateral_recolhida_mostra_as_iniciais_de_jogo_sem_icone(app, mm, jogo):
    """Sem ícone e sem nome, a linha do jogo ficaria em branco."""
    janela = _janela_com_grupos(mm, [jogo])
    janela._alternar_lateral()
    for i in range(janela.lista_jogos.count()):
        janela.lista_jogos.item(i).setIcon(QtGui.QIcon())
    item = next(
        janela.lista_jogos.item(i)
        for i in range(janela.lista_jogos.count())
        if janela._indice(janela.lista_jogos.item(i)) >= 0
    )
    janela.show()
    janela.lista_jogos.setCurrentItem(None)
    app.processEvents()
    imagem = janela.lista_jogos.viewport().grab(janela.lista_jogos.visualItemRect(item)).toImage()
    cores = {imagem.pixel(x, y) for x in range(imagem.width()) for y in range(imagem.height())}
    assert len(cores) > 1
    janela.close()


def _apertar(app, janela, teclas):
    """Dispara o atalho da janela com essas teclas, como o teclado faria."""
    encontrados = [a for a in janela.findChildren(QtGui.QShortcut) if a.key() == QtGui.QKeySequence(teclas)]
    assert len(encontrados) == 1, teclas  # nem faltando, nem repetido (o Qt ignora atalho ambíguo)
    encontrados[0].activated.emit()
    app.processEvents()


def test_atalhos_de_teclado(app, mm, jogo, tmp_path, monkeypatch):
    from conftest import criar_zip

    from bestafera_modmanager.ui import atalhos

    monkeypatch.setattr(mm, "reframework_downloads", lambda _jogo: [])  # teste nunca usa a internet
    mm.importar(jogo, criar_zip(tmp_path / "m.zip", {"natives/STM/a.tex": "MOD"}))
    janela = _janela_com_grupos(mm, [jogo])
    esperar(app, janela.executor)
    chamados = []
    monkeypatch.setattr(janela.mods, "_revisar", lambda: chamados.append("previa"))
    monkeypatch.setattr(janela.mods, "_importar_zip", lambda: chamados.append("zip"))
    monkeypatch.setattr(janela, "_carregar_jogos", lambda detectar: chamados.append("procurar"))
    monkeypatch.setattr(atalhos.DialogoAtalhos, "exec", lambda _self: chamados.append("ajuda"))

    visiveis = [i for i in range(janela.abas.count()) if janela.abas.isTabVisible(i)]
    assert len(visiveis) < janela.abas.count()  # o RE2 não tem a aba Frameworks: ela não conta
    for n, i in enumerate(visiveis):
        _apertar(app, janela, "Ctrl+%d" % (n + 1))
        esperar(app, janela.executor)  # há aba que carrega ao abrir, e a janela fica ocupada
        assert janela.abas.currentIndex() == i
    _apertar(app, janela, "Ctrl+7")  # não há sétima aba: fica onde está
    assert janela.abas.currentIndex() == visiveis[-1]

    _apertar(app, janela, atalhos.BUSCA)  # vindo de outra aba: o foco espera os mods carregarem
    esperar(app, janela.executor)
    assert janela.focusWidget() is janela.mods.busca
    _apertar(app, janela, "Ctrl+Return")
    assert chamados == []  # nada pendente: não abre prévia vazia
    janela.mods._desejado[mm.situacao(jogo)[0].chave] = True
    for teclas in ("Ctrl+Return", atalhos.PREVIA, atalhos.IMPORTAR, atalhos.PROCURAR, atalhos.AJUDA):
        _apertar(app, janela, teclas)
    janela.botao_atalhos.click()  # o mesmo que o F1, para quem não conhece a tecla
    assert chamados == ["previa", "previa", "zip", "procurar", "ajuda", "ajuda"]
    assert janela.abas.currentWidget() is janela.mods

    chamados.clear()
    janela._ocupado(True, "Importando...")
    for teclas in ("Ctrl+Return", atalhos.IMPORTAR, atalhos.PROCURAR, atalhos.LATERAL, atalhos.AJUDA):
        _apertar(app, janela, teclas)
    assert chamados == ["ajuda"] and not mm.config().lateral_recolhida
    janela._ocupado(False, "")
    janela.close()


@pytest.mark.parametrize("idioma", ["pt_BR", "en_US", "es_419"])
def test_janela_de_atalhos_lista_todos(app, idioma):
    from bestafera_modmanager.i18n import t
    from bestafera_modmanager.ui.atalhos import ATALHOS, DialogoAtalhos

    definir_idioma(idioma)
    try:
        dialogo = DialogoAtalhos()
        textos = {r.text() for r in dialogo.findChildren(QtWidgets.QLabel)}
        assert {t(a.texto) for a in ATALHOS} <= textos
    finally:
        definir_idioma("pt_BR")
