"""Jogos suportados. Para suportar um jogo novo, basta acrescentar uma linha aqui.

O Mod Manager não é só para Resident Evil: o motor (Motor) diz quais recursos o jogo tem.
Qualquer jogo do RE Engine ganha REFramework e pacotes com modinfo.ini. Jogos de outros motores
usam só a instalação de arquivos com backup e precisam de `pastas_de_mod` (e de
`subpasta_executavel`, se o exe não fica na raiz): fora dessas pastas nenhum mod grava nada.
"""

from __future__ import annotations

from .modelos import DefinicaoJogo, Motor


def _unreal(
    jogo_id: str,
    nome: str,
    projeto: str,
    steam_appid: int | None,
    *,
    executavel: str = "",
    pasta_de_mods: str = "",
    no_perfil: str = "",
    esconde_mods: str = "",
) -> DefinicaoJogo:
    """Um jogo da Unreal Engine 4 ou 5 com mods em .pak.

    Todo jogo da Unreal guarda o conteúdo numa pasta com o nome do projeto ("SB", "BendGame"...),
    e o motor carrega sozinho os .pak que estiverem em `<projeto>/Content/Paks/~mods`: o til põe a
    pasta por último na ordem alfabética, então o mod entra depois (e por cima) do conteúdo do
    jogo. Nada é sobrescrito: o .pak do jogo continua onde está.

    Nos jogos mais novos (IO Store, da UE5 em diante) o mod vem em três arquivos com o mesmo nome:
    .pak, .utoc (o índice) e .ucas (os dados). Eles só funcionam juntos, por isso `extensoes_em_par`.

    Com o UE4SS no jogo (veja nucleo/frameworks.py), ele também carrega
    mods de script em Lua e mods em DLL, que ficam em `Binaries/Win64/Mods/<Nome do mod>/`, e mods
    de Blueprint, que são .pak da pasta `Content/Paks/LogicMods`. Cada mod dessa pasta Mods só
    roda com a linha dele ligada no `Mods/mods.txt`, e quem cuida disso é nucleo/mods_txt.py.

    Em jogo que lê os mods da pasta do perfil (`no_perfil`) só valem os .pak: o UE4SS é uma DLL ao
    lado do executável, na pasta do jogo, e o app ainda não mistura os dois lugares.

    Nem todo jogo lê os mods da pasta do jogo: com `no_perfil` (caminho dentro de %LOCALAPPDATA%)
    e `pasta_de_mods` (relativa a ela), tudo acontece na pasta do perfil do usuário e o jogo não é
    tocado. É o caso do Days Gone (veja nucleo/destino.py).
    """
    pasta_mods = pasta_de_mods or "%s/content/paks/~mods/" % projeto.lower()
    mods_de_script = "" if no_perfil else "%s/binaries/win64/mods/" % projeto.lower()
    logic_mods = "" if no_perfil else "%s/content/paks/logicmods/" % projeto.lower()
    pastas_de_mod = (pasta_mods, *(p for p in (mods_de_script, logic_mods) if p))
    return DefinicaoJogo(
        jogo_id,
        nome,
        ((executavel or "%s-Win64-Shipping.exe" % projeto).lower(),),
        steam_appid,
        Motor.UNREAL,
        subpasta_executavel="%s/Binaries/Win64" % projeto,
        pasta_de_mods_no_perfil=no_perfil,
        pastas_que_escondem_mods=(esconde_mods,) if esconde_mods else (),
        pastas_de_mod=pastas_de_mod,
        pasta_para_soltos=pasta_mods,
        extensoes_soltas=(".pak", ".utoc", ".ucas", ".sig"),
        extensoes_em_par=((".utoc", ".ucas"),),
        # Mod de script do UE4SS vem como uma pasta com o nome dele e um Scripts/ ou dlls/ dentro.
        pasta_para_pastas_soltas=mods_de_script,
        pastas_de_conteudo=("scripts", "dlls") if mods_de_script else (),
        pastas_de_dll=(mods_de_script,) if mods_de_script else (),
        lista_de_mods=(mods_de_script, "mods.txt") if mods_de_script else (),
    )


