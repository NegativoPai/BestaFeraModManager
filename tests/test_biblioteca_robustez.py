"""A biblioteca aguenta o que vem torto: metadados corrompidos, variantes de mesmo nome num lote
e downloads que não podem se acumular."""

from __future__ import annotations

import json

import pytest
from conftest import criar_zip

from bestafera_modmanager.dominio.erros import ModManagerErro
from bestafera_modmanager.dominio.modelos import Configuracao
from bestafera_modmanager.nucleo import leitor_pacote


def test_metadados_corrompidos_nao_derrubam_a_biblioteca(mm, arm, jogo, tmp_path):
    """Um .bf_pacote.json estragado (disco cheio, edição à mão) levantava ValueError e a aba
    Mods inteira parava de listar. Agora vale como metadados ausentes."""
    mm.importar(jogo, criar_zip(tmp_path / "a.zip", {"reframework/autorun/a.lua": "a"}))
    mm.importar(jogo, criar_zip(tmp_path / "b.zip", {"reframework/autorun/b.lua": "b"}))
    (arm.pasta_biblioteca(jogo) / "a" / leitor_pacote.METADADOS).write_text("{quebrado", encoding="utf-8")
    (arm.pasta_biblioteca(jogo) / "b" / leitor_pacote.METADADOS).write_text("[1, 2]", encoding="utf-8")
    assert sorted(s.pacote.id for s in mm.situacao(jogo)) == ["a", "b"]
    mm.importar(jogo, criar_zip(tmp_path / "c.zip", {"reframework/autorun/c.lua": "c"}))
    assert sorted(s.pacote.id for s in mm.situacao(jogo)) == ["a", "b", "c"]


def test_procurar_versao_anterior_nao_rele_a_biblioteca_inteira(mm, arm, jogo, tmp_path, monkeypatch):
    """No lote, cada zip relia todos os pacotes da biblioteca para achar a versão anterior
    (200 pacotes, 20 zips: 18,6 s). Com a identidade gravada, só o pacote que bate é lido."""
    for i in range(5):
        mm.importar(jogo, criar_zip(tmp_path / ("m%d.zip" % i), {"reframework/autorun/m%d.lua" % i: "x"}))
    lidos: list[str] = []
    ler = leitor_pacote.ler
    monkeypatch.setattr(leitor_pacote, "ler", lambda pasta, pid, *a, **k: lidos.append(pid) or ler(pasta, pid, *a, **k))
    modinfo = "name = Novo\nauthor = Fulano\n"
    mm.importar(jogo, criar_zip(tmp_path / "Novo.zip", {"modinfo.ini": modinfo, "reframework/autorun/n.lua": "1"}))
    assert not {"m%d" % i for i in range(5)} & set(lidos)
    # e a versão nova ainda é reconhecida pela identidade, mesmo com outro nome de arquivo
    r = mm.importar_com_novidades(
        jogo, criar_zip(tmp_path / "Novo v2.zip", {"modinfo.ini": modinfo, "reframework/autorun/n.lua": "2"})
    )
    assert r.e_atualizacao and len(mm.situacao(jogo)) == 6


def _zip_em_bytes(arquivos: dict[str, str]) -> bytes:
    import io
    import zipfile

    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for nome, conteudo in arquivos.items():
            z.writestr(nome, conteudo)
    return b.getvalue()


def test_variantes_com_o_mesmo_nome_num_zip_de_zips_viram_dois_pacotes(mm, jogo, tmp_path):
    """ "Opção A/mod.zip" e "Opção B/mod.zip": antes o segundo substituía o primeiro na biblioteca
    e a tela dizia "atualização"."""
    pack = criar_zip(
        tmp_path / "pack.zip",
        {
            "Opcao A/mod.zip": _zip_em_bytes({"natives/STM/a.tex": "a"}),
            "Opcao B/mod.zip": _zip_em_bytes({"natives/STM/b.tex": "b"}),
            "Extra/outro.zip": _zip_em_bytes({"natives/STM/c.tex": "c"}),
        },
    )
    r = mm.importar_varios(jogo, [pack])
    assert not r.falhas and not any(x.e_atualizacao for x in r.importados)
    assert sorted(s.pacote.id for s in mm.situacao(jogo)) == ["opcao-a-mod", "opcao-b-mod", "outro"]
    # importar o mesmo pack de novo dá os mesmos ids: vira atualização, não pacote novo
    r = mm.importar_varios(jogo, [pack])
    assert len(mm.situacao(jogo)) == 3 and not r.falhas


def test_variantes_com_o_mesmo_nome_numa_pasta_de_zips(mm, jogo, tmp_path):
    for opcao in ("A", "B"):
        (tmp_path / "downloads" / opcao).mkdir(parents=True)
        (tmp_path / "downloads" / opcao / "mod.zip").write_bytes(_zip_em_bytes({"natives/STM/%s.tex" % opcao: "x"}))
    r = mm.importar_varios(jogo, [tmp_path / "downloads"])
    assert not r.falhas
    assert sorted(s.pacote.id for s in mm.situacao(jogo)) == ["a-mod", "b-mod"]


def test_dois_arquivos_com_o_mesmo_nome_no_lote_nao_se_sobrescrevem(mm, jogo, tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "y").mkdir()
    a = criar_zip(tmp_path / "x" / "Mod.zip", {"natives/STM/a.tex": "a"})
    b = criar_zip(tmp_path / "y" / "mod.zip", {"natives/STM/b.tex": "b"})
    r = mm.importar_varios(jogo, [a, b])
    assert len(r.importados) == 1 and [f.arquivo for f in r.falhas] == ["mod.zip"]
    assert "mesmo nome" in r.falhas[0].motivo
    [linha] = mm.situacao(jogo)
    assert [ad.arquivos for ad in linha.pacote.addons] == [("natives/STM/a.tex",)]


