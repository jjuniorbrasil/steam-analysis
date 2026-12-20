"""Os gráficos da história: os mesmos no relatório e nos slides.

Cada função desenha um quadro do storyboard (aula de Comunicação). A ordem das funções é
a ordem da história:

    começo  participacao()     o cenário: dois em cada três jogos do topo são indies
            preco()            a tensão: o indie pago cobra menos que o não indie
    meio    preco_por_ano()    o contexto: a diferença aparece em todos os anos recentes
            incerteza_preco()  o que parece contradizer: na parte guardada, ainda não decide
            posicao()          o que medir: a posição acompanha as recomendações
    fim     o pedido, no texto

Os números vêm do catálogo (src/catalogo.py) e da análise (data/analise/hipoteses.json):
nenhuma função escreve a fórmula de uma métrica, só desenha o que a consulta devolve.

O destaque segue a aula: tudo em cinza, e uma cor só, o azul, no achado. Quando o
gráfico separa os grupos, o azul é sempre o indie, que é o lado do leitor (o gestor de
um estúdio indie). O título que diz o achado fica fora do gráfico, no título da seção
ou do slide; o gráfico só leva o olhar até ele.

Uso, a partir da raiz do projeto:

    import sys; sys.path.insert(0, "src")
    import graficos as gr
    gr.preco("relatorio")      # ou "slide": muda só o tamanho e a fonte
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt

from catalogo import consulta

AZUL, CINZA, CLARO, TEXTO = "#2563EB", "#94A3B8", "#E2E8F0", "#334155"

# O meio muda só a escala: a largura útil da página e o tamanho da fonte.
MEIOS = {"relatorio": {"largura": 6.4, "fonte": 9}, "slide": {"largura": 10.4, "fonte": 18}}

# A coleta é de 03/10/2026: o último ano de lançamento inteiro é 2025.
ATUAL = 2025
ANOS = (ATUAL - 5, ATUAL)  # os seis últimos anos de lançamento, os mesmos do painel
FAIXAS = ["até 2015", "2016 a 2019", "2020 a 2022", "2023 em diante"]

H = json.loads(Path("data/analise/hipoteses.json").read_text(encoding="utf-8"))


def numero(valor, casas=0):
    return f"{valor:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def reais(valor):
    return "R$ " + numero(valor, 2)


def pct(fracao):
    return numero(100 * fracao) + "%"


def _figura(meio, altura, ncols=1):
    """A figura do tamanho do meio, já sem o que não ajuda a ler."""
    m = MEIOS[meio]
    plt.rcParams.update({
        "font.size": m["fonte"], "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": CINZA, "axes.labelcolor": TEXTO, "text.color": TEXTO,
        "xtick.color": TEXTO, "ytick.color": TEXTO, "axes.titlesize": m["fonte"],
    })
    escala = 1 if meio == "relatorio" else 1.45
    fig, ax = plt.subplots(1, ncols, figsize=(m["largura"], altura * escala))
    return fig, ax


def _so_categorias(ax):
    """Barras com rótulo direto: o eixo de valores não acrescenta nada."""
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0)


# --- começo -------------------------------------------------------------------------

def participacao(meio="relatorio"):
    """Cenário. Família valor por categoria: barras desde zero, o indie em azul."""
    n = consulta("num_jogos", ["grupo"]).set_index("grupo").num_jogos
    p = consulta("participacao_indie")
    fig, ax = _figura(meio, 1.25)
    ax.barh(["indie", "não indie"], [n["indie"], n["não indie"]], color=[AZUL, CINZA], height=0.6)
    ax.invert_yaxis()
    topo = n.max()
    ax.text(n["indie"] + topo * 0.015, 0, f"{numero(n['indie'])} jogos  ({pct(p)})", va="center",
            color=AZUL, fontweight="bold")
    ax.text(n["não indie"] + topo * 0.015, 1, f"{numero(n['não indie'])} jogos  ({pct(1 - p)})", va="center")
    ax.set_xlim(0, topo * 1.45)
    _so_categorias(ax)
    return fig


def preco(meio="relatorio"):
    """Tensão. A mediana paga de cada grupo, e a diferença marcada entre as duas."""
    p = consulta("preco_mediano_pago", ["grupo"]).set_index("grupo").preco_mediano_pago
    fig, ax = _figura(meio, 1.35)
    ax.barh(["indie", "não indie"], [p["indie"], p["não indie"]], color=[AZUL, CINZA], height=0.6)
    ax.invert_yaxis()
    ax.text(p["indie"] * 0.97, 0, reais(p["indie"]), va="center", ha="right", color="white", fontweight="bold")
    ax.text(p["não indie"] * 0.97, 1, reais(p["não indie"]), va="center", ha="right", color="white")
    ax.annotate("", xy=(p["indie"], 0), xytext=(p["não indie"], 0),
                arrowprops={"arrowstyle": "<->", "color": AZUL, "lw": 1.5})
    ax.text(p["não indie"] + p["não indie"] * 0.03, 0, f"{reais(p['não indie'] - p['indie'])} a menos",
            va="center", color=AZUL, fontweight="bold")
    ax.axvline(p["não indie"], ymin=0.05, ymax=0.95, color=CINZA, lw=1, ls=":")
    ax.set_xlim(0, p["não indie"] * 1.6)
    _so_categorias(ax)
    return fig


# --- meio ---------------------------------------------------------------------------

def preco_por_ano(meio="relatorio"):
    """Contexto. Família tempo: uma linha por grupo, anos igualmente espaçados, desde zero."""
    df = consulta("preco_mediano_pago", ["ano", "grupo"], f"ano BETWEEN {ANOS[0]} AND {ANOS[1]}")
    pa = df.pivot(index="ano", columns="grupo", values="preco_mediano_pago")
    fig, ax = _figura(meio, 1.9 if meio == "relatorio" else 1.5)   # no slide, a largura toda deixa a linha alta
    ax.fill_between(pa.index, pa["indie"], pa["não indie"], color=CLARO)
    ax.plot(pa.index, pa["não indie"], color=CINZA, lw=2, marker="o")
    ax.plot(pa.index, pa["indie"], color=AZUL, lw=2.6, marker="o")
    fim = pa.index.max()
    topo = pa.max().max() * 1.15
    y_nao, y_indie = pa.at[fim, "não indie"], pa.at[fim, "indie"]
    folga = topo * (0.09 if meio == "relatorio" else 0.14)   # rótulos a menos disso se sobrepõem
    if y_nao - y_indie < folga:
        meio_y = (y_nao + y_indie) / 2
        y_nao, y_indie = meio_y + folga / 2, meio_y - folga / 2
    ax.text(fim + 0.15, y_nao, "não indie", va="center", color=CINZA)
    ax.text(fim + 0.15, y_indie, "indie", va="center", color=AZUL, fontweight="bold")
    ax.set_xticks(list(pa.index))
    ax.set_xlim(pa.index.min() - 0.3, fim + 1.3)
    ax.set_ylim(0, topo)
    # O valor vai no próprio tick ("R$ 50"): um rótulo de eixo em pé ficaria mais alto que o gráfico.
    ax.yaxis.set_major_formatter(lambda v, _: f"R$ {v:.0f}")
    return fig


def incerteza_preco(meio="relatorio"):
    """O que parece contradizer. Família incerteza: ponto com o intervalo de 95% contra
    a linha do mínimo. Lê-se vendo se o traço fica inteiro de um lado da linha."""
    lim = H["limites"]["P1b"]["limite"]
    linhas = [("parte explorada", H["explorada"]["P1b"], CINZA, "sugeriu a hipótese: não confirma"),
              ("parte guardada", H["guardada"]["P1b"], AZUL, "cruza o mínimo: os dados não decidem")]
    fig, ax = _figura(meio, 1.55)
    for y, (nome, r, cor, nota) in enumerate(linhas):
        a, b = r["ic95"]
        ax.plot([a, b], [y, y], color=cor, lw=3 if meio == "slide" else 2.2, solid_capstyle="butt")
        ax.plot(r["estimativa"], y, "o", color=cor, ms=9 if meio == "slide" else 6)
        ax.text(b + 1, y, nota, va="center", color=cor, fontweight="bold" if cor == AZUL else "normal")
    ax.axvline(0, color=CLARO, lw=1.2)
    ax.axvline(lim, color=TEXTO, lw=1.2, ls="--")
    ax.text(lim + 0.8, -0.62, f"mínimo que mudaria o preço: {reais(lim)}", ha="left", va="center", fontsize="small")
    ax.text(-0.8, -0.62, "sem diferença", ha="right", va="center", fontsize="small", color=CINZA)
    ax.set_yticks([0, 1], [f"{nome}\n({numero(r['n'])} jogos)" for nome, r, *_ in linhas])
    ax.set_ylim(1.5, -1.0)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    menor = min(r["ic95"][0] for _, r, *_ in linhas)
    maior = max(r["ic95"][1] for _, r, *_ in linhas)
    ax.set_xlim(min(menor, 0) - 3, maior + 32)
    ax.set_xlabel("quanto o não indie cobra a mais (diferença das medianas dos pagos, R$)")
    return fig


def posicao(meio="relatorio"):
    """O que medir. Dois painéis na mesma escala: o quanto a posição mediana muda pelas
    recomendações (em azul, o achado) e pelo ano de lançamento (em cinza, o contexto)."""
    rec = consulta("rank_mediano", ["quartil_recomendacoes"]).set_index("quartil_recomendacoes").rank_mediano
    ano = consulta("rank_mediano", ["faixa_lancamento"]).set_index("faixa_lancamento").rank_mediano.reindex(FAIXAS)
    rotulos_rec = ["1º quartil (menos)", "2º quartil", "3º quartil", "4º quartil (mais)"]
    fig, (a1, a2) = _figura(meio, 1.8 if meio == "relatorio" else 2.25, ncols=2)
    topo = max(rec.max(), ano.max())
    for ax, serie, rotulos, cor, nome in ((a1, rec, rotulos_rec, AZUL, "recomendações"),
                                          (a2, ano, FAIXAS, CINZA, "ano de lançamento")):
        ax.barh(rotulos, serie.values, color=cor, height=0.65)
        ax.invert_yaxis()
        for y, v in enumerate(serie.values):
            ax.text(v + topo * 0.02, y, f"{numero(v)}º", va="center", color=cor if cor == AZUL else TEXTO)
        ax.set_xlim(0, topo * 1.3)
        _so_categorias(ax)
        ax.set_title(f"por {nome}\n{numero(serie.max() - serie.min())} posições de diferença", loc="left",
                     color=cor if cor == AZUL else TEXTO, fontweight="bold" if cor == AZUL else "normal")
    fig.supxlabel("posição mediana na lista (1 é o topo: menor é melhor)", fontsize="small", color=TEXTO)
    fig.tight_layout()
    return fig


# --- os títulos -----------------------------------------------------------------------

def titulos():
    """O título de cada quadro, que diz o achado, calculado ao lado do número que o sustenta.

    O relatório e os slides usam estes mesmos títulos. Os que afirmam algo fixo conferem o
    dado com assert: se o achado deixar de ser verdade, a renderização para, e o título
    errado não chega ao gestor.
    """
    n = consulta("num_jogos", ["grupo"]).set_index("grupo").num_jogos
    indie = consulta("participacao_indie")
    assert 0.6 < indie < 0.73, f"os indies deixaram de ser cerca de dois terços ({indie:.3f})"
    p = consulta("preco_mediano_pago", ["grupo"]).set_index("grupo").preco_mediano_pago
    assert p["indie"] < p["não indie"], "o indie pago deixou de custar menos"
    pa = consulta("preco_mediano_pago", ["ano", "grupo"], f"ano BETWEEN {ANOS[0]} AND {ANOS[1]}").pivot(
        index="ano", columns="grupo", values="preco_mediano_pago")
    abaixo = int((pa["indie"] < pa["não indie"]).sum())
    rec = consulta("rank_mediano", ["quartil_recomendacoes"]).set_index("quartil_recomendacoes").rank_mediano
    ano = consulta("rank_mediano", ["faixa_lancamento"]).rank_mediano
    assert rec.max() - rec.min() > 2 * (ano.max() - ano.min()), "a idade passou a pesar tanto quanto as recomendações"
    lim = reais(H["limites"]["P1b"]["limite"])
    return {
        "participacao": "Dois em cada três jogos do topo da Steam são indies",
        "preco": f"Mas o indie pago cobra {reais(p['não indie'] - p['indie'])} a menos: "
                 f"{reais(p['indie'])} contra {reais(p['não indie'])}",
        "preco_por_ano": ("O indie cobra menos em todos os seis últimos anos de lançamento" if abaixo == 6
                          else f"O indie cobra menos em {abaixo} dos seis últimos anos de lançamento"),
        "incerteza_preco": {
            "os dados não decidem": f"Na parte guardada, a diferença ainda não passa com segurança do mínimo de {lim}",
            "confirmada": f"Na parte guardada, a diferença passa do mínimo de {lim}",
            "não confirmada": f"Na parte guardada, a diferença fica abaixo do mínimo de {lim}",
        }[H["guardada"]["P1b"]["veredito"]],
        "posicao": "O que acompanha a posição são as recomendações, e não a idade do jogo",
    }
