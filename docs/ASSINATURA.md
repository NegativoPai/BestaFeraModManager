# Assinatura das releases

O atualizador do app só abre um instalador listado num `SHA256SUMS.txt` **assinado pela chave do
mantenedor**. A chave pública está fixa no código (`CHAVES_DE_RELEASE` em
`src/bestafera_modmanager/nucleo/assinatura.py`); a privada fica só com o mantenedor, nunca no GitHub.

## Por que

Conferir o SHA-256 que o GitHub publica do instalador contra o `SHA256SUMS.txt` da release não
basta. As duas coisas saem do mesmo lugar: quem conseguir subir arquivos na release (conta ou token do
mantenedor vazado) troca o instalador e o `SHA256SUMS.txt` juntos, e o app instalaria o arquivo falso em
todo mundo que clicasse em "Atualizar agora". A assinatura acrescenta uma coisa que o atacante não tem.

Opções avaliadas (dezembro de 2026):

| Opção | Protege se a conta do GitHub for tomada? | Custo e dependências | Decisão |
|---|---|---|---|
| Assinatura offline Ed25519 (`ssh-keygen -Y sign`) | Sim: a chave não está no GitHub | Grátis; `ssh-keygen` já vem no Windows; verificação em Python puro, sem biblioteca nova | **Escolhida** |
| Atestado de origem (Sigstore) conferido pelo app | Não: quem toma a conta roda o próprio workflow e gera atestado válido | Exigiria `sigstore`/`cryptography` e acessar servidores fora do GitHub (TUF, Rekor), o que quebra a regra "só GitHub" | Continua no build e é conferido antes de assinar |
| Authenticode (SignPath Foundation, Azure Artifact Signing) | Depende do fluxo de aprovação do serviço | Aprovação externa (SignPath) ou validação de identidade restrita a alguns países (Azure) | Pode vir depois, por cima, para tirar o aviso do SmartScreen |

## Como a release é assinada

A chave privada nunca entra no GitHub, no CI nem em nenhum serviço automático: quem assina é sempre o
mantenedor, no computador dele, depois de conferir que o instalador publicado foi gerado pelo workflow
`release.yml` a partir do commit da tag. A release sai em rascunho, recebe o `SHA256SUMS.txt.sig` e só
então é publicada à mão. Se a tupla `CHAVES_DE_RELEASE` estiver vazia, o atualizador fica desligado
(falha fechado) e manda o usuário para a página da release.


## Conferir uma release (qualquer pessoa)

Crie um arquivo `allowed_signers` com uma linha (a chave é a de `CHAVES_DE_RELEASE`):

```
NegativoPai namespaces="bestafera-modmanager-release" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILXlhv14QChIWqZcmpwgJdDxGrrMhUu31/UwkSYaiK6f
```

e rode no `cmd`, na pasta com os arquivos da release:

```bat
ssh-keygen -Y verify -f allowed_signers -I NegativoPai -n bestafera-modmanager-release -s SHA256SUMS.txt.sig < SHA256SUMS.txt
```

## Formato e regras do app

- Formato SSHSIG do OpenSSH, chave `ssh-ed25519`, hash `sha512`, namespace `bestafera-modmanager-release`.
  Uma assinatura da mesma chave feita para outra coisa (outro namespace) não vale.
- A chave que vem dentro da assinatura não é confiada: tem de ser igual, byte a byte, a uma de
  `CHAVES_DE_RELEASE`. Campo a mais, versão diferente, campo reservado preenchido: recusado.
- Ed25519 conferido em Python puro (`infra/ed25519.py`, RFC 8032) com as checagens estritas: S < L,
  pontos com codificação canônica, chave de ordem pequena recusada. Testado com os vetores da RFC, com
  assinaturas reais do `ssh-keygen` e, onde a `cryptography` estiver instalada, contra o OpenSSL.
- O `SHA256SUMS.txt` começa com `# versao: vX.Y.Z`, e essa versão tem de ser a da tag. Assim um instalador
  antigo, com assinatura verdadeira, não passa como versão nova se for posto numa tag maior.
- A assinatura é conferida nos bytes exatos baixados, antes de ler o `SHA256SUMS.txt`. Depois vêm as
  outras checagens: versão, hash do GitHub igual ao do arquivo assinado, hash e tamanho do download, e
  hash de novo antes de abrir.

## Trocar de chave

- **Troca planejada:** gere a chave nova, ponha as duas em `CHAVES_DE_RELEASE`, publique uma versão
  assinada com a antiga. Quando a maioria tiver atualizado, tire a antiga numa versão assinada pela nova.
- **Chave perdida (sem vazamento):** quem está numa versão que só conhece a chave perdida não consegue
  mais se atualizar pelo app. Publique a versão com a chave nova e avise nas notas para baixar pelo GitHub
  uma vez.
- **Chave vazada:** pare de publicar, gere chave nova, publique uma versão que confie **só** na nova e
  avise em destaque (README, notas, Security Advisory) para todos baixarem pelo GitHub e conferirem.
  Versões antigas do app continuariam aceitando assinaturas da chave vazada.

## O que isto não cobre

- Um computador do mantenedor comprometido no momento de assinar. Por isso a chave tem senha, fica fora
  do computador e o atestado de origem é conferido antes de assinar: só é assinado o build público do
  commit confirmado.
- Código malicioso que o próprio mantenedor deixou entrar sem perceber (por exemplo, um commit empurrado
  por quem tomou a conta e que ninguém revisou). A assinatura prova que o mantenedor aprovou aquele
  commit, não que ele está livre de problemas.
- Alguém esconder uma versão nova (mostrar a antiga como "mais recente"). O app nunca volta de versão,
  então o pior caso é ficar sem aviso de atualização.
