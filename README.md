<p align="center"><img src="docs/assets/banner.png" alt="BestaFera Mod Manager: safety-first mod manager for Windows games" width="100%"></p>

# BestaFera Mod Manager

Mod manager for Windows games, by **NegativoPai**. Every change to a game goes through a file-by-file preview, a backup and a SHA-256 check, and can be undone.

**[Website](https://negativopai.github.io/BestaFeraModManager/)** · **[Português](#português)**

## Supported games

| Engine | Games | Mods |
|---|---|---|
| RE Engine | Every game REFramework supports (19): Resident Evil 2, 3, 4, 7, Village, Requiem, Devil May Cry 5, Street Fighter 6, Monster Hunter Rise, Wilds, Stories 3, Dragon's Dogma 2 and others | `reframework/`, `natives/`, `.pak` (numbered patch, or `pak_mods/` where REFramework loads it), `modinfo.ini` packages |
| REDengine 4 | Cyberpunk 2077 | `.archive`, redscript, TweakXL, Input Loader, RED4ext plugins. Frameworks (RED4ext, redscript, ArchiveXL, TweakXL, Codeware) installed from their official releases. Cyber Engine Tweaks is on hold ([why](https://github.com/maximegmd/CyberEngineTweaks/issues/1102)) |
| Unreal Engine | SILENT HILL 2 (remake), Atomic Heart and Days Gone | `.pak` (with `.utoc` and `.ucas` when the game uses them) in `~mods`. With UE4SS in the game, installed by hand: Lua script mods, DLL mods and Blueprint mods in `LogicMods`; the app writes the mod's line in `mods.txt`. The app does not install UE4SS in these games (Atomic Heart needs the community build, SILENT HILL 2 a newer one); the Frameworks tab says so and links to the official page. Days Gone reads mods from the user profile folder, and the app turns off the folder that would hide them |
| Diesel | PAYDAY 2 and PAYDAY 2 (legacy, old 32-bit) | `assets/mod_overrides`, Lua mods in `mods/`, BeardLib maps in `maps/`. SuperBLT (64-bit) installed from its official release; its basemod and BeardLib are downloaded from pinned GitHub commits and every file is checked by SHA-256. Legacy only links to the official SuperBLT site |

Steam, Game Pass, Epic and GOG installs are detected. Interface in English, Brazilian Portuguese and Latin American Spanish.

## How it works

1. **Import.** A `.zip` or folder is read before anything is extracted: file count and total size limits, compression ratio (zip bombs), duplicate names that only differ in case, links and junctions, executables and Windows scripts. Packages that belong to another game are recognized by their paths and refused. The extracted copy goes to a per-game library.
2. **Rules per engine.** Each game in `dominio/catalogo.py` declares its mod folders; anything outside them refuses the whole package. DLLs only go where the game loads plugins and need explicit confirmation.
3. **Preview.** Every file to be written, every original that will be backed up and every code file (DLL, Lua, ASI) with its SHA-256.
4. **Apply.** A journal is written first, originals are backed up and verified by hash, files are copied atomically. If the app crashes mid-install, the next start rolls it back.
5. **Undo.** Uninstall, "Undo last apply" and "Restore original game" put back the originals only when their hash matches.

Network access goes through one module (`infra/rede.py`): HTTPS only, GitHub hosts only, also on redirects. No telemetry. Game tools (REFramework, Cyberpunk frameworks, SuperBLT) are installed only when the release publishes a SHA-256 and the download matches it. App updates are checked against an Ed25519 signature of `SHA256SUMS.txt` ([docs/ASSINATURA.md](docs/ASSINATURA.md)).

## Install

Download `BestaFeraModManager-Setup.exe` from [Releases](../../releases). Per-user install, no administrator rights. Each release is built by GitHub Actions and ships with a signed `SHA256SUMS.txt` and a build provenance attestation:

```
gh attestation verify BestaFeraModManager-Setup.exe --repo NegativoPai/BestaFeraModManager
```

Data lives in `%LOCALAPPDATA%\BestaFera Mod Manager` (library, backups, activity, logs). The uninstaller asks: restore the games and delete this folder, or keep the mods and the folder, so a new install recognizes them.

## Build from source

Python 3.12+ on Windows.

```
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
python -m pytest -q
python -m bestafera_modmanager
```

`ferramentas\GERAR EXE.bat` builds the `.exe`. The installer is built by the release workflow.

```
src/bestafera_modmanager/
  dominio/   data, errors, catalog and security policy (no imports from other layers)
  infra/     disk (safe paths, atomic writes), network allowlist, storage
  nucleo/    import, install/rollback, preview, .pak, frameworks, diagnostics
  ui/        PySide6 interface; talks only to aplicacao.py
tests/       pytest suite (also runs the UI headless)
ferramentas/ build the .exe, generate the website, check hashes
```

The code and comments are in Portuguese; [docs/CODE-MAP.md](docs/CODE-MAP.md) maps the folders and translates the terms. Architecture and the rules a change must keep: [docs/ARQUITETURA.md](docs/ARQUITETURA.md) (Portuguese).

## Development

- CI runs `ruff` and the full test suite on `windows-latest` for every push and pull request; `main` only takes pull requests with green CI and signed commits.
- Bugs and security findings become regression tests (zip slip, zip bombs, path tricks, interrupted installs, hash mismatches, forged downloads).
- Dependencies are pinned by hash and Actions by commit SHA. Releases are drafted by CI and signed offline by the maintainer before publishing.
- Much of the code was written with an AI assistant (Claude). Design, security decisions, review and testing on real games are done by the maintainer, and every change goes through the same CI and tests.

Contributions are welcome: read [CONTRIBUTING.md](.github/CONTRIBUTING.md). Report vulnerabilities privately as described in [SECURITY.md](.github/SECURITY.md). [Code of conduct](.github/CODE_OF_CONDUCT.md) · [name and logo](docs/TRADEMARK.md).

## License

Copyright (C) 2026 NegativoPai. [GPL-3.0-or-later](LICENSE): you can use, study, change and share the program; whoever distributes it, changed or not, has to offer the source under the same license. The name and logo are not covered by the license ([docs/TRADEMARK.md](docs/TRADEMARK.md)).

The app downloads and installs third-party tools that are not part of it, such as [REFramework](https://github.com/praydog/REFramework) by praydog (MIT), [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) (MIT), [SuperBLT](https://github.com/diesel-modding/PAYDAY2-SuperBLT) (GPL-3.0) and [BeardLib](https://github.com/diesel-modding/PAYDAY-2-BeardLib) (MIT). The [SuperBLT basemod](https://github.com/diesel-modding/PAYDAY2-SuperBLT-Lua) (MIT) is downloaded from GitHub at a pinned commit; the app only ships its SHA-256 list (`recursos/superblt-basemod.sha256`). Uses Qt for Python (LGPL). Not affiliated with any game company.

---

## Português

Gerenciador de mods para jogos de Windows, feito pelo **NegativoPai**. Toda mudança no jogo passa por prévia arquivo por arquivo, backup e conferência por SHA-256, e pode ser desfeita.

**[Site](https://negativopai.github.io/BestaFeraModManager/)** · **[English](#bestafera-mod-manager)**

### Jogos suportados

| Motor | Jogos | Mods |
|---|---|---|
| RE Engine | Todos os que o REFramework suporta (19): Resident Evil 2, 3, 4, 7, Village, Requiem, Devil May Cry 5, Street Fighter 6, Monster Hunter Rise, Wilds, Stories 3, Dragon's Dogma 2 e outros | `reframework/`, `natives/`, `.pak` (patch numerado, ou `pak_mods/` onde o REFramework carrega de lá), pacotes com `modinfo.ini` |
| REDengine 4 | Cyberpunk 2077 | `.archive`, redscript, TweakXL, Input Loader e plugins do RED4ext. Os frameworks (RED4ext, redscript, ArchiveXL, TweakXL, Codeware) vêm da release oficial de cada um. O Cyber Engine Tweaks está suspenso ([entenda](https://github.com/maximegmd/CyberEngineTweaks/issues/1102)) |
| Unreal Engine | SILENT HILL 2 (remake), Atomic Heart e Days Gone | `.pak` (com `.utoc` e `.ucas` quando o jogo usa) na pasta `~mods`. Com o UE4SS no jogo, instalado à mão: mods de script em Lua, mods em DLL e mods de Blueprint em `LogicMods`; a linha do mod no `mods.txt` quem escreve é o app. Nesses jogos o app não instala o UE4SS (no Atomic Heart ele tem de ser o da comunidade e no SILENT HILL 2 um mais novo); a aba Frameworks explica e dá o link. No Days Gone os mods ficam na pasta do perfil do usuário, e o app desliga a pasta que esconderia eles |
| Diesel | PAYDAY 2 e PAYDAY 2 (legacy, a antiga 32-bit) | `assets/mod_overrides`, mods Lua em `mods/` e mapas do BeardLib em `maps/`. O SuperBLT da 64-bit vem da release oficial; o basemod dele e o BeardLib vêm de um commit fixo do GitHub, com o SHA-256 de cada arquivo conferido. No legacy o app só mostra o link do site oficial do SuperBLT |

Reconhece instalação da Steam, do Game Pass, da Epic e da GOG. Interface em português do Brasil, inglês e espanhol da América Latina.

### Como funciona

1. **Importar.** O `.zip` ou a pasta é lido antes de extrair: limite de quantidade e tamanho, taxa de compressão (zip bomba), nomes repetidos que só mudam maiúsculas, links e junções, programas e scripts do Windows. Mod de outro jogo é reconhecido pelos caminhos e recusado. A cópia vai para a biblioteca do jogo.
2. **Regras por motor.** Cada jogo em `dominio/catalogo.py` declara as pastas de mod; qualquer arquivo fora delas recusa o pacote inteiro. DLL só onde o jogo carrega plugins, com confirmação reforçada.
3. **Prévia.** Cada arquivo que será gravado, cada original que vai para o backup e cada arquivo de código (DLL, Lua, ASI) com SHA-256.
4. **Aplicar.** Primeiro grava um diário, depois faz backup dos originais conferido por hash e copia de forma atômica. Se o app cair no meio, a próxima abertura desfaz.
5. **Desfazer.** Desinstalar, "Desfazer última aplicação" e "Restaurar jogo original" só devolvem o original se o hash bater.

A rede passa por um módulo só (`infra/rede.py`): só HTTPS e só hosts do GitHub, inclusive nos redirecionamentos. Sem telemetria. Ferramentas de jogo (REFramework, frameworks do Cyberpunk, SuperBLT) só instalam se a release publicar o SHA-256 e o download bater. As atualizações do app são conferidas por uma assinatura Ed25519 do `SHA256SUMS.txt` ([docs/ASSINATURA.md](docs/ASSINATURA.md)).

### Instalar

Baixe o `BestaFeraModManager-Setup.exe` em [Releases](../../releases). Instala só para o seu usuário, sem administrador. Cada release é gerada pelo GitHub Actions e sai com um `SHA256SUMS.txt` assinado e um atestado de origem:

```
gh attestation verify BestaFeraModManager-Setup.exe --repo NegativoPai/BestaFeraModManager
```

Os dados ficam em `%LOCALAPPDATA%\BestaFera Mod Manager` (biblioteca, backups, atividade, logs). O desinstalador pergunta: restaurar os jogos e apagar essa pasta, ou manter os mods e a pasta, para uma nova instalação reconhecer tudo.

### Gerar do código

Python 3.12 ou mais novo, no Windows.

```
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
python -m pytest -q
python -m bestafera_modmanager
```

O `ferramentas\GERAR EXE.bat` gera o `.exe`. O instalador é gerado pelo workflow de release.

```
src/bestafera_modmanager/
  dominio/   dados, erros, catálogo e política de segurança (não importa de outra camada)
  infra/     disco (caminho seguro, escrita atômica), lista de hosts da rede, armazenamento
  nucleo/    importação, instalar/desfazer, prévia, .pak, frameworks, diagnóstico
  ui/        interface em PySide6; só conversa com o aplicacao.py
tests/       testes com pytest (a interface também roda sem tela)
ferramentas/ gerar o .exe, gerar o site, conferir hash
```

Código e comentários em português. As camadas e as regras que uma mudança tem de respeitar estão em [docs/ARQUITETURA.md](docs/ARQUITETURA.md), e [docs/CODE-MAP.md](docs/CODE-MAP.md) mapeia as pastas para quem lê em inglês.

### Desenvolvimento

- O CI roda `ruff` e todos os testes no `windows-latest` em todo push e pull request; a `main` só aceita pull request com CI verde e commits assinados.
- Bug e falha de segurança viram teste de regressão (zip slip, zip bomba, truque de caminho, instalação interrompida, hash que não bate, download trocado).
- Dependências travadas por hash e Actions fixadas por SHA. A release sai em rascunho pelo CI e é assinada fora do GitHub pelo mantenedor antes de publicar.
- Boa parte do código foi escrita com um assistente de IA (Claude). As decisões, a segurança, a revisão e o teste nos jogos de verdade são do mantenedor, e toda mudança passa pelo mesmo CI e pelos mesmos testes.

Contribuições são bem-vindas: leia o [CONTRIBUTING.md](.github/CONTRIBUTING.md). Falha de segurança, em particular, pelo [SECURITY.md](.github/SECURITY.md). [Código de conduta](.github/CODE_OF_CONDUCT.md) · [nome e logo](docs/TRADEMARK.md).

### Licença

Copyright (C) 2026 NegativoPai. [GPL-3.0-or-later](LICENSE): você pode usar, estudar, alterar e compartilhar; quem distribuir o programa, alterado ou não, tem de oferecer o código-fonte sob a mesma licença. O nome e a logo não entram na licença ([docs/TRADEMARK.md](docs/TRADEMARK.md)).

O app baixa e instala ferramentas de terceiros que não fazem parte dele, como o [REFramework](https://github.com/praydog/REFramework) do praydog (MIT), o [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) (MIT), o [SuperBLT](https://github.com/diesel-modding/PAYDAY2-SuperBLT) (GPL-3.0) e o [BeardLib](https://github.com/diesel-modding/PAYDAY-2-BeardLib) (MIT). O [basemod do SuperBLT](https://github.com/diesel-modding/PAYDAY2-SuperBLT-Lua) (MIT) vem de um commit fixo do GitHub, e o app só guarda a lista de SHA-256 dele (`recursos/superblt-basemod.sha256`). Usa Qt for Python (LGPL). Sem ligação com nenhuma empresa de jogos.
