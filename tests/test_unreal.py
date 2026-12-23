"""Motor Unreal : mods em .pak na pasta `~mods` do projeto.

O jogo daqui é de mentira, montado pelo mesmo atalho do catálogo (`catalogo._unreal`), para que
o teste cubra a forma que todo jogo Unreal do catálogo vai usar: a pasta
`<projeto>/Content/Paks/~mods`, o trio .pak/.utoc/.ucas andando junto e o UE4SS de fora.

O nome do projeto aqui é minúsculo de propósito: o app grava os caminhos de mod em minúsculas (no
Windows dá no mesmo, a pasta "Content" e a "content" são a mesma), e no Linux do CI de testes uma
pasta a mais só confundiria a leitura do teste.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from conftest import criar_zip

from bestafera_modmanager.aplicacao import ModManager
from bestafera_modmanager.dominio import catalogo, seguranca
from bestafera_modmanager.dominio.erros import PacoteBloqueadoErro, PacoteInvalidoErro
from bestafera_modmanager.dominio.modelos import Motor
from bestafera_modmanager.infra.armazenamento import Armazenamento
from bestafera_modmanager.nucleo import detector, leitor_pacote

JOGO = catalogo._unreal("teste_unreal", "Jogo de Teste Unreal", "testeue", None)
REGRAS = seguranca.regras_do_jogo(JOGO)
MODS = "testeue/content/paks/~mods"
MODS_UE4SS = "testeue/binaries/win64/mods"


@pytest.fixture
def catalogo_de_teste(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(catalogo, "JOGOS", (*catalogo.JOGOS, JOGO))


def _instalar_jogo(raiz: Path) -> Path:
    pasta_exe = raiz / "testeue" / "Binaries" / "Win64"
    pasta_exe.mkdir(parents=True)
    # Caixa do Windows, diferente da do catálogo (o detector compara em minúsculas).
    (pasta_exe / "TesteUE-Win64-Shipping.exe").write_bytes(b"exe")
    (raiz / "testeue" / "content" / "paks").mkdir(parents=True)
    return raiz


def _importar(tmp_path: Path, arquivos: dict[str, bytes | str]):
    biblioteca = tmp_path / "biblioteca"
    biblioteca.mkdir(exist_ok=True)
    return leitor_pacote.importar(criar_zip(tmp_path / "mod.zip", arquivos), biblioteca, regras=REGRAS)


# ---- o que o atalho do catálogo monta ----------------------------------------------
def test_atalho_monta_as_pastas_do_projeto():
    assert JOGO.motor is Motor.UNREAL
    assert JOGO.pastas_de_mod == (
        "testeue/content/paks/~mods/",
        "testeue/binaries/win64/mods/",  # mods de script e de DLL do UE4SS
        "testeue/content/paks/logicmods/",  # mods de Blueprint
    )
    assert JOGO.lista_de_mods == ("testeue/binaries/win64/mods/", "mods.txt")
    assert JOGO.pasta_para_soltos == JOGO.pastas_de_mod[0]
    assert JOGO.subpasta_executavel == "testeue/Binaries/Win64"
    assert JOGO.executaveis == ("testeue-win64-shipping.exe",)  # o detector compara em minúsculas
    assert JOGO.extensoes_em_par == ((".utoc", ".ucas"),)
    # DLL só na pasta de mods do UE4SS, e sempre com confirmação reforçada na prévia
    assert JOGO.pastas_de_dll == ("testeue/binaries/win64/mods/",)
    assert not JOGO.pak_mods  # pak_mods é recurso do REFramework, não da Unreal


def test_exe_proprio_do_jogo_pode_ser_outro():
    jogo = catalogo._unreal("teste2", "Outro", "BendGame", 1259420, executavel="DaysGone.exe")
    assert jogo.executaveis == ("daysgone.exe",)
    assert jogo.pastas_de_mod[0] == "bendgame/content/paks/~mods/"


# ---- importação ---------------------------------------------------------------------
def test_mod_na_pasta_certa_entra_inteiro(tmp_path):
    arquivos = {"%s/Roupa_P.%s" % (MODS, ext): b"x" for ext in ("pak", "utoc", "ucas")}
    pacote = _importar(tmp_path, {**arquivos, "LEIAME.txt": "oi"})
    assert sorted(pacote.addons[0].arquivos) == sorted(arquivos)


def test_trio_solto_no_zip_vai_para_a_pasta_mods(tmp_path):
    pacote = _importar(tmp_path, {"Roupa_P.%s" % ext: b"x" for ext in ("pak", "utoc", "ucas")})
    assert sorted(pacote.addons[0].arquivos) == [
        "testeue/content/paks/~mods/Roupa_P.pak",
        "testeue/content/paks/~mods/Roupa_P.ucas",
        "testeue/content/paks/~mods/Roupa_P.utoc",
    ]


def test_pak_sozinho_tambem_serve(tmp_path):
    """Mod de jogo antigo (UE4 sem IO Store) vem só com o .pak."""
    pacote = _importar(tmp_path, {"Roupa_P.pak": b"x"})
    assert pacote.addons[0].arquivos == ("testeue/content/paks/~mods/Roupa_P.pak",)


@pytest.mark.parametrize("sobra", [".utoc", ".ucas"])
def test_mod_sem_o_par_do_arquivo_e_recusado(tmp_path, sobra):
    arquivos = {"%s/Roupa_P.pak" % MODS: b"x", "%s/Roupa_P%s" % (MODS, sobra): b"x"}
    with pytest.raises(PacoteInvalidoErro) as erro:
        _importar(tmp_path, arquivos)
    falta = ".ucas" if sobra == ".utoc" else ".utoc"
    assert "Roupa_P" + falta in str(erro.value)
    assert not any((tmp_path / "biblioteca").iterdir())  # nada fica na biblioteca


def test_par_completo_com_nomes_diferentes_nao_se_cobre(tmp_path):
    """Dois mods no mesmo zip: cada .utoc precisa do .ucas do mesmo nome, não de qualquer um."""
    arquivos = {"%s/A_P.utoc" % MODS: b"x", "%s/B_P.ucas" % MODS: b"x"}
    with pytest.raises(PacoteInvalidoErro):
        _importar(tmp_path, arquivos)


@pytest.mark.parametrize(
    "arquivos",
    [
        {"%s/a.pak" % MODS: b"a", "testeue/content/paks/b.pak": b"b"},  # fora de ~mods
        {"%s/a.pak" % MODS: b"a", "testeue/content/movies/c.mp4": b"c"},
        {"%s/a.pak" % MODS: b"a", "%s/x.dll" % MODS: b"MZ"},  # DLL não entra em jogo Unreal
        {"%s/a.pak" % MODS: b"a", "dinput8.dll": b"MZ"},
    ],
)
def test_arquivo_fora_das_regras_recusa_o_pacote(tmp_path, arquivos):
    with pytest.raises((PacoteBloqueadoErro, PacoteInvalidoErro)):
        _importar(tmp_path, arquivos)
    assert not any((tmp_path / "biblioteca").iterdir())


def test_o_proprio_ue4ss_nao_entra_como_mod(tmp_path):
    """O carregador em si só é instalado pela aba Frameworks: como mod, é recusado."""
    with pytest.raises((PacoteBloqueadoErro, PacoteInvalidoErro)):
        _importar(tmp_path, {"testeue/binaries/win64/dwmapi.dll": b"MZ", "testeue/binaries/win64/UE4SS.dll": b"MZ"})


def test_mod_de_blueprint_vai_para_logicmods(tmp_path):
    pacote = _importar(tmp_path, {"testeue/content/paks/LogicMods/Mod_P.pak": b"x"})
    # A caixa vem do pacote; no Windows "LogicMods" e "logicmods" são a mesma pasta.
    assert pacote.addons[0].arquivos == ("testeue/content/paks/LogicMods/Mod_P.pak",)


@pytest.mark.parametrize(
    "dentro, esperado",
    [
        ("Scripts/main.lua", "scripts/main.lua"),  # mod de Lua
        ("dlls/main.dll", "dlls/main.dll"),  # mod de C++
    ],
)
def test_mod_de_script_do_ue4ss_vai_para_a_pasta_mods(tmp_path, dentro, esperado):
    """O mod vem como a pasta dele ("InfiniteAmmo/dlls/main.dll"), sem as pastas do jogo."""
    pacote = _importar(tmp_path, {"InfiniteAmmo/%s" % dentro: b"MZ", "mods.txt": "InfiniteAmmo : 1"})
    assert pacote.addons[0].arquivos == ("%s/InfiniteAmmo/%s" % (MODS_UE4SS, dentro),)


# ---- instalar e desinstalar no jogo ---------------------------------------------------
def test_instala_e_desinstala_no_jogo(catalogo_de_teste, tmp_path):
    raiz = _instalar_jogo(tmp_path / "Jogo Unreal")
    jogo = detector.identificar_pasta(raiz)
    assert jogo.definicao is JOGO
    arm = Armazenamento(tmp_path / "dados")
    arm.salvar_jogos([jogo])
    mm = ModManager(arm)

    mm.importar(
        jogo, criar_zip(tmp_path / "roupa.zip", {"Roupa_P.pak": b"novo", "Roupa_P.utoc": b"i", "Roupa_P.ucas": b"d"})
    )
    (chave,) = [s.chave for s in mm.situacao(jogo)]

    plano = mm.prever(jogo, [chave], [])
    assert sorted(a.destino for a in plano.itens[0].arquivos) == [
        "testeue/content/paks/~mods/Roupa_P.pak",
        "testeue/content/paks/~mods/Roupa_P.ucas",
        "testeue/content/paks/~mods/Roupa_P.utoc",
    ]
    assert not plano.exige_confirmacao_reforcada  # nenhum arquivo nativo
    assert not (raiz / MODS).exists()  # prever não mexe no jogo

    assert mm.aplicar(jogo, plano).feitos
    assert (raiz / MODS / "Roupa_P.pak").read_bytes() == b"novo"
    assert (raiz / "testeue" / "content" / "paks" / "~mods").is_dir()

    mm.desinstalar(jogo, chave)
    assert not (raiz / MODS / "Roupa_P.pak").exists()
    assert (raiz / "testeue" / "content" / "paks").is_dir()  # pasta do jogo continua lá


# ---- jogo que lê os mods da pasta do perfil (Days Gone) -----------------------------
NO_PERFIL = catalogo._unreal(
    "teste_perfil",
    "Jogo de Teste no Perfil",
    "jogoteste",
    None,
    pasta_de_mods="paks/",
    no_perfil="JogoTeste/Saved",
    esconde_mods="jogoteste/content/sfpaks/",
)


@pytest.fixture
def jogo_no_perfil(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """O jogo instalado numa pasta e a pasta do perfil (%LOCALAPPDATA%) em outra, bem separadas:
    assim o teste prova que nada é gravado na pasta do jogo."""
    monkeypatch.setattr(catalogo, "JOGOS", (*catalogo.JOGOS, NO_PERFIL))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "perfil"))
    raiz = tmp_path / "Jogo No Perfil"
    pasta_exe = raiz / "jogoteste" / "Binaries" / "Win64"
    pasta_exe.mkdir(parents=True)
    (pasta_exe / "jogoteste-Win64-Shipping.exe").write_bytes(b"exe")
    return detector.identificar_pasta(raiz)


def test_atalho_aponta_para_a_pasta_do_perfil():
    assert NO_PERFIL.pasta_de_mods_no_perfil == "JogoTeste/Saved"
    assert NO_PERFIL.pastas_de_mod == ("paks/",)
    assert not NO_PERFIL.pastas_sem_suporte  # as pastas do UE4SS ficam na pasta do jogo, não aqui


def test_pasta_de_mods_no_perfil_nao_vale_no_re_engine():
    with pytest.raises(ValueError):
        catalogo.DefinicaoJogo("x", "X", ("x.exe",), None, Motor.RE_ENGINE, pasta_de_mods_no_perfil="X/Saved")


@pytest.mark.parametrize("caminho", ["../fora", "C:/Windows", "Jogo\\Saved", ""])
def test_caminho_do_perfil_invalido_nem_importa(caminho):
    if not caminho:  # vazio é o normal: o jogo lê os mods da própria pasta
        assert catalogo._unreal("x", "X", "Proj", None, no_perfil=caminho).pasta_de_mods_no_perfil == ""
        return
    with pytest.raises(ValueError):
        catalogo._unreal("x", "X", "Proj", None, no_perfil=caminho)


def test_instala_na_pasta_do_perfil_sem_tocar_na_pasta_do_jogo(jogo_no_perfil, tmp_path):
    jogo = jogo_no_perfil
    arm = Armazenamento(tmp_path / "dados")
    arm.salvar_jogos([jogo])
    mm = ModManager(arm)
    mm.importar(jogo, criar_zip(tmp_path / "mod.zip", {"paks/Mod.pak": b"novo"}))
    (chave,) = [s.chave for s in mm.situacao(jogo)]

    assert mm.aplicar(jogo, mm.prever(jogo, [chave], [])).feitos
    no_perfil = tmp_path / "perfil" / "JogoTeste" / "Saved" / "paks" / "Mod.pak"
    assert no_perfil.read_bytes() == b"novo"
    assert not (jogo.pasta / "paks").exists()  # a pasta do jogo não foi tocada

    assert mm.conferir_arquivos(jogo).tudo_certo  # a conferência por hash olha a pasta certa

    mm.desinstalar(jogo, chave)
    assert not no_perfil.exists()


def test_backup_e_desfazer_valem_na_pasta_do_perfil(jogo_no_perfil, tmp_path):
    """Arquivo que já existia na pasta do perfil volta ao original ao desinstalar."""
    jogo = jogo_no_perfil
    antigo = tmp_path / "perfil" / "JogoTeste" / "Saved" / "paks" / "Mod.pak"
    antigo.parent.mkdir(parents=True)
    antigo.write_bytes(b"original")
    arm = Armazenamento(tmp_path / "dados")
    arm.salvar_jogos([jogo])
    mm = ModManager(arm)
    mm.importar(jogo, criar_zip(tmp_path / "mod.zip", {"paks/Mod.pak": b"novo"}))
    (chave,) = [s.chave for s in mm.situacao(jogo)]

    mm.aplicar(jogo, mm.prever(jogo, [chave], []))
    assert antigo.read_bytes() == b"novo"

    mm.desinstalar(jogo, chave)
    assert antigo.read_bytes() == b"original"


# ---- mod publicado sem a pasta do projeto --------------------------------------------
@pytest.mark.parametrize(
    "dentro",
    [
        "~mods",  # o mais comum no Nexus
        "Paks/~mods",
        "Content/Paks/~mods",
        "Nome do Mod v2/Content/Paks/~mods",  # com uma pasta embrulhando
        "Nome do Mod/v2/Content/Paks/~mods",
    ],
)
def test_mod_sem_a_pasta_do_projeto_entra_na_pasta_certa(tmp_path, dentro):
    """O nome da pasta do projeto muda de jogo para jogo, então os mods são publicados sem ele."""
    arquivos = {"%s/Roupa_P.%s" % (dentro, ext): b"x" for ext in ("pak", "utoc", "ucas")}
    pacote = _importar(tmp_path, arquivos)
    assert sorted(pacote.addons[0].arquivos) == [
        "%s/Roupa_P.pak" % MODS,
        "%s/Roupa_P.ucas" % MODS,
        "%s/Roupa_P.utoc" % MODS,
    ]


def test_subpastas_dentro_de_mods_continuam_de_pe(tmp_path):
    pacote = _importar(tmp_path, {"~mods/Roupa/Roupa_P.pak": b"x"})
    assert pacote.addons[0].arquivos == ("%s/Roupa/Roupa_P.pak" % MODS,)


# ---- conteúdo original que esconde os mods (sfpaks do Days Gone) ---------------------
def _sfpaks(jogo) -> Path:
    return jogo.pasta / "jogoteste" / "content" / "sfpaks"


def _com_sfpaks(jogo) -> Path:
    pasta = _sfpaks(jogo)
    pasta.mkdir(parents=True)
    (pasta / "original.pak").write_bytes(b"conteudo do jogo")
    return pasta


def _mm_com_mod(jogo, tmp_path: Path, nome: str = "mod"):
    arm = Armazenamento(tmp_path / "dados")
    arm.salvar_jogos([jogo])
    mm = ModManager(arm)
    mm.importar(jogo, criar_zip(tmp_path / ("%s.zip" % nome), {"paks/%s.pak" % nome: b"novo"}))
    return mm


def test_days_gone_de_verdade_sabe_da_sfpaks():
    assert catalogo.por_id("daysgone").pastas_que_escondem_mods == ("bendgame/content/sfpaks/",)
    assert not catalogo.por_id("silenthill2").pastas_que_escondem_mods  # só o Days Gone precisa


def test_pasta_que_esconde_mods_nao_pode_ser_pasta_de_mod():
    with pytest.raises(ValueError):
        catalogo._unreal("x", "X", "Proj", None, esconde_mods="proj/content/paks/~mods/")


def test_instalar_desliga_a_pasta_que_esconde_os_mods(jogo_no_perfil, tmp_path):
    jogo = jogo_no_perfil
    pasta = _com_sfpaks(jogo)
    mm = _mm_com_mod(jogo, tmp_path)
    (chave,) = [s.chave for s in mm.situacao(jogo)]

    plano = mm.prever(jogo, [chave], [])
    assert plano.desligar_conteudo == ["sfpaks"]  # a prévia diz antes

    assert mm.aplicar(jogo, plano).feitos
    desligada = pasta.with_name("sfpaks.desligada-pelo-mod-manager")
    assert not pasta.exists()
    assert desligada.is_dir()
    assert (desligada / "original.pak").read_bytes() == b"conteudo do jogo"  # nada foi apagado

    mm.desinstalar(jogo, chave)  # saiu o último mod
    assert pasta.is_dir()
    assert not desligada.exists()
    assert (pasta / "original.pak").read_bytes() == b"conteudo do jogo"


def test_segundo_mod_nao_mexe_na_pasta_de_novo_e_o_nome_so_volta_no_fim(jogo_no_perfil, tmp_path):
    jogo = jogo_no_perfil
    pasta = _com_sfpaks(jogo)
    mm = _mm_com_mod(jogo, tmp_path, "um")
    mm.importar(jogo, criar_zip(tmp_path / "dois.zip", {"paks/dois.pak": b"novo"}))
    um, dois = sorted(s.chave for s in mm.situacao(jogo))

    mm.aplicar(jogo, mm.prever(jogo, [um], []))
    plano = mm.prever(jogo, [dois], [])
    assert plano.desligar_conteudo == []  # já está desligada
    assert mm.aplicar(jogo, plano).feitos

    mm.desinstalar(jogo, um)
    assert not pasta.exists()  # ainda tem mod instalado
    mm.desinstalar(jogo, dois)
    assert pasta.is_dir()


def test_jogo_sem_essa_pasta_nao_ganha_aviso_nenhum(jogo_no_perfil, tmp_path):
    """Sem a pasta no disco (desinstalada, ou outro jogo), a prévia não fala nela."""
    jogo = jogo_no_perfil
    mm = _mm_com_mod(jogo, tmp_path)
    (chave,) = [s.chave for s in mm.situacao(jogo)]
    assert mm.prever(jogo, [chave], []).desligar_conteudo == []


def test_pasta_desligada_que_ja_existe_nao_e_sobrescrita(jogo_no_perfil, tmp_path):
    """Sobra de uma tentativa anterior: o app não decide qual das duas é a boa."""
    jogo = jogo_no_perfil
    pasta = _com_sfpaks(jogo)
    antiga = pasta.with_name("sfpaks.desligada-pelo-mod-manager")
    antiga.mkdir()
    (antiga / "velho.pak").write_bytes(b"de antes")
    mm = _mm_com_mod(jogo, tmp_path)
    (chave,) = [s.chave for s in mm.situacao(jogo)]

    resultado = mm.aplicar(jogo, mm.prever(jogo, [chave], []))
    assert resultado.feitos  # o mod entra; só a pasta do jogo não foi mexida
    assert any("sfpaks" in a for a in resultado.avisos)
    assert (pasta / "original.pak").exists()
    assert (antiga / "velho.pak").read_bytes() == b"de antes"


# ---- UE4SS: a lista de mods ligados (mods.txt) ---------------------------------------
MODS_TXT_ORIGINAL = (
    "\ufeffCheatManagerEnablerMod : 0\r\nBPModLoaderMod : 1\r\n\r\n; Built-in keybinds, do not move up!\r\n"
    "Keybinds : 1\r\n"
)


def _ler(caminho: Path) -> str:
    """Sem traduzir o fim de linha (read_text só aceita newline= no Python 3.13; o CI é 3.12)."""
    with caminho.open(encoding="utf-8", newline="") as f:
        return f.read()


@pytest.fixture
def jogo_com_ue4ss(catalogo_de_teste, tmp_path: Path):
    """O jogo com o UE4SS já instalado: a pasta Mods e o mods.txt que vêm no zip dele."""
    jogo = detector.identificar_pasta(_instalar_jogo(tmp_path / "Jogo Unreal"))
    lista = jogo.pasta / "testeue" / "binaries" / "win64" / "mods" / "mods.txt"
    lista.parent.mkdir(parents=True)
    lista.write_text(MODS_TXT_ORIGINAL, encoding="utf-8", newline="")
    return jogo, lista


def _mm(jogo, tmp_path: Path):
    arm = Armazenamento(tmp_path / "dados")
    arm.salvar_jogos([jogo])
    return ModManager(arm)


def test_mod_de_script_liga_e_desliga_a_linha_dele_no_mods_txt(jogo_com_ue4ss, tmp_path):
    jogo, lista = jogo_com_ue4ss
    mm = _mm(jogo, tmp_path)
    mm.importar(jogo, criar_zip(tmp_path / "mod.zip", {"InfiniteAmmo/dlls/main.dll": b"MZ", "mods.txt": "x"}))
    (chave,) = [s.chave for s in mm.situacao(jogo)]

    mm.aplicar(jogo, mm.prever(jogo, [chave], []))
    texto = _ler(lista)
    assert "InfiniteAmmo : 1\r\n" in texto
    assert texto.startswith("\ufeffCheatManagerEnablerMod : 0\r\n")  # marca e linhas de antes intactas
    assert texto.endswith("; Built-in keybinds, do not move up!\r\nKeybinds : 1\r\n")  # entrou antes do aviso
    assert mm.conferir_arquivos(jogo).tudo_certo  # o app sabe que foi ele que mexeu

    mm.desinstalar(jogo, chave)
    assert _ler(lista) == MODS_TXT_ORIGINAL


@pytest.mark.parametrize("pasta", ["TesteUE/Binaries/Win64/Mods", "Mods", "Meu Mod/Mods"])
def test_mods_txt_do_pacote_nunca_vai_para_o_jogo(jogo_com_ue4ss, tmp_path, pasta):
    """Ele apagaria as linhas dos outros mods. O app só acrescenta a linha do mod que está entrando."""
    jogo, lista = jogo_com_ue4ss
    mm = _mm(jogo, tmp_path)
    arquivos = {pasta + "/InfiniteAmmo/Scripts/main.lua": "--", pasta + "/mods.txt": "InfiniteAmmo : 1"}
    mm.importar(jogo, criar_zip(tmp_path / "mod.zip", arquivos))
    mm.importar(jogo, criar_zip(tmp_path / "outro.zip", {"Outro/Scripts/main.lua": "--"}))
    primeiro, segundo = sorted(s.chave for s in mm.situacao(jogo))

    mm.aplicar(jogo, mm.prever(jogo, [primeiro], []))
    mm.aplicar(jogo, mm.prever(jogo, [segundo], []))
    texto = _ler(lista)
    assert "BPModLoaderMod : 1\r\n" in texto and "InfiniteAmmo : 1\r\n" in texto and "Outro : 1\r\n" in texto

    mm.desinstalar(jogo, primeiro)
    assert "InfiniteAmmo" not in _ler(lista) and "Outro : 1\r\n" in _ler(lista)
    mm.desinstalar(jogo, segundo)
    assert _ler(lista) == MODS_TXT_ORIGINAL


def test_pacote_com_varias_pastas_liga_so_as_que_sao_mod(jogo_com_ue4ss, tmp_path):
    jogo, lista = jogo_com_ue4ss
    mm = _mm(jogo, tmp_path)
    raiz = "TesteUE/Binaries/Win64/Mods/"
    arquivos = {raiz + "Um/Scripts/main.lua": "--", raiz + "Dois/dlls/main.dll": b"MZ", raiz + "shared/util.lua": "--"}
    mm.importar(jogo, criar_zip(tmp_path / "mod.zip", arquivos))
    (chave,) = [s.chave for s in mm.situacao(jogo)]
    mm.aplicar(jogo, mm.prever(jogo, [chave], []))
    texto = _ler(lista)
    assert "Um : 1\r\n" in texto and "Dois : 1\r\n" in texto and "shared" not in texto
    mm.desinstalar(jogo, chave)
    assert _ler(lista) == MODS_TXT_ORIGINAL


def test_lista_que_termina_em_quebra_de_linha_nao_ganha_linha_em_branco(jogo_com_ue4ss, tmp_path):
    from bestafera_modmanager.nucleo import mods_txt

    jogo, lista = jogo_com_ue4ss
    lista.write_text("A : 1\n", encoding="utf-8", newline="")
    mods_txt.ligar(jogo, "B")
    assert _ler(lista) == "A : 1\nB : 1\n"


def test_mod_de_script_que_o_app_esqueceu_sai_com_a_linha_dele(jogo_com_ue4ss, tmp_path):
    jogo, lista = jogo_com_ue4ss
    pacote = criar_zip(tmp_path / "mod.zip", {"InfiniteAmmo/dlls/main.dll": b"MZ"})
    for _ in range(2):  # na segunda vez o mod já está no jogo, sem registro
        shutil.rmtree(tmp_path / "dados", ignore_errors=True)
        mm = _mm(jogo, tmp_path)
        mm.importar(jogo, pacote)
        (chave,) = [s.chave for s in mm.situacao(jogo)]
        mm.aplicar(jogo, mm.prever(jogo, [chave], []))
    assert mm.desinstalar(jogo, chave) == []
    assert _ler(lista) == MODS_TXT_ORIGINAL
    assert not (lista.parent / "InfiniteAmmo").exists()


def test_mod_de_pak_nao_encosta_no_mods_txt(jogo_com_ue4ss, tmp_path):
    jogo, lista = jogo_com_ue4ss
    mm = _mm(jogo, tmp_path)
    mm.importar(jogo, criar_zip(tmp_path / "roupa.zip", {"%s/Roupa_P.pak" % MODS: b"x"}))
    (chave,) = [s.chave for s in mm.situacao(jogo)]
    mm.aplicar(jogo, mm.prever(jogo, [chave], []))
    assert _ler(lista) == MODS_TXT_ORIGINAL


def test_linha_que_ja_existe_desligada_e_ligada_sem_duplicar(jogo_com_ue4ss, tmp_path):
    jogo, lista = jogo_com_ue4ss
    lista.write_text(MODS_TXT_ORIGINAL.replace("BPModLoaderMod : 1", "InfiniteAmmo : 0"), encoding="utf-8", newline="")
    mm = _mm(jogo, tmp_path)
    mm.importar(jogo, criar_zip(tmp_path / "mod.zip", {"InfiniteAmmo/Scripts/main.lua": "--"}))
    (chave,) = [s.chave for s in mm.situacao(jogo)]
    mm.aplicar(jogo, mm.prever(jogo, [chave], []))
    texto = _ler(lista)
    assert texto.count("InfiniteAmmo") == 1
    assert "InfiniteAmmo : 1" in texto


def test_sem_mods_txt_no_jogo_a_instalacao_segue(jogo_com_ue4ss, tmp_path):
    """Quem ainda não instalou o UE4SS não tem a lista: o mod entra e nada quebra."""
    jogo, lista = jogo_com_ue4ss
    lista.unlink()
    mm = _mm(jogo, tmp_path)
    mm.importar(jogo, criar_zip(tmp_path / "mod.zip", {"InfiniteAmmo/dlls/main.dll": b"MZ"}))
    (chave,) = [s.chave for s in mm.situacao(jogo)]
    assert mm.aplicar(jogo, mm.prever(jogo, [chave], [])).feitos
    assert not lista.exists()