def _payday2(jogo_id: str, nome: str, executavel: str) -> DefinicaoJogo:
    """As duas versões do PAYDAY 2 (veja o comentário em JOGOS) só mudam no id, no nome e no exe."""
    return DefinicaoJogo(
        jogo_id,
        nome,
        (executavel,),
        218620,
        Motor.DIESEL,
        pastas_de_mod=(
            "assets/mod_overrides/",  # texturas, modelos e sons (só arquivos, o próprio jogo lê)
            "mods/",  # mods Lua do SuperBLT (cada um numa pasta com mod.txt)
            "maps/",  # mapas personalizados (BeardLib)
        ),
        pastas_de_framework=(("mods/base/", "SuperBLT"), ("mods/beardlib/", "BeardLib")),
        pastas_por_arquivo=(
            ("mod.txt", "mods/", ""),  # mod Lua do SuperBLT
            ("main.xml", "maps/", "<level"),  # mapa do BeardLib (o main.xml declara a fase)
            ("main.xml", "mods/", ""),  # outro mod do BeardLib
        ),
        pasta_para_pastas_soltas="assets/mod_overrides/",
        site_de_mods="https://modworkshop.net/g/payday-2",
        icone_de_mods="mascara_payday2.png",  # desenho em pixel, feito no tamanho do botão
        # Pastas do banco de assets do Diesel que um mod de mod_overrides costuma trazer.
        pastas_de_conteudo=(
            "anims",
            "effects",
            "environments",
            "fonts",
            "gamedata",
            "guis",
            "movies",
            "physic_effects",
            "settings",
            "shaders",
            "soundbanks",
            "strings",
            "units",
        ),
    )


