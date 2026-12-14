"""Confere na parte guardada as hipóteses da exploração.

Roda depois do model.py, sem nenhuma edição:

    uv run python src/analise.py

Lê só data/trusted/jogos.parquet e separa a parte guardada com a mesma regra do
analises/exploracao.qmd (hash do appid com a semente "icd-jogos-1", 20% dos jogos).
As hipóteses e as previsões foram escritas lá, antes de alguém olhar a parte
guardada. Aqui, para cada uma, nesta ordem:

1. LIMITES   a menor diferença que mudaria a conclusão, com o motivo. Fica escrita
             no topo do arquivo, antes de qualquer cálculo
2. bootstrap mil sorteios com reposição dos próprios jogos; os 95% do meio das
             estimativas recalculadas são o intervalo de confiança de 95%
3. permutação nas comparações entre grupos, mil embaralhamentos dos rótulos; a
             fração de diferenças embaralhadas pelo menos tão grandes quanto a
             observada é o p-valor
4. veredito  pelo intervalo de 95% contra o limite: confirmada se o intervalo fica
             inteiro do lado previsto do limite, não confirmada se fica inteiro do
             outro lado, e os dados não decidem se ele cruza o limite

O mesmo cálculo roda na parte explorada só para mostrar o tamanho do intervalo:
ela sugeriu as hipóteses e por isso não confirma nenhuma. O veredito vem só da
parte guardada.

A semente do NumPy é fixa: duas execuções dão os mesmos números. O resultado vai
para data/analise/hipoteses.json, que o relatório lê sem recalcular.

Os dois laços seguem a aula de Análise (Bruce; Bruce, 2017, caps. 2 e 3).
"""

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

CAMINHO = Path("data/trusted/jogos.parquet")
SAIDA = Path("data/analise/hipoteses.json")

FRACAO_GUARDADA = 0.20          # a mesma do analises/exploracao.qmd
SEMENTE_SORTEIO = "icd-jogos-1"  # a mesma do analises/exploracao.qmd
SEMENTE_NUMPY = 20261214
RODADAS = 1000

# ---------------------------------------------------------------------------
# Os limites. Escritos antes de calcular qualquer diferença, intervalo ou p-valor.
# "lado" diz de que lado do limite a previsão da exploração espera o intervalo:
#   "acima"  o intervalo inteiro acima do limite confirma
#   "abaixo" o intervalo inteiro abaixo do limite confirma
#   "dentro" o intervalo inteiro entre -limite e +limite confirma
# ---------------------------------------------------------------------------
LIMITES = {
    "P1a": {
        "pergunta": "Os indies são a maioria dos jogos?",
        "medida": "proporção de indies",
        "limite": 0.50,
        "lado": "acima",
        "motivo": "maioria é mais da metade. Abaixo de 50% o gestor não poderia dizer que o topo da Steam "
                  "é dos indies.",
    },
    "P1b": {
        "pergunta": "Os indies pagos custam menos que os não indies pagos?",
        "medida": "mediana do preço dos não indies pagos menos a dos indies pagos (R$)",
        "limite": 5.00,
        "lado": "acima",
        "motivo": "R$ 5 é cerca de 10% da mediana paga dos jogos da lista. Uma diferença menor que essa cabe "
                  "num arredondamento da faixa de preço e não mudaria o preço que um estúdio indie escolheria.",
    },
    "P2": {
        "pergunta": "A data de lançamento tem relação geral com a posição na lista?",
        "medida": "correlação de postos (Spearman) entre a data de lançamento e o rank",
        "limite": 0.15,
        "lado": "dentro",
        "motivo": "com |ρ| abaixo de 0,15 a data explica menos de 2,5% da ordem dos postos, e não serviria "
                  "para prever a posição de um jogo. A expectativa da exploração era 'sem relação geral'.",
    },
    "P3a": {
        "pergunta": "Mais recomendações acompanham posição melhor (rank menor)?",
        "medida": "correlação de postos (Spearman) entre recomendações e rank",
        "limite": -0.30,
        "lado": "abaixo",
        "motivo": "-0,3 é o começo de uma relação moderada. Mais fraca que isso, as recomendações não "
                  "serviriam de meta para quem quer subir na lista.",
    },
    "P3b": {
        "pergunta": "A relação entre recomendações e rank é parecida nos indies e nos não indies?",
        "medida": "ρ dos não indies menos ρ dos indies",
        "limite": 0.15,
        "lado": "dentro",
        "motivo": "uma diferença de 0,15 no ρ muda a força da relação de um degrau (fraca, moderada, forte). "
                  "Abaixo disso, a mesma recomendação vale para os dois grupos.",
    },
}


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------
def carregar() -> tuple[pd.DataFrame, pd.DataFrame]:
    """A parte explorada e a parte guardada, pela regra do exploracao.qmd."""
    if not CAMINHO.exists():
        raise SystemExit(f"{CAMINHO} não encontrado: rode antes o src/transform.py")
    con = duckdb.connect()
    n_total = con.execute(f"SELECT COUNT(*) FROM '{CAMINHO}'").fetchall()[0][0]
    n_guardados = int(np.ceil(FRACAO_GUARDADA * n_total))
    df = con.sql(f"""
        SELECT appid, rank, Indie, is_free, price_brl, recommendations,
               epoch(release_date) AS t,
               ROW_NUMBER() OVER (ORDER BY hash(appid::VARCHAR || '-{SEMENTE_SORTEIO}')) AS ordem
        FROM '{CAMINHO}'
    """).df()
    guardada = df[df.ordem <= n_guardados].reset_index(drop=True)
    explorada = df[df.ordem > n_guardados].reset_index(drop=True)
    assert len(guardada) + len(explorada) == n_total
    assert not set(guardada.appid) & set(explorada.appid), "um jogo caiu nas duas partes"
    return explorada, guardada


