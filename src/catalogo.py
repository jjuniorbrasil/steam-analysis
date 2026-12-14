"""O catálogo de métricas do projeto: as views da gold, todas as métricas e a consulta.

Adaptado do template do RetailCo (aulas de KPIs, Comunicação e Painéis). É o
único lugar onde uma métrica se define: o src/painel.py e o
analises/relatorio.qmd importam daqui e nenhum deles escreve uma fórmula. Uma
métrica nova entra aqui, uma vez, e os dois passam a vê-la.

Este arquivo não desenha nem grava nada. Rodado sozinho, confere o catálogo
contra a gold e a trusted, e lista as métricas e os KPIs:

    uv run python src/catalogo.py

Importado de outro script da pasta src/:

    from catalogo import CATALOGO, consulta

O leitor é o gestor de um estúdio indie que decide o preço de lançamento de um
jogo. Só é KPI o que ele acompanha para um objetivo: a métrica marcada com
"kpi" diz qual.

O tempo das derivadas (_yoy) é o ano de LANÇAMENTO do jogo. A coleta é um
retrato único (03/10/2026) da lista dos mais bem avaliados: comparar 2025 com
2024 compara os jogos lançados em cada ano que estão na lista, e não vendas ou
avaliações feitas naquele ano.

Dependências: uv add duckdb pandas
"""

import re
from pathlib import Path

import duckdb

DIR_GOLD = Path("data/gold")
TRUSTED = Path("data/trusted/jogos.parquet")

if not (DIR_GOLD / "fato_jogos.parquet").exists():
    raise SystemExit(f"{DIR_GOLD}/ não encontrado: rode antes o src/transform.py e o src/model.py")

con = duckdb.connect()


# 1. Uma view por fato, com as dimensões ao lado ---------------------------------

# Granularidade: um jogo da lista do SteamDB, no retrato da coleta.
# Toda junção é de muitos para um (a fato com uma dimensão).
con.sql("""
    CREATE VIEW jogos AS
    SELECT j.appid, j.nome, j.rank, j.grupo, j.gratuito,
           d.ano, d.mes,
           CASE WHEN d.ano <= 2015 THEN 'até 2015'
                WHEN d.ano <= 2019 THEN '2016 a 2019'
                WHEN d.ano <= 2022 THEN '2020 a 2022'
                ELSE '2023 em diante' END AS faixa_lancamento,
           NTILE(4) OVER (ORDER BY f.recomendacoes, j.appid) AS quartil_recomendacoes,
           f.preco_brl, f.recomendacoes, f.conquistas, f.dlcs,
           q.preco_convertido, q.preco_imputado
    FROM 'data/gold/fato_jogos.parquet' f
    JOIN 'data/gold/dim_jogo.parquet' j USING (jogo_sk)
    JOIN 'data/gold/dim_data.parquet' d USING (data)
    JOIN 'data/gold/dim_qualidade_dado.parquet' q USING (qualidade_sk)
""")

# Granularidade: um ano de lançamento e um grupo (indie ou não indie).
con.sql("""
    CREATE VIEW jogos_ano_grupo AS
    SELECT ano_lancamento AS ano, grupo, jogos, jogos_gratis, jogos_pagos,
           soma_preco_pagos, recomendacoes
    FROM 'data/gold/fato_jogos_ano_grupo.parquet'
""")


# 2. O catálogo de métricas ---------------------------------------------------------

