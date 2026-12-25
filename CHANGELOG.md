# Changelog do BestaFera Mod Manager

## 0.1.1
- **Barra lateral recolhida:** o botão ao lado de JOGOS, ou **Ctrl+B**, deixa só os ícones dos jogos e abre espaço para a lista de mods. O nome do jogo aparece ao parar o mouse no ícone, e o app lembra a escolha.
- **Atalhos de teclado:** buscar, importar, ver a prévia, trocar de aba e procurar jogos sem o mouse. **F1**, ou **Atalhos** no rodapé, abre a lista completa.
- **Prévia:** a coluna que diz o que acontece com cada arquivo não corta mais a frase, nas três línguas.
- **Mods em `.7z` e `.rar`:** o app continua sem abrir esses arquivos, mas agora explica o que fazer: extrair e arrastar a pasta.
- **Atividade:** abrir a aba com o histórico cheio não congela mais a janela. Antes ela parava por vários segundos a cada visita, e os cliques nas outras abas se acumulavam.
- **Diagnóstico:** a aba não prende mais o app quando o Windows recusa a gravação na pasta do jogo. Antes a verificação nunca terminava, as outras abas ficavam desligadas e a janela não fechava. Agora ela termina e avisa que a pasta está bloqueada.

## 0.1.0
Primeira versão, com os jogos da RE Engine, Cyberpunk 2077, PAYDAY 2 e os primeiros da Unreal Engine.

**Jogos**
- **RE Engine:** todos os jogos que o REFramework suporta. Mods de arquivos, scripts e plugins do REFramework e mods em `.pak`, sem tocar nos `.pak` do jogo.
- **Cyberpunk 2077:** mods `.archive`, redscript, TweakXL, Input Loader e plugins do RED4ext. Os mods Lua do Cyber Engine Tweaks estão suspensos por enquanto.
- **PAYDAY 2** (o atual e o legacy): `mod_overrides`, mods Lua do SuperBLT e mapas do BeardLib.
- **SILENT HILL 2** (o remake), **Atomic Heart** e **Days Gone**: os mods em `.pak` vão para a pasta que o próprio motor carrega por último, então nenhum arquivo do jogo é sobrescrito. Mod que vem só com os arquivos soltos no zip vai sozinho para a pasta certa, e mod pela metade (o `.utoc` sem o `.ucas`) é recusado dizendo o que falta.
- **UE4SS** no SILENT HILL 2 e no Atomic Heart: instalado à mão, o carregador é reconhecido e o app cuida dos mods de script em Lua, em DLL e de Blueprint. A linha do mod no `mods.txt` é escrita ao instalar e tirada ao desinstalar, sem mexer nas linhas dos outros mods. A aba Frameworks explica qual UE4SS cada jogo pede e leva até a página oficial.
- **Days Gone:** o jogo lê os mods da pasta dele dentro do perfil do Windows, e é lá que o app instala, com o mesmo backup e desfazer. A pasta `sfpaks`, que mostraria o conteúdo original por cima do mod, é renomeada com aviso na prévia e volta ao nome original quando o último mod sai.

**Segurança**
- Prévia arquivo por arquivo antes de qualquer mudança, backup do que é substituído e botão para desfazer.
- Programas e scripts do Windows dentro de um mod recusam o pacote inteiro. DLL aparece com o SHA-256 e só entra com a sua confirmação.
- O app só acessa o GitHub, e só quando você pede. Sem conta e sem telemetria.
- A atualização pelo próprio app só abre um instalador assinado para aquela versão.

**Uso**
- **Aba Mods em três formatos:** grade com capas, detalhes ou lista compacta, no botão **Exibir**. Cada jogo lembra o seu.
- **Grupos na lateral:** os jogos vêm agrupados por série, e o botão **+** cria os seus grupos. Dá para arrastar um jogo para dentro.
- **Cores e temas:** a cor do app acompanha a capa do jogo aberto, ou fica fixa na que você escolher. São quatro temas de fundo: Grafite, Neon, Cofre e Névoa.
- **Estados com ícone:** erro, aviso, instalado e o que vai ser removido têm desenho próprio, para ninguém depender só da cor.
- Interface em português, inglês e espanhol.
