"""Sistema visual: cores, tamanhos e o QSS. Nada de cor solta em outro arquivo.

Direção: ferramenta séria, não "app gerado". Uma cor de destaque só, fundo em três níveis, sem
gradiente, sem emoji, cantos de 6px, espaçamento em múltiplos de 4.

O tema (TEMAS) define as superfícies e a cor padrão. A cor de destaque vem do tema, de uma cor fixa
escolhida nas Configurações ou do jogo aberto (CORES_POR_JOGO, tiradas da capa de cada um).

Cor de jogo pode ser vermelha ou amarela, que também são as cores de erro e aviso. Por isso estado
nunca é dito só pela cor: vem sempre com o ícone dele (recursos/estado_*.svg) e com texto.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..dominio import catalogo
from ..i18n import marcar
from .recursos import caminho

_CHECK = caminho("check.svg").as_posix()
# seta das caixas de escolha: sem ela, um QComboBox estilizado parece um botão comum
_SETA_BAIXO = caminho("seta_baixo.svg").as_posix()
_SETA_CIMA = caminho("seta_cima.svg").as_posix()

FONTE = '"Segoe UI", "Inter", "Noto Sans", sans-serif'

# superfícies, do fundo para a frente (as do tema grafite; `definir` troca pelas do tema escolhido)
FUNDO = "#121418"
PAINEL = "#1a1d23"
ALTERNADO = "#1d2027"  # linha sim, linha não das listas
ELEVADO = "#23272f"
SOB_O_MOUSE = "#2a2f38"
BORDA = "#2f343e"
BORDA_FORTE = "#3d4350"
# texto
TEXTO = "#e8eaed"
TEXTO_FRACO = "#9ba3af"
TEXTO_SOBRE_CAPA = "#c3c9d3"  # texto fraco no cabeçalho, em cima da capa desfocada do jogo
TEXTO_APAGADO = "#868e9b"  # 5,6:1 no fundo e 4,5:1 no elevado (WCAG AA)
# destaque (`definir` troca os quatro de uma vez)
DESTAQUE = "#4ea8de"
DESTAQUE_HOVER = "#6bb9e6"
DESTAQUE_FUNDO = "#16303f"  # seleção e realce discreto
SOBRE_DESTAQUE = "#0b1a24"  # texto em cima de um botão com a cor de destaque

# cor -> (destaque, hover, fundo, texto em cima), todas conferidas sobre o grafite
DESTAQUES: dict[str, tuple[str, str, str, str]] = {
    "azul": ("#4ea8de", "#6bb9e6", "#16303f", "#0b1a24"),
    "roxo": ("#a78bfa", "#bba5fc", "#2a2347", "#160f2e"),
    "rosa": ("#f472b6", "#f78fc6", "#40192f", "#2a0a1c"),
    "turquesa": ("#2dd4bf", "#5eead4", "#123a36", "#04211e"),
    "cinza": ("#c3c9d3", "#d7dce3", "#2b3039", "#15181d"),
}
NOMES_DESTAQUE = {
    "azul": marcar("Azul-gelo"),
    "roxo": marcar("Roxo"),
    "rosa": marcar("Rosa"),
    "turquesa": marcar("Turquesa"),
    "cinza": marcar("Cinza"),
}
DESTAQUE_PADRAO = "azul"
# Valores de Configuracao.cor_destaque que não são uma cor fixa.
COR_DO_JOGO = "jogo"
COR_DO_TEMA = "tema"
NOMES_COR_AUTOMATICA = {COR_DO_JOGO: marcar("Acompanhar o jogo"), COR_DO_TEMA: marcar("Cor do tema")}


@dataclass(frozen=True)
class Tema:
    nome: str
    fundo: str
    painel: str
    alternado: str
    elevado: str
    sob_o_mouse: str
    borda: str
    borda_forte: str
    texto_apagado: str  # muda com o tema para manter 4,5:1 em cima do elevado
    destaque: str


TEMAS: dict[str, Tema] = {
    "grafite": Tema(
        marcar("Grafite"), FUNDO, PAINEL, ALTERNADO, ELEVADO, SOB_O_MOUSE, BORDA, BORDA_FORTE, TEXTO_APAGADO, DESTAQUE
    ),
    "neon": Tema(
        marcar("Neon"),
        fundo="#140f1f",
        painel="#1c152b",
        alternado="#201931",
        elevado="#281f3b",
        sob_o_mouse="#31274a",
        borda="#382c50",
        borda_forte="#4d3e6b",
        texto_apagado="#8f93a6",
        destaque="#e27bf0",
    ),
    "cofre": Tema(
        marcar("Cofre"),
        fundo="#0c1524",
        painel="#122034",
        alternado="#15243a",
        elevado="#1a2c46",
        sob_o_mouse="#213655",
        borda="#263c5b",
        borda_forte="#36517a",
        texto_apagado="#929cab",
        destaque="#7ba2ff",
    ),
    "nevoa": Tema(
        marcar("Névoa"),
        fundo="#191d1c",
        painel="#212625",
        alternado="#252a29",
        elevado="#2b3130",
        sob_o_mouse="#343b39",
        borda="#3a4240",
        borda_forte="#4b5553",
        texto_apagado="#99a29f",
        destaque="#b7c4bd",
    ),
}
TEMA_PADRAO = "grafite"

# A cor que marca a capa de cada jogo. Só a cor principal: as outras três saem dela (_derivar), que
# também clareia o que ficaria difícil de ler. Jogo sem linha aqui usa a cor do tema.
CORES_POR_JOGO: dict[str, str] = {
    "atomicheart": "#e0a13c",
    "cyberpunk2077": "#f5dc1e",
    "daysgone": "#5fb8c9",
    "dd2": "#d9a05b",
    "dmc5": "#2fcfc4",
    "drdr": "#ff5252",
    "ggr": "#5b93ff",
    "gs456": "#6a9bf0",
    "kunitsu": "#e8607a",
    "mhrise": "#c9b458",
    "mhstories3": "#5cc3f0",
    "mhwilds": "#d98f3a",
    "onimusha2": "#a9bf3a",
    "onimusha_wots": "#c9a25f",
    "payday2": "#4aa3f0",
    "re2": "#f0605f",
    "re3": "#f0605f",
    "re4": "#f0605f",
    "re7": "#e8793f",
    "re8": "#d8c48a",
    "re9": "#e2606a",
    "sf6": "#8f7bff",
    "silenthill2": "#b7c4bd",
    "starforce": "#3fb5f5",
}
_CONTRASTE_MINIMO = 4.5  # WCAG AA para texto comum
# estado
OK = "#3ecf8e"
AVISO = "#f2c94c"
ERRO = "#f2545b"
OK_FUNDO = "#123326"
AVISO_FUNDO = "#3a3115"
ERRO_FUNDO = "#3d1a1d"

COR_GRAVIDADE = {"ok": OK, "aviso": AVISO, "erro": ERRO}
FUNDO_GRAVIDADE = {"ok": OK_FUNDO, "aviso": AVISO_FUNDO, "erro": ERRO_FUNDO}


def _canais(cor: str) -> tuple[int, int, int]:
    return int(cor[1:3], 16), int(cor[3:5], 16), int(cor[5:7], 16)


def _misturar(de: str, para: str, quanto: float) -> str:
    """`de` com uma parte (0 a 1) de `para`."""
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * quanto) for a, b in zip(_canais(de), _canais(para), strict=True))


def contraste(a: str, b: str) -> float:
    """Contraste entre duas cores, de 1 a 21 (WCAG)."""

    def luminancia(cor: str) -> float:
        partes = (c / 255 for c in _canais(cor))
        r, g, b = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in partes)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    menor, maior = sorted((luminancia(a), luminancia(b)))
    return (maior + 0.05) / (menor + 0.05)


def _derivar(cor: str, tema: Tema) -> tuple[str, str, str, str]:
    """(destaque, hover, fundo, texto em cima) a partir de uma cor só, legível neste tema."""
    for passo in range(11):  # clareia de 5 em 5% até dar para ler na superfície mais clara
        destaque = _misturar(cor, "#ffffff", passo * 0.05)
        if contraste(destaque, tema.elevado) >= _CONTRASTE_MINIMO:
            break
    return (
        destaque,
        _misturar(destaque, "#ffffff", 0.2),
        _misturar(tema.fundo, destaque, 0.2),
        _misturar("#000000", destaque, 0.12),
    )


def definir(nome_tema: str, cor: str, jogo_id: str = "") -> bool:
    """Troca o tema e a cor de destaque; devolve se algo mudou (e o QSS precisa ser reaplicado).

    `cor` é uma chave de DESTAQUES, COR_DO_JOGO ou COR_DO_TEMA. Valor que não existe (config.json
    velho ou mexido à mão) cai no tema padrão e na cor do tema."""
    global FUNDO, PAINEL, ALTERNADO, ELEVADO, SOB_O_MOUSE, BORDA, BORDA_FORTE, TEXTO_APAGADO
    global DESTAQUE, DESTAQUE_HOVER, DESTAQUE_FUNDO, SOBRE_DESTAQUE
    antes = qss()
    tema = TEMAS.get(str(nome_tema), TEMAS[TEMA_PADRAO])
    FUNDO, PAINEL, ALTERNADO, ELEVADO = tema.fundo, tema.painel, tema.alternado, tema.elevado
    SOB_O_MOUSE, BORDA, BORDA_FORTE, TEXTO_APAGADO = (
        tema.sob_o_mouse,
        tema.borda,
        tema.borda_forte,
        tema.texto_apagado,
    )
    fixa = DESTAQUES.get(str(cor))
    if fixa is None:
        # versões do mesmo jogo (PAYDAY 2 e o legacy) têm a mesma capa, logo a mesma cor
        do_jogo = CORES_POR_JOGO.get(catalogo.VERSOES.get(jogo_id, jogo_id)) if cor == COR_DO_JOGO else None
        fixa = _derivar(do_jogo or tema.destaque, tema)
    DESTAQUE, DESTAQUE_HOVER, DESTAQUE_FUNDO, SOBRE_DESTAQUE = fixa
    return qss() != antes


def qss() -> str:
    """A folha de estilo com a cor de destaque atual."""
    return f"""