JOGOS: tuple[DefinicaoJogo, ...] = (
    DefinicaoJogo("re2", "Resident Evil 2", ("re2.exe",), 883710, Motor.RE_ENGINE, "RE2"),
    DefinicaoJogo("re3", "Resident Evil 3", ("re3.exe",), 952060, Motor.RE_ENGINE, "RE3"),
    DefinicaoJogo("re4", "Resident Evil 4", ("re4.exe",), 2050650, Motor.RE_ENGINE, "RE4"),
    DefinicaoJogo("re7", "Resident Evil 7", ("re7.exe",), 418370, Motor.RE_ENGINE, "RE7"),
    DefinicaoJogo("re8", "Resident Evil Village", ("re8.exe",), 1196590, Motor.RE_ENGINE, "RE8"),
    # Demais jogos da lista "Supported Games" do README do REFramework. Executáveis e prefixos
    # copiados de shared/sdk/GameIdentity.cpp do REFramework (tabela exe -> jogo e m_target_name);
    # appid conferido na página da Steam de cada jogo. O primeiro executável é o que abre o jogo
    # fora da Steam (GOG ou pasta manual). Demos e versões de teste ficam de fora.
    # pak_mods=True: jogos em que o REFramework tem "PAK Directory Loading" (IntegrityCheckBypass,
    # TDB 81+) e o carregamento pela pasta foi feito e corrigido para o jogo (commits #1538, #1577
    # do REFramework). Onimusha: Way of the Sword também é TDB 82, mas fica de fora até alguém testar.
    DefinicaoJogo("re9", "Resident Evil Requiem", ("re9.exe",), 3764200, Motor.RE_ENGINE, "RE9", pak_mods=True),
    DefinicaoJogo("dmc5", "Devil May Cry 5", ("devilmaycry5.exe", "dmc5.exe"), 601150, Motor.RE_ENGINE, "DMC5"),
    DefinicaoJogo("sf6", "Street Fighter 6", ("streetfighter6.exe", "sf6.exe"), 1364780, Motor.RE_ENGINE, "SF6"),
    DefinicaoJogo(
        "mhrise", "Monster Hunter Rise", ("monsterhunterrise.exe", "mhrise.exe"), 1446780, Motor.RE_ENGINE, "MHRISE"
    ),
    DefinicaoJogo(
        "mhwilds",
        "Monster Hunter Wilds",
        ("monsterhunterwilds.exe", "mhwilds.exe"),
        2246340,
        Motor.RE_ENGINE,
        "MHWILDS",
        pak_mods=True,
    ),
    DefinicaoJogo(
        "mhstories3",
        "Monster Hunter Stories 3: Twisted Reflection",
        ("monster_hunter_stories_3_twisted_reflection.exe",),
        2852190,
        Motor.RE_ENGINE,
        "MHSTORIES3",
        pak_mods=True,
    ),
    DefinicaoJogo("dd2", "Dragon's Dogma 2", ("dd2.exe",), 2054970, Motor.RE_ENGINE, "DD2"),
    DefinicaoJogo("drdr", "Dead Rising Deluxe Remaster", ("drdr.exe",), 2527390, Motor.RE_ENGINE, "DRDR"),
    DefinicaoJogo(
        "ggr",
        "Ghosts 'n Goblins Resurrection",
        ("makaimura_gg_re.exe", "makaimura.exe"),
        1375400,
        Motor.RE_ENGINE,
        "GGR",
    ),
    DefinicaoJogo("gs456", "Apollo Justice: Ace Attorney Trilogy", ("gs456.exe",), 2187220, Motor.RE_ENGINE, "GS456"),
    DefinicaoJogo(
        "kunitsu", "Kunitsu-Gami: Path of the Goddess", ("kunitsugami.exe",), 2510710, Motor.RE_ENGINE, "KUNITSU"
    ),
    DefinicaoJogo(
        "onimusha2", "Onimusha 2: Samurai's Destiny", ("onimusha2.exe",), 3046600, Motor.RE_ENGINE, "ONIMUSHA2"
    ),
    DefinicaoJogo(
        "onimusha_wots",
        "Onimusha: Way of the Sword",
        ("onimushawots.exe",),
        2638890,
        Motor.RE_ENGINE,
        "ONIMUSHA_WOTS",
    ),
    DefinicaoJogo(
        "starforce",
        "Mega Man Star Force Legacy Collection",
        ("starforce.exe", "megamanstarforce.exe", "mmstarforce.exe"),
        3500390,
        Motor.RE_ENGINE,
        "STARFORCE",
    ),
    # Fora do RE Engine. Cyberpunk 2077: exe em bin/x64 (Steam, GOG e Epic). Mods .archive em
    # archive/pc/mod (sem carregador) e mods de script nas pastas de cada framework (Lua do CET,
    # redscript, TweakXL, Input Loader, plugins do RED4ext). Os frameworks em si só entram pela aba
    # Frameworks (nucleo/frameworks.py), conferidos pelo SHA-256 da release oficial. REDmod precisa
    # do redMod.exe e fica de fora.
    DefinicaoJogo(
        "cyberpunk2077",
        "Cyberpunk 2077",
        ("cyberpunk2077.exe",),
        1091500,
        Motor.REDENGINE,
        subpasta_executavel="bin/x64",
        pastas_de_mod=(
            "archive/pc/mod/",
            "bin/x64/plugins/cyber_engine_tweaks/mods/",  # mods Lua do CET
            "r6/scripts/",  # redscript (.reds)
            "r6/tweaks/",  # TweakXL (.yaml, .tweak)
            "r6/input/",  # Input Loader (.xml)
            "red4ext/plugins/",  # plugins do RED4ext (DLL, com confirmação reforçada)
        ),
        pasta_para_soltos="archive/pc/mod/",
        extensoes_soltas=(".archive", ".xl"),
        pastas_de_dll=("red4ext/plugins/",),
        extensoes_script=(".reds",),
        pastas_de_framework=(
            ("bin/x64/", "Cyber Engine Tweaks / RED4ext"),  # version.dll, winmm.dll e plugins ao lado do exe
            ("red4ext/", "RED4ext"),
            ("engine/tools/", "redscript"),
            ("engine/config/base/", "redscript"),
            ("r6/config/", "redscript"),
            # Plugins do RED4ext que o app instala como framework (o resto de red4ext/plugins/ é mod).
            ("red4ext/plugins/archivexl/", "ArchiveXL"),
            ("red4ext/plugins/tweakxl/", "TweakXL"),
            ("red4ext/plugins/codeware/", "Codeware"),
        ),
        pastas_sem_suporte=(
            ("mods/", "REDmod"),
            ("engine/", "engine/config (.ini)"),
        ),
    ),
    # PAYDAY 2 (Diesel). Duas versões: a atual, 64-bit (Diesel 3.0, desde 2026, PAYDAY2.exe), e a
    # antiga, 32-bit (payday2_win32_release.exe), que ainda dá para jogar por um branch da Steam. São
    # duas entradas (mesmo appid) para a lista mostrar qual está instalada; o detector prefere a
    # primeira se os dois exes estiverem na mesma pasta. As duas leem mods de arquivos em
    # assets/mod_overrides/ (sem carregador) e mods Lua em mods/ e maps/, que precisam do SuperBLT.
    # O SuperBLT da 64-bit só entra pela aba Frameworks (nucleo/frameworks.py); o da 32-bit não sai
    # pelo GitHub e o app só mostra o link do site oficial.
    # Atomic Heart (Unreal Engine 4): projeto "AtomicHeart", mods .pak em
    # AtomicHeart/Content/Paks/~mods. Conferido na instalação da Steam.
    _unreal("atomicheart", "Atomic Heart", "AtomicHeart", 668580),
    # Days Gone (Unreal Engine 4): o jogo NÃO lê mods da pasta dele. O .pak vai para a pasta Paks
    # dentro de %LOCALAPPDATA%\BendGame\Saved, que é onde ficam também as configurações e os
    # saves da versão da Steam (conferido na instalação). O único arquivo da pasta do jogo que o
    # app mexe é a pasta sfpaks: ela serve o conteúdo original por cima do mod, e o jogo só mostra
    # o mod quando ela está desligada (renomeada).
    _unreal(
        "daysgone",
        "Days Gone",
        "BendGame",
        1259420,
        executavel="DaysGone.exe",
        pasta_de_mods="paks/",
        no_perfil="BendGame/Saved",
        esconde_mods="bendgame/content/sfpaks/",
    ),
    # SILENT HILL 2 (remake, Unreal Engine 5): o conteúdo fica na pasta do projeto, "SHProto", e o
    # motor carrega sozinho os .pak de SHProto/Content/Paks/~mods. Mods de script (UE4SS) ficam de
    # fora por enquanto. Conferido na instalação da Steam.
    _unreal("silenthill2", "SILENT HILL 2", "SHProto", 2124490),
    _payday2("payday2", "PAYDAY 2", "payday2.exe"),
    _payday2("payday2_legacy", "PAYDAY 2 (legacy)", "payday2_win32_release.exe"),
)