CATALOGO = {
    "fatos": {
        "jogos": {"granularidade": "um jogo da lista do SteamDB, no retrato de 03/10/2026",
                  "dimensoes": ["ano", "mes", "grupo", "gratuito", "faixa_lancamento",
                                "quartil_recomendacoes"]},
        "jogos_ano_grupo": {"granularidade": "um ano de lançamento e um grupo (indie ou não indie)",
                            "dimensoes": ["ano", "grupo"]},
    },
    "metricas": {
        "num_jogos": {"fato": "jogos", "formula": "COUNT(*)",
                      "descricao": "jogos na lista"},
        "participacao_indie": {
            "fato": "jogos", "formula": "COUNT(*) FILTER (WHERE grupo = 'indie') / COUNT(*)",
            "descricao": "fração dos jogos da lista que são indies",
            "kpi": "saber se o topo da Steam tem espaço para o estúdio indie"},
        "participacao_gratuitos": {
            "fato": "jogos", "formula": "COUNT(*) FILTER (WHERE gratuito) / COUNT(*)",
            "descricao": "fração dos jogos da lista que são gratuitos",
            "kpi": "decidir entre lançar pago ou gratuito"},
        "preco_mediano_pago": {
            "fato": "jogos", "formula": "MEDIAN(preco_brl)", "filtro": "NOT gratuito",
            "descricao": "preço mediano dos jogos pagos, em R$",
            "kpi": "posicionar o preço de lançamento (lido no grupo indie)"},
        "preco_medio_pago": {
            "fato": "jogos", "formula": "AVG(preco_brl)", "filtro": "NOT gratuito",
            "descricao": "preço médio dos jogos pagos, em R$ (puxado pela cauda; contexto)"},
        "preco_medio_pago_agregada": {
            "fato": "jogos_ano_grupo", "formula": "SUM(soma_preco_pagos) / SUM(jogos_pagos)",
            "descricao": "o mesmo preço médio, pela razão das somas da agregada"},
        "recomendacoes_medianas": {
            "fato": "jogos", "formula": "MEDIAN(recomendacoes)",
            "descricao": "recomendações medianas por jogo"},
        "recomendacoes": {
            "fato": "jogos", "formula": "SUM(recomendacoes)",
            "descricao": "recomendações somadas"},
        "rank_mediano": {
            "fato": "jogos", "formula": "MEDIAN(rank)",
            "descricao": "posição mediana na lista (1 é o topo; menor é melhor)"},
        "participacao_preco_convertido": {
            "fato": "jogos", "formula": "COUNT(*) FILTER (WHERE preco_convertido) / COUNT(*)",
            "descricao": "fração dos preços convertidos de outra moeda (qualidade do dado)"},
        # Derivadas: a métrica base contra ela mesma, um ano de lançamento antes.
        # A proporção varia em pontos percentuais (p.p.), as outras em %.
        "num_jogos_yoy": {"base": "num_jogos", "deslocamento_meses": 12, "comparacao": "%"},
        "participacao_indie_yoy": {"base": "participacao_indie", "deslocamento_meses": 12,
                                   "comparacao": "p.p."},
        "participacao_gratuitos_yoy": {"base": "participacao_gratuitos", "deslocamento_meses": 12,
                                       "comparacao": "p.p."},
        "preco_mediano_pago_yoy": {"base": "preco_mediano_pago", "deslocamento_meses": 12,
                                   "comparacao": "%"},
        "recomendacoes_medianas_yoy": {"base": "recomendacoes_medianas", "deslocamento_meses": 12,
                                       "comparacao": "%"},
    },
}


def sql_simples(metrica, agrupamento, recorte, nome):
    m = CATALOGO["metricas"][metrica]
    dimensoes = CATALOGO["fatos"][m["fato"]]["dimensoes"]
    assert set(agrupamento) <= set(dimensoes), f"{metrica} não se agrupa por {agrupamento}"
    colunas = ", ".join([*agrupamento, f"{m['formula']} AS {nome}"])
    return f"""SELECT {colunas} FROM {m['fato']}
        WHERE {m.get('filtro', 'TRUE')} AND {recorte} GROUP BY ALL"""


def sql_derivada(metrica, agrupamento, recorte):
    # A variação se pede com o tempo no agrupamento, nunca no recorte: com o
    # recorte "ano = 2025", o ano anterior sairia da conta antes da comparação.
    m = CATALOGO["metricas"][metrica]
    assert "ano" in agrupamento, f"{metrica}: agrupe por ano e escolha a linha do período"
    assert not re.search(r"\b(ano|mes)\b", recorte), (
        f"{metrica}: o período vai no agrupamento, e não no recorte; escolha a linha depois")
    assert m["deslocamento_meses"] % 12 == 0 or "mes" in agrupamento, (
        f"{metrica}: agrupe também por mes")
    periodo = "ano * 12 + mes" if "mes" in agrupamento else "ano * 12"
    outras = [d for d in agrupamento if d not in ("ano", "mes")]
    juncao = " AND ".join([f"ant.periodo = atual.periodo - {m['deslocamento_meses']}",
                           *[f"ant.{d} = atual.{d}" for d in outras]])
    if m["comparacao"] == "p.p.":
        variacao = "100 * (atual.v - ant.v)"
    else:
        variacao = "100 * (atual.v / ant.v - 1)"
    colunas = ", ".join([f"atual.{d}" for d in agrupamento] + [f"{variacao} AS {metrica}"])
    return f"""WITH b AS (SELECT *, {periodo} AS periodo
                         FROM ({sql_simples(m['base'], agrupamento, recorte, 'v')}))
        SELECT {colunas} FROM b atual LEFT JOIN b ant ON {juncao}"""


