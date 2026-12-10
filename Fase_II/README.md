# Caravela, Fase II

Enunciado: [TP2_2627.pdf](TP2_2627.pdf). Usa o parser da [Fase I](../Fase_I/README.md).

## Estrutura

```
CFG_Caravela.ipynb      tarefa 1: código que constrói os CFGs e os diagramas de cada exemplo
DFG_Caravela.ipynb      tarefa 1: grafo de fluxo de dados (quem usa quem) e o que nunca é usado
Transformacao_Caravela.ipynb  tarefa 3: os três passos da tradução (NB08) num exemplo pequeno e no sistema solar
desenrolar.py           Interpreter que corre os for, if e templates (usado nas tarefas 2 e 3)
intervalos.py           tarefa 2: a análise de intervalos
matrizes.py, shaders.py tarefa 3: as matrizes e os shaders gerados
cfg.py, dfg.py          o código dos dois notebooks, para importar (from cfg import extract_cfgs)
diagnostico.py          a classe Diagnostic (NB09): erros e avisos com linha e coluna, comum a todas as tarefas
analise.py              tarefa 2: avisos para o utilizador (nunca usado; cenas possíveis; intervalos)
transformacao.py        tarefa 3: Caravela -> projeto Nau (.xml + .mlib + shaders)
nau_base/               shaders copiados para os projetos gerados (vertex shader e ruído)
requirements.txt        bibliotecas do notebook
exemplos/
  sistema_solar.cav     exemplo principal: o projeto Nau de nau_sistema_solar/ em Caravela
  xadrez.cav            dois for encaixados
  luas_circulo.cav      luas num círculo que se sobrepõem (para a análise de intervalos)
imagens_cfg/            os diagramas CFG em PNG, para o relatório (gerados pela última célula do notebook)
imagens_dfg/            os diagramas DFG em PNG (última célula do DFG_Caravela.ipynb)
imagens_nau/            capturas do Nau usadas no Transformacao_Caravela.ipynb
saida_nau/              projetos Nau gerados (pode apagar-se)
apresentacao/
  diagramas.html        cada exemplo ao lado do seu CFG
nau_sistema_solar/      o sistema solar original, para abrir no Nau
  solar.xml, solar.mlib   projeto Nau (gerados por gen_solar.py)
  gen_solar.py            gera o solar.xml e o solar.mlib
  shaders/, textures/
```

## Correr

```bash
pip install -r requirements.txt
```

Depois abrir o `CFG_Caravela.ipynb` e correr as células por ordem. As páginas de `apresentacao/` abrem no browser, com duplo clique.

## Gerar o projeto Nau (tarefa 3)

```
./transformacao.py exemplos/sistema_solar.cav
```

- Mostra primeiro os erros (e pára) ou os avisos da tarefa 2.
- Se o programa tem escolhas (por exemplo `mostrar_luas`), mostra a tabela de cenas e pergunta
  qual; `--cena N` escolhe logo.
- As texturas e os modelos são procurados sozinhos nas pastas do trabalho e copiados para a saída
  (`--recursos` escolhe outra pasta).
- `--saida` é a pasta onde fica o projeto (por omissão, `saida_nau/<programa>/`). Abre-se no Nau o `.xml`.

### Ficheiros usados, por ordem

| | Passo | Ficheiro | Para que serve |
|---|---|---|---|
| 1 | **Erros** | [diagnostico.py](diagnostico.py) | Verifica o programa e diz a linha do erro |
| 2 | **Avisos** | [analise.py](analise.py) | Junta os avisos todos |
| | | [dfg.py](dfg.py) | Vê quem usa quem, para descobrir o que nunca é usado |
| | | [intervalos.py](intervalos.py) | Descobre esferas sobrepostas e divisões por zero |
| 3 | **Cenas** | [analise.py](analise.py) | Descobre as cenas possíveis e faz a tabela |
| | | [desenrolar.py](desenrolar.py) | Corre os `for`, `if` e templates |
| 4 | **Gerar** | [transformacao.py](transformacao.py) | O compilador: junta tudo e escreve os ficheiros do Nau (também usa o `desenrolar.py`) |
| | | [matrizes.py](matrizes.py) | Contas de posição, rotação e tamanho |
| | | [shaders.py](shaders.py) | Escreve os shaders dos materiais |

O [cfg.py](cfg.py) constrói o CFG da tarefa 1 e carrega o parser da Fase I, que os outros usam.

### O que sai, em `saida_nau/<programa>/`

| Ficheiro | O que tem |
|---|---|
| `.xml` | A cena: objetos, câmara e luzes |
| `.mlib` | Os materiais e as texturas |
| `shaders/` | Como cada material é pintado |

### Notebooks

| Notebook | O que mostra |
|---|---|
| [CFG_Caravela.ipynb](CFG_Caravela.ipynb) | Os grafos CFG (tarefa 1) |
| [DFG_Caravela.ipynb](DFG_Caravela.ipynb) | Os grafos DFG (tarefa 1) |
| [Transformacao_Caravela.ipynb](Transformacao_Caravela.ipynb) | A tradução para o Nau, passo a passo (tarefa 3) |