# ---------------------------------------------------------------------------
# As estatísticas de cada hipótese. Cada uma recebe o DataFrame e devolve um número.
# ---------------------------------------------------------------------------
def spearman(x: np.ndarray, y: np.ndarray) -> float:
    """Correlação de Pearson entre os postos (empates com posto médio)."""
    rx = pd.Series(x).rank().to_numpy()
    ry = pd.Series(y).rank().to_numpy()
    return float(np.corrcoef(rx, ry)[0, 1])


def prop_indie(df: pd.DataFrame) -> float:
    return float(df.Indie.mean())


def dif_mediana_paga(df: pd.DataFrame) -> float:
    pagos = df[~df.is_free]
    return float(pagos.loc[~pagos.Indie, "price_brl"].median() - pagos.loc[pagos.Indie, "price_brl"].median())


def rho_data_rank(df: pd.DataFrame) -> float:
    return spearman(df.t.to_numpy(), df["rank"].to_numpy())


def rho_recs_rank(df: pd.DataFrame) -> float:
    return spearman(df.recommendations.to_numpy(), df["rank"].to_numpy())


def dif_rho_grupos(df: pd.DataFrame) -> float:
    return rho_recs_rank(df[~df.Indie]) - rho_recs_rank(df[df.Indie])


ESTATISTICA = {
    "P1a": (prop_indie, None),
    "P1b": (dif_mediana_paga, "Indie"),     # comparação entre grupos: tem permutação
    "P2": (rho_data_rank, None),
    "P3a": (rho_recs_rank, None),
    "P3b": (dif_rho_grupos, "Indie"),       # comparação entre grupos: tem permutação
}


# ---------------------------------------------------------------------------
# Os dois laços
# ---------------------------------------------------------------------------
def bootstrap(df: pd.DataFrame, f, rng: np.random.Generator, por_grupo: bool) -> tuple[float, float]:
    """Mil sorteios com reposição, do mesmo tamanho do dado; os 95% do meio.

    Nas comparações entre grupos (por_grupo), cada grupo é sorteado dentro de si
    mesmo, para o tamanho de cada grupo ficar o do dado. Nas outras, o sorteio é
    no dado inteiro: na P1a é justamente a proporção de indies que varia.
    """
    grupos = [df[df.Indie], df[~df.Indie]] if por_grupo else [df]
    valores = np.empty(RODADAS)
    for i in range(RODADAS):
        partes = [g.iloc[rng.integers(0, len(g), len(g))] for g in grupos]
        valores[i] = f(pd.concat(partes, ignore_index=True))
    baixo, alto = np.percentile(valores, [2.5, 97.5])
    return float(baixo), float(alto)


