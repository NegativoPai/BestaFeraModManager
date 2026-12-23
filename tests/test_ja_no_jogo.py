"""Mod que já estava no jogo antes (cópia à mão ou de uma instalação que o app esqueceu).

O "original" que iria para o backup é o próprio mod: tirar o mod não pode devolvê-lo.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from conftest import criar_zip

from bestafera_modmanager.aplicacao import ModManager
from bestafera_modmanager.dominio import catalogo
from bestafera_modmanager.dominio.modelos import JogoInstalado, Loja
from bestafera_modmanager.infra.armazenamento import Armazenamento
from bestafera_modmanager.nucleo import mods_de_fora
from bestafera_modmanager.nucleo.plano import Situacao

TEXTURA = "natives/STM/a.tex"
PACOTES = {
    "re2": {TEXTURA: "MOD", "reframework/autorun/a.lua": "-- mod"},
    "re9": {"modinfo.ini": "name=Roupa\n", "roupa.pak": "KPKA mod"},
    "payday2": {"mods/Skins/mod.txt": '{"name": "Skins"}', "mods/Skins/lua/main.lua": "-- mod"},
    "cyberpunk2077": {"archive/pc/mod/x.archive": "MOD"},
    "silenthill2": {"SHProto/Content/Paks/~mods/x.pak": "MOD"},
}


def _abrir(tmp_path: Path, jogo_id: str) -> tuple[ModManager, JogoInstalado]:
    definicao = catalogo.por_id(jogo_id)
    pasta = tmp_path / "jogo"
    exe = pasta / definicao.subpasta_executavel / definicao.executaveis[0]
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_bytes(b"exe")
    jogo = JogoInstalado(definicao, pasta, Loja.STEAM)
    arm = Armazenamento(tmp_path / "dados")
    arm.salvar_jogos([jogo])
    return ModManager(arm), jogo


def _instalar(mm: ModManager, jogo: JogoInstalado, zip_do_mod: Path) -> str:
    mm.importar(jogo, zip_do_mod)
    [chave] = [s.chave for s in mm.situacao(jogo)]
    assert not mm.aplicar(jogo, mm.prever(jogo, [chave], [])).falhas
    return chave


def _arquivos(jogo: JogoInstalado) -> dict[str, bytes]:
    return {p.relative_to(jogo.pasta).as_posix(): p.read_bytes() for p in jogo.pasta.rglob("*") if p.is_file()}


@pytest.fixture(params=list(PACOTES))
def esquecido(request, tmp_path):
    """Instala um mod, apaga os dados do app e reabre: o mod ficou no jogo sem registro."""
    mm, jogo = _abrir(tmp_path, request.param)
    limpo = _arquivos(jogo)
    zip_do_mod = criar_zip(tmp_path / "mod.zip", PACOTES[request.param])
    _instalar(mm, jogo, zip_do_mod)
    assert _arquivos(jogo) != limpo
    shutil.rmtree(tmp_path / "dados")
    mm, jogo = _abrir(tmp_path, request.param)
    return mm, jogo, zip_do_mod, limpo


def test_reinstalar_e_tirar_tira_mesmo(esquecido):
    mm, jogo, zip_do_mod, limpo = esquecido
    chave = _instalar(mm, jogo, zip_do_mod)
    assert not mm.aplicar(jogo, mm.prever(jogo, [], [chave])).avisos
    assert _arquivos(jogo) == limpo
    assert not (jogo.pasta / "mods/Skins").exists()  # nem a pasta vazia do mod


def test_desinstalar_todos_tambem_tira(esquecido):
    mm, jogo, zip_do_mod, limpo = esquecido
    _instalar(mm, jogo, zip_do_mod)
    mm.aplicar(jogo, mm.restaurar_original(jogo))
    assert _arquivos(jogo) == limpo


def test_previa_avisa_que_ja_esta_no_jogo(esquecido):
    mm, jogo, zip_do_mod, _ = esquecido
    mm.importar(jogo, zip_do_mod)
    plano = mm.prever(jogo, [s.chave for s in mm.situacao(jogo)], [])
    assert {a.situacao for i in plano.itens for a in i.arquivos} == {Situacao.JA_NO_JOGO}


def test_reaplicar_e_depois_tirar_tambem_tira(esquecido):
    mm, jogo, zip_do_mod, limpo = esquecido
    chave = _instalar(mm, jogo, zip_do_mod)
    mm.instalar(jogo, chave)
    mm.desinstalar(jogo, chave)
    assert _arquivos(jogo) == limpo


def test_so_parte_igual_devolve_o_que_estava_e_avisa(tmp_path):
    """Um arquivo igual e outro diferente: pode ser de outro mod, então nada se perde."""
    mm, jogo = _abrir(tmp_path, "payday2")
    base = jogo.pasta / "mods/Skins"
    (base / "lua").mkdir(parents=True)
    (base / "mod.txt").write_text(PACOTES["payday2"]["mods/Skins/mod.txt"])
    (base / "lua/main.lua").write_text("-- outra versão", encoding="utf-8")
    antes = _arquivos(jogo)
    chave = _instalar(mm, jogo, criar_zip(tmp_path / "mod.zip", PACOTES["payday2"]))
    [aviso] = mm.desinstalar(jogo, chave)
    assert "continuam lá" in aviso and "mods/Skins/lua/main.lua" in aviso
    assert _arquivos(jogo) == antes


def test_editado_depois_de_instalar_nao_e_apagado(tmp_path):
    mm, jogo = _abrir(tmp_path, "payday2")
    alvo = jogo.pasta / "mods/Skins/lua/main.lua"
    zip_do_mod = criar_zip(tmp_path / "mod.zip", PACOTES["payday2"])
    _instalar(mm, jogo, zip_do_mod)
    shutil.rmtree(tmp_path / "dados")
    mm, jogo = _abrir(tmp_path, "payday2")
    chave = _instalar(mm, jogo, zip_do_mod)
    alvo.write_text("-- minha edição", encoding="utf-8")
    assert "main.lua" in " ".join(mm.desinstalar(jogo, chave))
    assert alvo.read_text(encoding="utf-8") == "-- minha edição"


def test_arquivo_do_jogo_igual_ao_do_mod_nunca_e_apagado(tmp_path):
    """No Game Pass, natives/ pode ser do próprio jogo: na dúvida o arquivo fica, com aviso."""
    mm, jogo = _abrir(tmp_path, "re2")
    jogo = JogoInstalado(jogo.definicao, jogo.pasta, Loja.GAME_PASS)
    alvo = jogo.pasta / "natives/MSG/a.tex"
    alvo.parent.mkdir(parents=True)
    alvo.write_text("MOD")
    chave = _instalar(mm, jogo, criar_zip(tmp_path / "mod.zip", {TEXTURA: "MOD"}))
    [aviso] = mm.desinstalar(jogo, chave)
    assert "natives/MSG/a.tex" in aviso and alvo.read_text() == "MOD"


def test_pak_numerado_igual_posto_por_fora_nao_e_tocado_mas_avisa(tmp_path):
    mm, jogo = _abrir(tmp_path, "re2")
    (jogo.pasta / "re_chunk_000.pak").write_text("KPKA jogo")
    copia = jogo.pasta / "re_chunk_000.pak.patch_001.pak"
    copia.write_text("KPKA mod")
    chave = _instalar(mm, jogo, criar_zip(tmp_path / "mod.zip", {"modinfo.ini": "name=x\n", "x.pak": "KPKA mod"}))
    [aviso] = mm.desinstalar(jogo, chave)
    assert copia.name in aviso and copia.is_file()
    assert mods_de_fora.procurar(jogo, mm._arm.carregar_estado(jogo)) == []
