# Caravela, Fase II

Enunciado: [TP2_2627.pdf](TP2_2627.pdf). Usa o parser da [Fase I](../Fase_I/README.md).

## Estrutura

```
CFG_Caravela.ipynb      tarefa 1: código que constrói os CFGs e os diagramas de cada exemplo
DFG_Caravela.ipynb      tarefa 1: grafo de fluxo de dados (quem usa quem) e o que nunca é usado
requirements.txt        bibliotecas do notebook
exemplos/
  sistema_solar.cav     exemplo principal: o projeto Nau de nau_sistema_solar/ em Caravela
  xadrez.cav            dois for encaixados
imagens_cfg/            os diagramas CFG em PNG, para o relatório (gerados pela última célula do notebook)
imagens_dfg/            os diagramas DFG em PNG (última célula do DFG_Caravela.ipynb)
apresentacao/
  diagramas.html        cada exemplo ao lado do seu CFG
  ideias.html           ideias de funcionalidades para o utilizador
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