# Versões do mesmo jogo da loja que o app lista separadas (o exe e as regras mudam), mas que são um
# jogo só fora dele: mesmo appid, mesma capa. Versão -> jogo principal. O site mostra só o principal.
VERSOES: dict[str, str] = {"payday2_legacy": "payday2"}


# Série de cada jogo, para agrupar a lista quando ela cresce. Nomes de série são nomes próprios e
# não se traduzem; jogo fora destas séries fica em "Outros jogos" (texto traduzido na tela).
# O teste confere que todo id daqui existe no catálogo.
SERIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Resident Evil", ("re2", "re3", "re4", "re7", "re8", "re9")),
    ("Monster Hunter", ("mhrise", "mhwilds", "mhstories3")),
    ("Onimusha", ("onimusha2", "onimusha_wots")),
    ("PAYDAY", ("payday2", "payday2_legacy")),
)


def serie(jogo_id: str) -> str:
    """Nome da série do jogo, ou "" se ele não faz parte de nenhuma de SERIES."""
    return next((nome for nome, ids in SERIES if jogo_id in ids), "")


def ordem_da_serie(jogo_id: str) -> int:
    """Posição da série em SERIES (jogos sem série vão para o fim)."""
    return next((i for i, (_, ids) in enumerate(SERIES) if jogo_id in ids), len(SERIES))


def por_id(jogo_id: str) -> DefinicaoJogo | None:
    return next((j for j in JOGOS if j.id == jogo_id), None)


def por_executavel(nome_arquivo: str) -> DefinicaoJogo | None:
    nome = nome_arquivo.lower()
    return next((j for j in JOGOS if nome in j.executaveis), None)
