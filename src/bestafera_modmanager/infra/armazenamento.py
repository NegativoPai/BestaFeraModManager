"""Onde o Mod Manager guarda seus dados e como os modelos viram JSON.

Estrutura (padrão %LOCALAPPDATA%/BestaFera Mod Manager, ou a variável BESTAFERA_DADOS):
    config.json                     preferências (idioma, atualizações, janela)
    atividade.jsonl                 histórico do que o Mod Manager fez (uma linha por evento)
    jogos.json                      jogos conhecidos (detectados ou adicionados)
    <jogo>/estado.json              o que está instalado (fonte da verdade)
    <jogo>/diario.json              instalação em andamento (existe só durante ela)
    <jogo>/perfis.json              perfis salvos
    <jogo>/pontos.json              pontos de restauração (o que estava instalado antes de cada Aplicar)
    <jogo>/categorias.json          categorias trocadas à mão (chave do addon -> categoria)
    <jogo>/backup/<id curto>/...    originais substituidos (nome curto: caminho longo)
    <jogo>/alterados/<data>/...     arquivos mudados por fora, salvos ao desinstalar
    <jogo>/biblioteca/<pacote>/...  pacotes importados, já extraídos
    logs/modmanager.log
<jogo> e JogoInstalado.chave (jogo + loja + marca da pasta).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
from dataclasses import asdict, fields
from pathlib import Path

from ..dominio import catalogo, grupos
from ..dominio.erros import ModManagerErro
from ..dominio.modelos import (
    ArquivoInstalado,
    Configuracao,
    EstadoJogo,
    EventoAtividade,
    JogoInstalado,
    Loja,
    Perfil,
    PontoRestauracao,
    RegistroAddon,
    normalizar_formatos,
)
from ..i18n import t
from .arquivos import gravar_bytes_atomico, gravar_json_atomico, ler_json


def ler_json_tolerante(caminho: Path) -> dict:
    """Config corrompida não pode impedir o programa de abrir: volta ao padrão."""
    try:
        dados = ler_json(caminho, {})
    except (OSError, ValueError):
        log.warning("config ilegivel, usando o padrao: %s", caminho)
        return {}
    if not isinstance(dados, dict):
        return {}
    # "\\ud800" sozinho é JSON válido, mas não é texto: gravar a configuração de novo daria erro.
    return json.loads(json.dumps(dados, ensure_ascii=False).encode("utf-8", errors="replace"))


def _ler_ou_guardar(caminho: Path, padrao: list | dict) -> list | dict:
    """Lista ou dicionário de um JSON do app. Estragado, vale o padrão, e uma cópia fica ao lado
    (".estragado") antes de o app gravar por cima: dá para recuperar à mão o que havia nele."""
    try:
        dados = ler_json(caminho, padrao)
        if isinstance(dados, type(padrao)):
            return dados
    except (OSError, ValueError):
        pass
    log.warning("arquivo ilegivel, copia guardada ao lado: %s", caminho)
    try:
        shutil.copyfile(caminho, caminho.with_name(caminho.name + ".estragado"))
    except OSError:
        log.exception("nao deu para guardar a copia de %s", caminho)
    return padrao


def gravar_bytes_atomico_texto(caminho: Path, texto: str) -> None:
    gravar_bytes_atomico(caminho, texto.encode("utf-8"))


NOME_PASTA = "BestaFera Mod Manager"
NOME_PASTA_ANTIGO = "BestaFera ModMenu"  # nome da versão de testes, antes do lançamento
_ATIVIDADE_MAX_BYTES = 1024 * 1024  # passou disso, guarda só a metade mais recente

log = logging.getLogger(__name__)


def pasta_padrao() -> Path:
    if os.environ.get("BESTAFERA_DADOS"):
        return Path(os.environ["BESTAFERA_DADOS"])
    # LOCAL (não Roaming): backups e biblioteca podem ter gigas
    base = Path(os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or Path.home() / ".local" / "share")
    _migrar_nome_antigo(base)
    return base / NOME_PASTA


def _migrar_nome_antigo(base: Path) -> None:
    """Quem testou com o nome antigo não perde backups nem biblioteca: a pasta só é renomeada."""
    antiga, nova = base / NOME_PASTA_ANTIGO, base / NOME_PASTA
    if antiga.is_dir() and not nova.exists():
        try:
            antiga.rename(nova)
            log.info("pasta de dados renomeada de %s para %s", antiga, nova)
        except OSError:
            log.warning("nao deu para renomear %s; usando a pasta nova vazia", antiga)


class Armazenamento:
    def __init__(self, raiz: Path | None = None):
        self.raiz = raiz or pasta_padrao()
        self.raiz.mkdir(parents=True, exist_ok=True)

    # ---- caminhos -----------------------------------------------------
    @property
    def pasta_atualizacao(self) -> Path:
        """Onde o instalador de uma versão nova é baixado (apagado na próxima abertura)."""
        return self.raiz / "atualizacao"

    def pasta_jogo(self, jogo: JogoInstalado) -> Path:
        return self.raiz / jogo.chave

    def pasta_backup(self, jogo: JogoInstalado, addon_chave: str) -> Path:
        curto = hashlib.sha1(addon_chave.encode("utf-8")).hexdigest()[:10]
        return self.pasta_jogo(jogo) / "backup" / curto

    def pasta_alterados(self, jogo: JogoInstalado) -> Path:
        return self.pasta_jogo(jogo) / "alterados"

    def arquivo_diario(self, jogo: JogoInstalado) -> Path:
        return self.pasta_jogo(jogo) / "diario.json"

    def pasta_biblioteca(self, jogo: JogoInstalado) -> Path:
        return self.pasta_jogo(jogo) / "biblioteca"

    def pasta_logs(self) -> Path:
        return self.raiz / "logs"

    def mover_dados(self, de: JogoInstalado, para: JogoInstalado) -> bool:
        """Leva estado, backups e biblioteca de uma pasta de jogo para outra (jogo movido)."""
        origem, destino = self.pasta_jogo(de), self.pasta_jogo(para)
        if not origem.exists() or (destino.exists() and any(destino.iterdir())):
            return False
        if destino.exists():
            destino.rmdir()
        origem.rename(destino)
        return True

    # ---- jogos ----------------------------------------------------------
    def carregar_jogos(self) -> list[JogoInstalado]:
        jogos = []
        lojas = {loja.value for loja in Loja}
        for item in _ler_ou_guardar(self.raiz / "jogos.json", []):
            if not isinstance(item, dict) or not all(isinstance(item.get(c), str) for c in ("id", "pasta", "loja")):
                continue
            definicao = catalogo.por_id(item["id"])
            if definicao and item["loja"] in lojas:  # loja desconhecida (versão futura): ignora a linha
                jogos.append(
                    JogoInstalado(definicao, Path(item["pasta"]), Loja(item["loja"]), str(item.get("id_loja", "")))
                )
        return jogos

    def salvar_jogos(self, jogos: list[JogoInstalado]) -> None:
        dados = [{"id": j.id, "pasta": str(j.pasta), "loja": j.loja.value, "id_loja": j.id_loja} for j in jogos]
        gravar_json_atomico(self.raiz / "jogos.json", dados)

    # ---- configuração ---------------------------------------------------------
    def carregar_config(self) -> Configuracao:
        dados = ler_json_tolerante(self.raiz / "config.json")
        conhecidos = {f.name for f in fields(Configuracao)}
        padrao = asdict(Configuracao())
        # Texto, número e sim/não têm de ser do tipo certo; senão vale o padrão daquele campo.
        # As listas e os dicionários são conferidos logo abaixo.
        campos = {
            k: v
            for k, v in dados.items()
            if k in conhecidos and (not isinstance(padrao[k], (str, int)) or type(v) is type(padrao[k]))
        }
        # O JSON devolve lista de dicionário onde o modelo tem grupo; o domínio sabe o que é grupo
        # de verdade e descarta o resto (arquivo de versão antiga ou editado à mão).
        campos["grupos_de_jogos"] = grupos.normalizar(campos.get("grupos_de_jogos"))
        campos["series_ocultas"] = grupos.normalizar_series(campos.get("series_ocultas"))
        campos["formatos_de_mods"] = normalizar_formatos(campos.get("formatos_de_mods"))
        return Configuracao(**campos)

    def salvar_config(self, config: Configuracao) -> None:
        gravar_json_atomico(self.raiz / "config.json", asdict(config))

    # ---- atividade -------------------------------------------------------------
    def registrar_atividade(self, evento: EventoAtividade) -> None:
        arquivo = self.raiz / "atividade.jsonl"
        try:
            with open(arquivo, "a", encoding="utf-8") as f:
                f.write(json.dumps(asdict(evento), ensure_ascii=False) + "\n")
            if arquivo.stat().st_size > _ATIVIDADE_MAX_BYTES:
                linhas = arquivo.read_text(encoding="utf-8").splitlines()
                gravar_bytes_atomico_texto(arquivo, "\n".join(linhas[len(linhas) // 2 :]) + "\n")
        except OSError:
            log.exception("nao deu para gravar a atividade")  # histórico nunca derruba uma operação

    def carregar_atividade(self, limite: int = 500) -> list[EventoAtividade]:
        arquivo = self.raiz / "atividade.jsonl"
        if not arquivo.exists():
            return []
        eventos = []
        for linha in arquivo.read_text(encoding="utf-8", errors="replace").splitlines()[-limite:]:
            try:
                eventos.append(EventoAtividade(**json.loads(linha)))
            except (ValueError, TypeError):
                continue  # linha corrompida (queda no meio da gravação): pula
        return list(reversed(eventos))

    # ---- estado ---------------------------------------------------------
    def carregar_estado(self, jogo: JogoInstalado) -> EstadoJogo:
        """O que está instalado. Aqui não há padrão possível: começar do zero faria o app esquecer
        os mods e os backups que ainda estão no jogo. Estragado, a operação para e diz o que houve."""
        caminho = self.pasta_jogo(jogo) / "estado.json"
        try:
            dados = ler_json(caminho, {})
            registros = {}
            for chave, r in dados.get("registros", {}).items():
                arquivos = [ArquivoInstalado(**a) for a in r.pop("arquivos", [])]
                registros[chave] = RegistroAddon(arquivos=arquivos, **r)
        except (ValueError, TypeError, AttributeError) as erro:
            log.exception("estado.json ilegivel: %s", caminho)
            raise ModManagerErro(
                t(
                    "O registro dos mods instalados neste jogo está estragado, e o Mod Manager não mexe no jogo sem "
                    "ele. Os mods e os backups continuam no lugar. O arquivo é {caminho}: se tiver uma cópia boa, "
                    "ponha de volta e abra o app de novo.",
                    caminho=caminho,
                )
            ) from erro
        return EstadoJogo(
            registros=registros,
            hash_executavel=dados.get("hash_executavel", ""),
            assinatura_executavel=dados.get("assinatura_executavel", ""),
            pastas_pendentes=dados.get("pastas_pendentes", []),
        )

    def salvar_estado(self, jogo: JogoInstalado, estado: EstadoJogo) -> None:
        gravar_json_atomico(self.pasta_jogo(jogo) / "estado.json", asdict(estado))

    # ---- perfis ---------------------------------------------------------
    def carregar_categorias(self, jogo: JogoInstalado) -> dict[str, str]:
        dados = _ler_ou_guardar(self.pasta_jogo(jogo) / "categorias.json", {})
        return {str(k): str(v) for k, v in dados.items()}

    def salvar_categorias(self, jogo: JogoInstalado, categorias: dict[str, str]) -> None:
        gravar_json_atomico(self.pasta_jogo(jogo) / "categorias.json", categorias)

    def carregar_perfis(self, jogo: JogoInstalado) -> list[Perfil]:
        perfis = []
        for item in _ler_ou_guardar(self.pasta_jogo(jogo) / "perfis.json", []):
            try:
                perfis.append(Perfil(**item))
            except TypeError:
                log.warning("perfil ilegivel, ignorado")
        return perfis

    def salvar_perfis(self, jogo: JogoInstalado, perfis: list[Perfil]) -> None:
        gravar_json_atomico(self.pasta_jogo(jogo) / "perfis.json", [asdict(p) for p in perfis])

    # ---- pontos de restauração ------------------------------------------
    def carregar_pontos(self, jogo: JogoInstalado) -> list[PontoRestauracao]:
        """Do mais antigo para o mais recente. Linha estranha (arquivo mexido à mão) é ignorada."""
        try:
            dados = ler_json(self.pasta_jogo(jogo) / "pontos.json", [])
        except (OSError, ValueError):
            log.warning("pontos.json ilegivel; desfazer fica sem historico")
            return []
        pontos = []
        for item in dados if isinstance(dados, list) else []:
            try:
                addons = {str(k): str(v) for k, v in dict(item["addons"]).items()}
                pontos.append(PontoRestauracao(float(item["quando"]), addons))
            except (KeyError, TypeError, ValueError):
                continue
        return pontos

    def salvar_pontos(self, jogo: JogoInstalado, pontos: list[PontoRestauracao]) -> None:
        gravar_json_atomico(self.pasta_jogo(jogo) / "pontos.json", [asdict(p) for p in pontos])