def permutacao(df: pd.DataFrame, f, coluna: str, rng: np.random.Generator) -> float:
    """Mil embaralhamentos do rótulo do grupo. P-valor bilateral.

    Se o grupo não importasse, trocar os rótulos não mudaria nada; o p-valor é a
    fração das diferenças embaralhadas tão longe de zero quanto a observada.
    """
    observada = abs(f(df))
    embaralhado = df.copy()
    rotulos = df[coluna].to_numpy()
    extremas = 0
    for _ in range(RODADAS):
        embaralhado[coluna] = rng.permutation(rotulos)
        extremas += abs(f(embaralhado)) >= observada
    return float((extremas + 1) / (RODADAS + 1))


def veredito(baixo: float, alto: float, limite: float, lado: str) -> str:
    if lado == "acima":
        if baixo > limite:
            return "confirmada"
        if alto < limite:
            return "não confirmada"
    elif lado == "abaixo":
        if alto < limite:
            return "confirmada"
        if baixo > limite:
            return "não confirmada"
    elif lado == "dentro":
        if -limite < baixo and alto < limite:
            return "confirmada"
        if baixo > limite or alto < -limite:
            return "não confirmada"
    else:
        raise ValueError(lado)
    return "os dados não decidem"


def conferir(df: pd.DataFrame, parte: str, rng: np.random.Generator) -> dict:
    resultado = {}
    for chave, (f, coluna_grupo) in ESTATISTICA.items():
        lim = LIMITES[chave]
        estimativa = f(df)
        baixo, alto = bootstrap(df, f, rng, por_grupo=coluna_grupo is not None)
        p = permutacao(df, f, coluna_grupo, rng) if coluna_grupo else None
        resultado[chave] = {
            "parte": parte, "n": len(df),
            "n_indie": int(df.Indie.sum()), "n_nao_indie": int((~df.Indie).sum()),
            "estimativa": estimativa, "ic95": [baixo, alto], "p_valor": p,
            "veredito": veredito(baixo, alto, lim["limite"], lim["lado"]),
        }
    return resultado


def main() -> None:
    explorada, guardada = carregar()
    rng = np.random.default_rng(SEMENTE_NUMPY)
    # A parte explorada vem primeiro e com o mesmo gerador: a ordem fixa os números.
    na_explorada = conferir(explorada, "explorada", rng)
    na_guardada = conferir(guardada, "guardada", rng)

    print(f"parte explorada: {len(explorada)} jogos (só mostra o intervalo, não confirma)")
    print(f"parte guardada:  {len(guardada)} jogos "
          f"({int(guardada.Indie.sum())} indies, {int((~guardada.Indie).sum())} não indies)\n")
    print(f"{'':5} {'limite':>8} {'lado':7} {'explorada':>26} {'guardada':>26}  {'p':>6}  veredito")
    for chave, lim in LIMITES.items():
        e, g = na_explorada[chave], na_guardada[chave]
        fmt = lambda r: f"{r['estimativa']:7.3f} [{r['ic95'][0]:7.3f}, {r['ic95'][1]:7.3f}]"
        p = f"{g['p_valor']:.3f}" if g["p_valor"] is not None else "-"
        print(f"{chave:5} {lim['limite']:8.2f} {lim['lado']:7} {fmt(e):>26} {fmt(g):>26}  {p:>6}  {g['veredito']}")

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    saida = {
        "semente_numpy": SEMENTE_NUMPY, "rodadas": RODADAS,
        "limites": LIMITES, "explorada": na_explorada, "guardada": na_guardada,
    }
    SAIDA.write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {SAIDA}")


if __name__ == "__main__":
    main()
