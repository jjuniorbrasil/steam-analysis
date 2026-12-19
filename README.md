# steam-analysis

Coleta os detalhes dos jogos mais bem avaliados da Steam para Introdução à Ciência de Dados (IFMA), da coleta ao relatório para o gestor (Etapas 1 a 3). A fonte da coleta é a API pública [appdetails](https://store.steampowered.com/api/appdetails) da Steam Store. Ela não exige chave nem cadastro.

## Lista de IDs

`data/raw/ids-steamdb-20261003.csv` é dado de entrada, não uma etapa do `ingest.py`. O script não abre o SteamDB.

A lista veio da página [Top Rated Steam Releases](https://steamdb.info/stats/gameratings/?min_reviews=500), aberta no navegador em 03/10/2026 e salva à mão. O recorte são os 5.000 primeiros jogos desse ranking, já filtrado para quem tem pelo menos 500 avaliações, na ordem em que a página os mostra. O arquivo tem uma coluna, `appid`.

## Comandos

Do clone ao relatório, sem nenhum passo além destes:

```bash
git clone https://github.com/jjuniorbrasil/steam-analysis.git
cd steam-analysis
uv sync
uv run python src/ingest.py
uv run quarto render analises/diagnostico.qmd
uv run python src/transform.py
uv run quarto render analises/exploracao.qmd
uv run python src/model.py
uv run python src/analise.py
uv run python src/catalogo.py
uv run python src/painel.py
uv run quarto render analises/relatorio.qmd
```

Não há `cp .env.example .env`: a fonte não exige chave. O `ingest.py` leva cerca de 25 minutos (1.000 jogos a 40 por minuto).

**Abrir o painel.** Depois do `src/painel.py`, abra `painel/painel.html` no navegador, com internet (as bibliotecas de gráfico vêm de CDN). Se o navegador bloquear o arquivo local, sirva a pasta: `uv run python -m http.server 8000 -d painel` e abra `http://localhost:8000/painel.html`.

**Slides da apresentação.** `uv run quarto render analises/slides.qmd` gera `analises/slides.pdf`, com os mesmos gráficos do relatório (`src/graficos.py`).

Os relatórios das etapas anteriores continuam renderizando: `uv run quarto render docs/relatorio-etapa1.qmd` e `uv run quarto render docs/relatorio-etapa2.qmd`.

**Qual Quarto roda.** O Quarto é dependência do projeto (`quarto-cli` no `pyproject.toml` e no `uv.lock`, versão 1.11.9). O `uv sync` o instala em `.venv/bin/quarto`, e o `uv run` põe `.venv/bin` no início do `PATH`. Por isso `uv run quarto render` usa sempre o Quarto do projeto, mesmo que a máquina tenha outro Quarto instalado, e funciona numa máquina sem Quarto nenhum. Para conferir: `uv run quarto --version`.

O `_quarto.yml` faz todo `.qmd` rodar a partir da raiz do projeto, e é por isso que os `.qmd` podem ficar em `analises/` e `docs/` e ler `data/...`. O último comando gera `analises/relatorio.pdf`.

Não há chave para copiar. O `.env` é opcional. `TARGET_APPS` (padrão 1000, máximo 5000) define quantos IDs do início do CSV são consultados. `RATE_PER_MINUTE` (padrão 40) é o ritmo global das consultas à Steam. `CONCURRENT_REQUESTS` (padrão 4, máximo 8) manda várias ao mesmo tempo, sem passar desse ritmo.

Rodar o `ingest.py` de novo não duplica registro. O que já está em `data/raw/steam-appdetails.jsonl` é pulado. Cada linha traz a fonte (`steam-store`) e a data da coleta (`20261003`). Um 401 interrompe a coleta; um 429 espera e segue; um 5xx tenta de novo e, se persistir, falha.

## Saída

| Caminho | O que é |
|---|---|
| `data/raw/steam-appdetails.jsonl` | Resposta do appdetails, um jogo por linha. Recriado pela coleta e fora do Git. |
| `data/trusted/jogos.parquet` | Jogos que passaram no contrato, gravados por `src/transform.py`. |
| `data/quarentena/rejeitados.parquet` | Linhas fora do trusted, com o motivo, gravadas por `src/transform.py`. |
| `data/analise/hipoteses.json` | Estimativa, intervalo de 95%, p-valor e veredito de cada hipótese na parte guardada, gravados por `src/analise.py`. |
| `painel/visoes.js` | Os números e os títulos do painel, gravados por `src/painel.py` a partir do catálogo. |
| `analises/relatorio.pdf` | Relatório da Etapa 3, para o gestor, gerado de `analises/relatorio.qmd`. |
| `data/gold/*.parquet` | Modelo estrela, um arquivo por tabela, gravado por `src/model.py` (tabelas abaixo). Recriado a cada execução e fora do Git. |

## Gold

O `src/model.py` lê só `data/trusted/jogos.parquet`. Ele cria as tabelas em memória, confere as chaves e as somas contra a trusted e só então grava. Se alguma conferência não bater, para com a mensagem e não grava nada em `data/gold/`.

| Tabela | O que é uma linha |
|---|---|
| `fato_jogos` | um jogo da lista coletada, com as recomendações, as conquistas, os DLCs, os pacotes e o preço |
| `fato_jogos_ano_grupo` | um ano de lançamento e um grupo (indie ou não indie), agregada de `fato_jogos` para a P1 |
| `dim_data` | um dia, do primeiro ao último lançamento, inclusive os dias sem lançamento |
| `dim_jogo` | um jogo, com nome, posição na lista (`rank`, no retrato de 03/10/2026), grupo, gratuidade, suporte a controle, desenvolvedoras, publicadoras, gêneros, categorias e idiomas |
| `dim_faixa_etaria` | uma combinação de faixa etária e entidade classificadora |
| `dim_qualidade_dado` | uma combinação dos indicadores de preço convertido ou imputado e de recomendações ou conquistas imputadas |

## Análise, catálogo e painel

- `src/analise.py` confere na parte guardada (20% dos jogos, sorteados por hash do `appid` com semente fixa, a mesma regra do `exploracao.qmd`) as hipóteses da exploração. O limite que mudaria cada conclusão fica escrito no dicionário `LIMITES`, no topo do arquivo, antes de qualquer cálculo. O veredito sai do intervalo de 95% (bootstrap, 1.000 rodadas) contra o limite: confirmada, não confirmada ou os dados não decidem. Nas comparações entre grupos, há também o p-valor por permutação. A semente do NumPy é fixa.
- `src/catalogo.py` é o único lugar onde uma métrica se define: as views das fatos da gold (com a granularidade), as métricas (fórmula e filtro), os KPIs (com o objetivo de cada um) e a conferência de cada métrica contra a trusted. O `painel.py` e o `relatorio.qmd` só importam daqui.
- `src/painel.py` grava `painel/visoes.js`; `painel/painel.html` só desenha. A Visão geral compara os jogos lançados em 2025 com os lançados em 2024.