def consulta(metricas, agrupamento=(), recorte="TRUE"):
    if isinstance(metricas, str):
        metricas = [metricas]
    partes = []
    for metrica in metricas:
        if "base" in CATALOGO["metricas"][metrica]:
            partes.append(f"({sql_derivada(metrica, agrupamento, recorte)})")
        else:
            partes.append(f"({sql_simples(metrica, agrupamento, recorte, metrica)})")
    juncao = " NATURAL JOIN " if agrupamento else " CROSS JOIN "
    resultado = con.sql("SELECT * FROM " + juncao.join(partes) + " ORDER BY ALL").df()
    if agrupamento or len(metricas) > 1:
        return resultado
    return resultado[metricas[0]].item()


# 3. A conferência antes de entrar no catálogo ------------------------------------
# Cada métrica contra um número em que a equipe já confia: a trusted, lida direto,
# ou a fato da gold sem a junção da view. A razão se confere pelas partes.

def _trusted(sql):
    return con.sql(sql.format(t=f"'{TRUSTED}'")).fetchall()[0][0]


def _perto(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(1, abs(b))


CONFERENCIAS = {
    "num_jogos": "SELECT COUNT(*) FROM {t}",
    "participacao_indie": "SELECT AVG(Indie::INT) FROM {t}",
    "participacao_gratuitos": "SELECT AVG(is_free::INT) FROM {t}",
    "preco_mediano_pago": "SELECT MEDIAN(price_brl) FROM {t} WHERE NOT is_free",
    "preco_medio_pago": "SELECT AVG(price_brl) FROM {t} WHERE NOT is_free",
    "recomendacoes_medianas": "SELECT MEDIAN(recommendations) FROM {t}",
    "recomendacoes": "SELECT SUM(recommendations) FROM {t}",
    "rank_mediano": "SELECT MEDIAN(rank) FROM {t}",
    "participacao_preco_convertido": "SELECT AVG(preco_convertido::INT) FROM {t}",
}
for _metrica, _sql in CONFERENCIAS.items():
    _no_catalogo, _na_trusted = consulta(_metrica), _trusted(_sql)
    assert _perto(_no_catalogo, _na_trusted), (
        f"{_metrica}: catálogo {_no_catalogo} contra trusted {_na_trusted}")

# A razão da agregada, pelas partes: tem de dar o mesmo preço médio da fato atômica.
assert _perto(consulta("preco_medio_pago_agregada"), consulta("preco_medio_pago")), (
    "o preço médio da agregada não bate com o da fato atômica")

# Por grupo, a mediana paga do catálogo contra a trusted.
_por_grupo = consulta("preco_mediano_pago", ["grupo"]).set_index("grupo").preco_mediano_pago
assert _perto(_por_grupo["indie"],
              _trusted("SELECT MEDIAN(price_brl) FROM {t} WHERE NOT is_free AND Indie"))
assert _perto(_por_grupo["não indie"],
              _trusted("SELECT MEDIAN(price_brl) FROM {t} WHERE NOT is_free AND NOT Indie"))

# Toda métrica simples tem conferência.
_sem = [k for k, m in CATALOGO["metricas"].items()
        if "base" not in m and k not in CONFERENCIAS and k != "preco_medio_pago_agregada"]
assert not _sem, f"métricas sem conferência: {_sem}"


if __name__ == "__main__":
    metricas = CATALOGO["metricas"]
    print(f"Catálogo conferido contra a gold e a trusted: {len(metricas)} métricas.")
    for nome, fato in CATALOGO["fatos"].items():
        print(f"  fato {nome:16} granularidade: {fato['granularidade']}")
    print("\nKPIs (o que o gestor acompanha, e para quê):")
    for nome, m in metricas.items():
        if "kpi" in m:
            print(f"  {nome:24} {m['kpi']}")
    print("\nValores, todos os jogos da lista:")
    for nome, m in metricas.items():
        if "base" not in m:
            print(f"  {nome:30} {consulta(nome):>14,.4f}")
