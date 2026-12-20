"""Do catálogo de métricas ao painel em abas, lendo só da gold.

Adaptado do template do RetailCo (aula de Painéis). Importa a consulta do
src/catalogo.py, onde ficam todas as métricas, as derivadas (a variação contra o
ano anterior) inclusive. Calcula os números de cada aba e grava painel/visoes.js,
que o painel/painel.html lê. Nem este arquivo nem a página escrevem uma fórmula:
a métrica nova entra no catálogo, e a página só desenha.

Como rodar, da pasta do projeto, depois do model.py:

    uv run python src/painel.py

e abrir painel/painel.html no navegador (com internet, para as bibliotecas de
gráfico).

As abas, uma pergunta cada:

- Visão geral: os KPIs e as métricas de contexto dos jogos lançados em 2025,
  contra os lançados em 2024 (o tempo é o ano de lançamento; ver o catálogo)
- Preço: quanto custa o jogo pago típico, indie e não indie
- Posição: o que acompanha a posição na lista (recomendações e idade do jogo)

Dependências: uv add duckdb pandas
"""

import json
from pathlib import Path

from catalogo import CATALOGO, consulta

DIR_PAINEL = Path("painel")


def registros(df):
    """O DataFrame como lista de dicionários com tipos que o JSON aceita."""
    return json.loads(df.to_json(orient="records"))


def br(valor, casas=0):
    return f"{valor:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def seis_casas(x):
    """Arredonda todo número do arquivo a seis casas, para a mesma gold gravar o mesmo arquivo."""
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: seis_casas(v) for k, v in x.items()}
    if isinstance(x, list):
        return [seis_casas(v) for v in x]
    return x


# A coleta é de 03/10/2026: 2026 está incompleto, e o último ano inteiro é 2025.
ATUAL, ANTERIOR = 2025, 2024
DESDE = 2015          # os anos da série; antes disso há poucos jogos por ano na lista

# As métricas dos cartões, cada uma com a sua derivada <nome>_yoy no catálogo.
# Os três primeiros são os KPIs do gestor; os dois últimos dão o contexto.
CARTOES = ["preco_mediano_pago", "participacao_indie", "participacao_gratuitos",
           "num_jogos", "recomendacoes_medianas"]


if __name__ == "__main__":

    # 1. Visão geral: os cartões contra o ano anterior e os jogos por ano ---------

    por_ano = consulta(CARTOES + [f"{k}_yoy" for k in CARTOES], ["ano"]).set_index("ano")
    cartoes = {k: {"atual": float(por_ano.at[ATUAL, k]),
                   "anterior": float(por_ano.at[ANTERIOR, k]),
                   "variacao": float(por_ano.at[ATUAL, f"{k}_yoy"]),
                   "unidade": CATALOGO["metricas"][f"{k}_yoy"]["comparacao"],
                   "kpi": CATALOGO["metricas"][k].get("kpi")}
               for k in CARTOES}

    # Os jogos de cada ano de lançamento, por grupo. Ano sem jogo vale zero e não some.
    jogos = consulta("num_jogos", ["ano", "grupo"], f"ano >= {DESDE}")
    n = {(a, g): v for a, g, v in jogos.itertuples(index=False)}
    serie = [{"ano": a, "grupo": g, "jogos": int(n.get((a, g), 0))}
             for a in range(DESDE, ATUAL + 2) for g in ("indie", "não indie")]
    anos_maioria = [a for a in range(DESDE, ATUAL + 1)
                    if n.get((a, "indie"), 0) > n.get((a, "não indie"), 0)]
    indie_geral = consulta("participacao_indie")

    # 2. Preço: mediana paga por grupo, em toda a lista e por ano ----------------

    preco = consulta(["preco_mediano_pago", "num_jogos"], ["grupo"], "NOT gratuito")
    p = preco.set_index("grupo").preco_mediano_pago
    preco_ano = consulta("preco_mediano_pago", ["ano", "grupo"],
                         f"ano BETWEEN {ATUAL - 5} AND {ATUAL}")
    pa = preco_ano.pivot(index="ano", columns="grupo", values="preco_mediano_pago")
    anos_indie_abaixo = int((pa["indie"] < pa["não indie"]).sum())

    # 3. Posição: rank mediano por quartil de recomendações e por faixa de lançamento

    pos_recs = consulta(["rank_mediano", "recomendacoes_medianas"], ["quartil_recomendacoes"])
    r = pos_recs.set_index("quartil_recomendacoes").rank_mediano
    pos_idade = consulta(["rank_mediano", "num_jogos"], ["faixa_lancamento"])
    amplitude_idade = float(pos_idade.rank_mediano.max() - pos_idade.rank_mediano.min())
    amplitude_recs = float(r.max() - r.min())

    # 4. O arquivo que o painel lê -------------------------------------------------

    # Os títulos dizem o achado e são escritos aqui, ao lado do número que os sustenta.
    visoes = {
        "ano": ATUAL, "anterior": ANTERIOR,
        "cartoes": cartoes,
        "serie": serie,
        "preco": registros(preco),
        "preco_ano": registros(preco_ano),
        "pos_recs": registros(pos_recs),
        "pos_idade": registros(pos_idade),
        "titulos": {
            "serie": f"Os indies são {br(100 * indie_geral)}% da lista e a maioria "
                     + (f"em todos os anos de lançamento desde {DESDE}"
                        if len(anos_maioria) == ATUAL - DESDE + 1
                        else f"em {len(anos_maioria)} dos {ATUAL - DESDE + 1} anos de lançamento desde {DESDE}"),
            "preco": f"O indie pago custa R$ {br(p['indie'], 2)} na mediana, "
                     f"R$ {br(p['não indie'] - p['indie'], 2)} a menos que o não indie",
            "preco_ano": ("O indie fica abaixo do não indie em todos os 6 últimos anos de lançamento"
                          if anos_indie_abaixo == 6
                          else f"O indie fica abaixo do não indie em {anos_indie_abaixo} dos 6 últimos anos"),
            "pos_recs": f"Os jogos mais recomendados ficam {br(amplitude_recs)} posições "
                        f"mais perto do topo que os menos recomendados",
            "pos_idade": (f"A idade do jogo muda a posição mediana em só {br(amplitude_idade)} posições"
                          if amplitude_idade < amplitude_recs / 2
                          else f"A idade do jogo muda a posição mediana em {br(amplitude_idade)} posições"),
        },
    }

    DIR_PAINEL.mkdir(exist_ok=True)
    destino = DIR_PAINEL / "visoes.js"
    destino.write_text("window.VISOES = " + json.dumps(seis_casas(visoes), ensure_ascii=False)
                       + ";", encoding="utf-8")

    print(f"Gravado: {destino} ({destino.stat().st_size} bytes)")
    for k, v in cartoes.items():
        print(f"  {k:24} {ATUAL}: {br(v['atual'], 4):>12}   {ANTERIOR}: {br(v['anterior'], 4):>12}"
              f"   YoY: {br(v['variacao'], 1)} {v['unidade']}")
    for titulo in visoes["titulos"].values():
        print(f"  título: {titulo}")