def test_downloads_do_reframework_nao_se_acumulam(mm, arm, jogo, tmp_path, monkeypatch):
    """Cada zip baixado ou escolhido ficava em downloads/ para sempre, um por versão."""
    from bestafera_modmanager.nucleo import reframework

    monkeypatch.setattr(reframework, "conferir_zip_oficial", lambda _zip: None)
    downloads = arm.pasta_jogo(jogo) / "downloads"
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    zip_a = criar_zip(tmp_path / "a" / "REFramework.zip", {"dinput8.dll": b"dll a"})
    zip_b = criar_zip(tmp_path / "b" / "REFramework.zip", {"dinput8.dll": b"dll b"})
    copia_a, _, _ = mm.preparar_zip_reframework(jogo, zip_a)  # o usuário desistiu desta
    copia_b, _, _ = mm.preparar_zip_reframework(jogo, zip_b)
    assert not copia_a.exists() and copia_b.exists()
    mm.instalar_reframework_zip(jogo, copia_b)
    assert not list(downloads.glob("*"))
    assert zip_a.exists() and zip_b.exists()  # os arquivos do usuário nunca são apagados
    mm.instalar_reframework_zip(jogo, zip_a)  # zip fora de downloads/: instala e não apaga
    assert zip_a.exists()


def test_sobra_de_importacao_interrompida_sai_no_proximo_lote(mm, arm, jogo, tmp_path):
    biblioteca = arm.pasta_biblioteca(jogo)
    sobra = biblioteca / ".importando_mod-antigo"
    (sobra / "natives").mkdir(parents=True)
    (sobra / "natives" / "grande.pak").write_bytes(b"x" * 1000)
    mm.importar_varios(jogo, [criar_zip(tmp_path / "novo.zip", {"natives/STM/a.tex": "a"})])
    assert not sobra.exists() and (biblioteca / "novo").is_dir()


def test_modinfo_gigante_nao_trava_nem_enche_a_tela(mm, jogo, tmp_path):
    """O arquivo é relido a cada listagem: um texto de dezenas de MB travaria o app para sempre."""
    ini = "name=%s\ndescription=%s\nauthor=Alguém\n" % ("N" * 1000, "D" * 5000) + "x" * 5_000_000
    mm.importar(jogo, criar_zip(tmp_path / "mod.zip", {"modinfo.ini": ini, "natives/STM/a.tex": b"t"}))
    (situacao,) = mm.situacao(jogo)
    assert len(situacao.addon.nome) == 200 and len(situacao.addon.descricao) == 2000
    assert situacao.addon.autor == "Alguém"


# ---- arquivos de dados estragados (disco com falha ou edição à mão) ------------------------
ESTRAGADOS = [b'[{"id": "re2"', b"\xff\xfe\x00", b'{"a": 1}', b"[1, null, {}]"]


@pytest.mark.parametrize("conteudo", ESTRAGADOS)
def test_jogos_json_estragado_nao_impede_de_abrir(arm, conteudo):
    (arm.raiz / "jogos.json").write_bytes(conteudo)
    assert arm.carregar_jogos() == []
    if conteudo != ESTRAGADOS[-1]:  # nesse, o arquivo se lê e só as linhas são ignoradas
        assert (arm.raiz / "jogos.json.estragado").read_bytes() == conteudo


@pytest.mark.parametrize("conteudo", ESTRAGADOS)
def test_perfis_json_estragado_vira_lista_vazia(arm, jogo, conteudo):
    pasta = arm.pasta_jogo(jogo)
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "perfis.json").write_bytes(conteudo)
    assert arm.carregar_perfis(jogo) == []


@pytest.mark.parametrize("conteudo", [*ESTRAGADOS[:2], b'{"registros": 5}', b'{"registros": {"a/b": {"nada": 1}}}'])
def test_estado_json_estragado_para_e_explica(arm, jogo, conteudo):
    """Nunca vale como "nada instalado": o app esqueceria os mods e os backups que estão no jogo."""
    caminho = arm.pasta_jogo(jogo) / "estado.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(conteudo)
    with pytest.raises(ModManagerErro, match="estragado"):
        arm.carregar_estado(jogo)
    assert caminho.read_bytes() == conteudo


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("idioma", []),
        ("geometria", 5),
        ("verificar_atualizacoes", "nao"),
        ("boas_vindas_vista", 1),
        ("escala", True),
        ("ultimo_jogo", None),
    ],
)
def test_config_com_tipo_errado_volta_ao_padrao(arm, campo, valor):
    (arm.raiz / "config.json").write_text(json.dumps({campo: valor, "tema": "neon"}), encoding="utf-8")
    config = arm.carregar_config()
    assert getattr(config, campo) == getattr(Configuracao(), campo)
    assert config.tema == "neon"  # o resto continua valendo


def test_config_com_caractere_invalido_pode_ser_gravada_de_novo(arm):
    (arm.raiz / "config.json").write_text('{"grupos_de_jogos": [{"nome": "a\\ud800", "jogos": []}]}', encoding="utf-8")
    config = arm.carregar_config()
    arm.salvar_config(config)
    assert arm.carregar_config().grupos_de_jogos[0].nome == "a?"
