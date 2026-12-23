## O que muda / What changes

<!-- Em 2 a 5 linhas, do ponto de vista de quem usa o Mod Manager. -->

## Por quê / Why

<!-- O problema ou o pedido que originou a mudança. -->

## Riscos e segurança / Risks and security

<!-- O que pode quebrar e o que foi revisado. "Nenhum" quando for o caso. -->

- [ ] `python -m ruff check src tests ferramentas`
- [ ] `python -m ruff format --check src tests ferramentas`
- [ ] `python -m pytest -q`
- [ ] Comportamento novo vem com teste; bug corrigido vem com o teste que falhava antes.