* {{ font-family: {FONTE}; }}
QWidget {{ background: {FUNDO}; color: {TEXTO}; font-size: 10pt; }}
QToolTip {{ background: {ELEVADO}; color: {TEXTO}; border: 1px solid {BORDA_FORTE}; padding: 6px; }}

QFrame#barraLateral {{ background: {PAINEL}; border-right: 1px solid {BORDA}; }}
QFrame#cabecalho {{ background: {FUNDO}; border-bottom: 1px solid {BORDA}; }}
QFrame#cartao {{ background: {PAINEL}; border: 1px solid {BORDA}; border-radius: 6px; }}
QFrame#barraPendente {{ background: {PAINEL}; border: 1px solid {BORDA};
    border-left: 3px solid {DESTAQUE}; border-radius: 6px; }}
QFrame#barraLateral QLabel, QFrame#cabecalho QLabel, QFrame#cartao QLabel, QFrame#barraPendente QLabel {{
    background: transparent; }}

QLabel#marca {{ font-size: 12pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#marcaSub {{ color: {TEXTO_APAGADO}; font-size: 8.5pt; letter-spacing: 2px; }}
QLabel#titulo {{ font-size: 17pt; font-weight: 600; }}
QLabel#secao {{ font-size: 11pt; font-weight: 600; }}
QLabel#fraco {{ color: {TEXTO_FRACO}; }}
QFrame#cabecalho QLabel#fraco {{ color: {TEXTO_SOBRE_CAPA}; }}
QLabel#apagado {{ color: {TEXTO_APAGADO}; font-size: 9pt; }}
QFrame#cartao QLabel#numeroPasso {{ background: {DESTAQUE_FUNDO}; color: {DESTAQUE}; border-radius: 13px;
    font-weight: 700; }}
