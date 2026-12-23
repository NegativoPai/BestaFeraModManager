## Novidades / What's new

{novidades}

Lista completa / Full list: [CHANGELOG](https://github.com/NegativoPai/BestaFeraModManager/blob/main/CHANGELOG.md)

## Instalar / Install

Esta release é a versão **{versao}** (o nome do instalador não muda a cada versão).
This release is version **{versao}** (the installer name stays the same in every release).

Baixe o **BestaFeraModManager-Setup.exe** abaixo, em Assets. Instala só para o seu usuário, não pede administrador, e o desinstalador pergunta se você quer devolver os jogos ao original.
Download **BestaFeraModManager-Setup.exe** from Assets below. It installs for your user only, never asks for administrator rights, and the uninstaller asks whether you want to restore your games.

## Conferir o download / Verify the download

Os arquivos foram gerados pelo GitHub Actions a partir do código público deste repositório.
These files were built by GitHub Actions from this repository's public source code.

SHA-256 do instalador / Installer SHA-256:
`{sha256}`

    Get-FileHash .\BestaFeraModManager-Setup.exe -Algorithm SHA256
    gh attestation verify .\BestaFeraModManager-Setup.exe --repo NegativoPai/BestaFeraModManager

O SHA256SUMS.txt é assinado pelo mantenedor (SHA256SUMS.txt.sig), e o atualizador do app só aceita o instalador com essa assinatura. Como conferir à mão: [docs/ASSINATURA.md](https://github.com/NegativoPai/BestaFeraModManager/blob/main/docs/ASSINATURA.md).
SHA256SUMS.txt is signed by the maintainer (SHA256SUMS.txt.sig), and the in-app updater only accepts the installer with that signature. How to check it by hand: [docs/ASSINATURA.md](https://github.com/NegativoPai/BestaFeraModManager/blob/main/docs/ASSINATURA.md).

O app ainda não tem assinatura digital paga, então o SmartScreen pode mostrar "Editor desconhecido". Se o hash bater, clique em "Mais informações" e "Executar assim mesmo".
The app has no paid code-signing certificate yet, so SmartScreen may show "Unknown publisher". If the hash matches, click "More info" and "Run anyway".

Feito com bastante ajuda de IA, revisado e testado por NegativoPai. / Built with heavy AI assistance, reviewed and tested by NegativoPai.