QLabel#selo {{ border-radius: 4px; padding: 2px 8px; font-size: 8.5pt; font-weight: 600; }}
QLabel#selo[tom="neutro"] {{ color: {TEXTO_FRACO}; background: {ELEVADO}; }}
QLabel#selo[tom="ok"] {{ color: {OK}; background: {OK_FUNDO}; }}
QLabel#selo[tom="aviso"] {{ color: {AVISO}; background: {AVISO_FUNDO}; border: 1px solid {AVISO}; }}
QLabel#selo[tom="erro"] {{ color: {ERRO}; background: {ERRO_FUNDO}; border: 1px solid {ERRO}; }}
QLabel#tecla {{ background: {ELEVADO}; border: 1px solid {BORDA_FORTE}; border-radius: 4px;
    padding: 3px 8px; font-weight: 600; }}
QLabel#rotuloLateral {{ color: {TEXTO_APAGADO}; font-size: 8.5pt; font-weight: 600; letter-spacing: 1px; }}

QPushButton {{ background: {ELEVADO}; border: 1px solid {BORDA}; border-radius: 6px; padding: 7px 14px; }}
QPushButton#novoGrupo {{ background: transparent; border: 1px solid {BORDA}; border-radius: 5px;
    padding: 0; }}
QPushButton#novoGrupo:hover {{ color: {TEXTO}; border-color: {BORDA_FORTE}; background: {ELEVADO}; }}
QPushButton:hover {{ border-color: {BORDA_FORTE}; background: {SOB_O_MOUSE}; }}
QPushButton:pressed {{ background: {BORDA}; }}
QPushButton:disabled {{ color: {TEXTO_APAGADO}; background: {PAINEL}; border-color: {PAINEL}; }}
QPushButton#primario {{ background: {DESTAQUE}; color: {SOBRE_DESTAQUE}; font-weight: 600;
    border: 1px solid {DESTAQUE}; }}
QPushButton#primario:hover {{ background: {DESTAQUE_HOVER}; }}
QPushButton#primario:disabled {{ background: {ELEVADO}; color: {TEXTO_APAGADO}; border-color: {BORDA}; }}
QPushButton#perigo {{ color: {ERRO}; }}
QPushButton#perigo:hover {{ border-color: {ERRO}; }}
QPushButton#link {{ background: transparent; border: none; color: {DESTAQUE}; padding: 2px 0; text-align: left; }}
QPushButton#link:hover {{ color: {DESTAQUE_HOVER}; text-decoration: underline; }}
QPushButton::menu-indicator {{ subcontrol-position: right center; right: 8px; }}

QLineEdit, QComboBox {{ background: {PAINEL}; border: 1px solid {BORDA}; border-radius: 6px; padding: 6px 10px; }}
QComboBox:hover {{ border-color: {BORDA_FORTE}; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {DESTAQUE}; }}
QComboBox {{ padding-right: 30px; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 26px;
    border: none; border-left: 1px solid {BORDA}; }}
QComboBox::down-arrow {{ image: url("{_SETA_BAIXO}"); width: 12px; height: 12px; }}
QComboBox::down-arrow:on {{ image: url("{_SETA_CIMA}"); }}
QTextBrowser#notas {{ background: {PAINEL}; border: 1px solid {BORDA}; border-radius: 6px; padding: 10px; }}
QComboBox QAbstractItemView {{ background: {ELEVADO}; border: 1px solid {BORDA_FORTE};
    selection-background-color: {DESTAQUE_FUNDO}; }}
QCheckBox {{ background: transparent; spacing: 8px; }}
QCheckBox::indicator, QTreeWidget::indicator, QListWidget::indicator {{ width: 15px; height: 15px;
    border: 1px solid {BORDA_FORTE}; border-radius: 4px; background: {FUNDO}; }}
QCheckBox::indicator:hover, QTreeWidget::indicator:hover {{ border-color: {DESTAQUE}; }}
QCheckBox::indicator:checked, QTreeWidget::indicator:checked, QListWidget::indicator:checked {{
    background: {DESTAQUE}; border-color: {DESTAQUE};
    image: url("{_CHECK}"); }}
QTreeWidget::indicator:indeterminate, QListWidget::indicator:indeterminate {{
    background: {DESTAQUE_FUNDO}; border-color: {DESTAQUE}; }}

QListWidget, QTreeWidget, QTableWidget {{ background: {PAINEL}; border: 1px solid {BORDA}; border-radius: 6px;
    outline: none; alternate-background-color: {ALTERNADO}; }}
QListWidget::item {{ padding: 8px 10px; border-radius: 4px; }}
QListWidget#listaJogos::item {{ padding: 10px; margin: 1px 0; }}
QListWidget#categorias::item {{ padding: 7px 10px; margin: 1px 0; }}
QListWidget#categorias::item:selected {{ color: {TEXTO}; font-weight: 600; }}
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {{
    background: {DESTAQUE_FUNDO}; color: {TEXTO}; }}
QListWidget::item:hover:!selected, QTreeWidget::item:hover:!selected {{ background: {ELEVADO}; }}
QTreeWidget::item {{ padding: 5px 2px; }}
QHeaderView::section {{ background: {PAINEL}; color: {TEXTO_APAGADO}; border: none; border-bottom: 1px solid {BORDA};
    padding: 7px 6px; font-size: 9pt; font-weight: 600; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {BORDA}; top: -1px; }}
QTabBar::tab {{ background: transparent; color: {TEXTO_FRACO}; padding: 10px 16px; margin-right: 4px;
    border-bottom: 2px solid transparent; }}
QTabBar::tab:hover {{ color: {TEXTO}; }}
QTabBar::tab:selected {{ color: {TEXTO}; border-bottom: 2px solid {DESTAQUE}; }}

QTextBrowser, QPlainTextEdit {{ background: {PAINEL}; border: 1px solid {BORDA}; border-radius: 6px; padding: 6px; }}
QProgressBar {{ background: {PAINEL}; border: 1px solid {BORDA}; border-radius: 4px; text-align: center;
    max-height: 10px; }}
QProgressBar::chunk {{ background: {DESTAQUE}; border-radius: 4px; }}
QStatusBar {{ background: {PAINEL}; color: {TEXTO_FRACO}; border-top: 1px solid {BORDA}; }}
QStatusBar QLabel {{ background: transparent; }}
QStatusBar::item {{ border: none; }}
QSplitter::handle {{ background: {FUNDO}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDA_FORTE}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {BORDA_FORTE}; border-radius: 4px; min-width: 24px; }}
QMenu {{ background: {ELEVADO}; border: 1px solid {BORDA_FORTE}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 4px; }}
QMenu::item:selected {{ background: {DESTAQUE_FUNDO}; }}
QMenu::separator {{ height: 1px; background: {BORDA}; margin: 4px 6px; }}
QDialog {{ background: {FUNDO}; }}
"""
