"""Tarefa 2: análises estáticas. Cada uma devolve uma lista de avisos (Diagnostic).

    1. nunca_usado     o que é declarado e nunca chega ao Nau (DFG)
    2. cenas           as cenas que o programa pode dar (caminhos do CFG)
    3. intervalos      o que pode correr mal no Nau (intervalos.py)
"""

import argparse
import sys
from collections import Counter
from itertools import islice, product
from pathlib import Path

from lark import Token

from cfg import parser, validar
from desenrolar import Desenrolar
from dfg import extract_dfg, nunca_usados
from diagnostico import analyze, aviso
from intervalos import intervalos, nomes

MAX_COMBINACOES = 256


def posicoes(tree):
    """O token de cada nome declarado, para saber a linha do aviso."""
    tokens = {}
    for decl in tree.find_data("decl"):
        d = decl.children[0]
        nome = d.children[0]
        if isinstance(nome, Token):
            tokens[str(nome)] = nome
            for param in d.find_data("param"):
                p = param.children[0]
                tokens[f"{nome}.{p}"] = p
    return tokens


# ---------- Análise 1: nunca usado ----------

def ficheiros(tree):
    """O ficheiro de cada textura e de cada modelo."""
    caminhos = {}
    for d in tree.find_data("texture_decl"):
        caminhos[str(d.children[0])] = str(d.children[1])[1:-1]
    for d in tree.find_data("scene_decl"):
        for model in d.find_data("model"):
            caminhos[str(d.children[0])] = str(model.children[0])[1:-1]
    return caminhos


def tamanho(caminho, pasta):
    """O tamanho do ficheiro em KB."""
    f = Path(pasta) / caminho
    return f.stat().st_size / 1000 if f.is_file() else 0


def nunca_usado(source, pasta=None):
    """No DFG, uma declaração sem caminho até um passe nunca chega ao Nau (dead code, NB08)."""
    dfg = extract_dfg(source)
    tree = parser.parse(source)
    tokens, caminhos = posicoes(tree), ficheiros(tree)
    avisos = []
    for n in nunca_usados(dfg):
        tipo, nome = dfg.nodes[n]["kind"], dfg.nodes[n]["defines"]
        message = f"{tipo} {nome} nunca chega ao Nau"
        if nome in caminhos:
            message += f" ({caminhos[nome]}"
            if pasta and tamanho(caminhos[nome], pasta):
                message += f", {tamanho(caminhos[nome], pasta):.0f} KB"
            message += ")"
        usado_por = sorted(dfg.nodes[s]["defines"] for s in dfg.successors(n))
        if usado_por:
            message += f": só é usado por {', '.join(usado_por)}"
        avisos.append(aviso(tokens[nome], message, "nunca-usado"))
    return avisos


# ---------- Análise 2: as cenas que o programa pode dar ----------

def escolhas(tree):
    """Os let usados nos if, com os valores a experimentar.

    Para "x == c" experimenta-se c - 1, c e c + 1, que chega para ir pelos dois ramos.
    O primeiro valor é o que está no programa.
    """
    prog = Desenrolar(tree)
    globais = {n for n, d in prog.decls.items() if d.data == "let_decl"}
    locais = {str(t.children[0]) for regra in ("param", "scene_for") for t in tree.find_data(regra)}
    valores = {}
    for cond in tree.find_data("cond"):
        left, _, right = cond.children
        for lado, outro in ((left, right), (right, left)):
            if nomes(outro) - globais:
                continue
            for n in nomes(lado) & globais - locais:
                c = prog.visit(outro)
                valores.setdefault(n, set()).update({c - 1, c, c + 1})
    return {n: [prog.nome(n)] + sorted(v - {prog.nome(n)}) for n, v in valores.items()}


def descrever(objetos):
    """Counter de objetos -> "2 × anel.a, 27 × lua.l"."""
    grupos = Counter()
    for caminho, n in objetos.items():
        grupos[".".join(caminho[-2:])] += n
    return ", ".join(f"{n} × {g}" for g, n in sorted(grupos.items()))


def instrucoes_novas(outra, atual):
    """As instruções dos passes que só existem na outra cena."""
    return [f"{p}: {i}" for (p, novas), (_, antigas) in zip(outra.passes, atual.passes)
            for i in novas if i not in antigas]


def cenas(source):
    """Executa o programa para cada combinação de escolhas e junta as que dão a mesma cena."""
    validar(source)
    tree = parser.parse(source)
    opcoes = escolhas(tree)
    vistas = {}
    for combinacao in islice(product(*opcoes.values()), MAX_COMBINACOES):
        valores = dict(zip(opcoes, combinacao))
        prog = Desenrolar(tree, valores).correr()
        vistas.setdefault(str((sorted(prog.objetos), prog.passes)), (valores, prog))

    _, atual = next(iter(vistas.values()))    # a primeira tem os valores do programa
    lista = []
    for valores, prog in vistas.values():
        faltam = descrever(Counter(atual.objetos) - Counter(prog.objetos))
        sobram = descrever(Counter(prog.objetos) - Counter(atual.objetos))
        diferenca = [f"sem {faltam}"] if faltam else []
        diferenca += [f"com {sobram}"] if sobram else []
        lista.append({"valores": valores, "objetos": len(prog.objetos), "atual": prog is atual,
                      "diferenca": ", ".join(diferenca + instrucoes_novas(prog, atual))})
    return sorted(lista, key=lambda c: (-c["objetos"], str(list(c["valores"].values()))))


def tabela_cenas(source):
    lista = cenas(source)
    if len(lista) == 1:
        return "Este programa dá sempre a mesma cena."
    colunas = list(lista[0]["valores"])
    linhas = [["cena", *colunas, "objetos", "diferença para a atual (←)"]]
    for n, c in enumerate(lista, 1):
        valores = [f"{c['valores'][x]:g}" for x in colunas]
        linhas.append([f"{n} ←" if c["atual"] else str(n), *valores, str(c["objetos"]), c["diferenca"]])
    larguras = [max(len(x) for x in coluna) for coluna in zip(*linhas)]
    return "\n".join("  ".join(x.ljust(w) for x, w in zip(linha, larguras)).rstrip() for linha in linhas)


def avisos_cenas(source):
    """Diz o que muda em cada escolha."""
    tree = parser.parse(source)
    tokens = posicoes(tree)
    atual = Desenrolar(tree).correr()
    base = Counter(atual.objetos)
    avisos = []
    for nome, (valor, *outros) in escolhas(tree).items():
        mudam, escondidos, passes = Counter(), {}, {}
        for v in outros:
            outra = Desenrolar(tree, {nome: v}).correr()
            objetos = Counter(outra.objetos)
            mudam |= (base - objetos) | (objetos - base)
            if objetos - base:
                escondidos.setdefault(descrever(objetos - base), v)
            for i in instrucoes_novas(outra, atual):
                passes.setdefault(i, v)
        if mudam:
            avisos.append(aviso(tokens[nome], f"{nome} é uma escolha: decide se aparecem {descrever(mudam)}",
                                "escolha", "info"))
        for i, v in passes.items():
            avisos.append(aviso(tokens[nome], f"{nome} é uma escolha: com {nome} = {v:g}, {i}", "escolha", "info"))
        for objetos, v in escondidos.items():
            avisos.append(aviso(tokens[nome], f"com {nome} = {valor:g} não aparecem {objetos} "
                                f"(aparecem com {nome} = {v:g})", "escondido-pela-escolha"))
    return avisos


# ---------- As três análises ----------

def analisar(source, pasta=None, gamas=None):
    validar(source)
    opcoes = escolhas(parser.parse(source))
    avisos = nunca_usado(source, pasta) + avisos_cenas(source) + intervalos(source, gamas, opcoes)
    return sorted(avisos, key=lambda d: (d.line, d.column))


def ler_gama(arg):
    """n=1..20 -> ("n", (1.0, 20.0))"""
    nome, gama = arg.split("=")
    inicio, fim = gama.split("..")
    return nome, (float(inicio), float(fim))


def main():
    ap = argparse.ArgumentParser(description="Avisos e cenas possíveis de um programa Caravela.")
    ap.add_argument("programa")
    ap.add_argument("pasta", nargs="?", help="pasta das texturas e modelos")
    ap.add_argument("--gama", action="append", type=ler_gama, default=[], metavar="NOME=A..B",
                    help="os valores que um let pode ter")
    args = ap.parse_args()

    programa = Path(args.programa)
    source = programa.read_text(encoding="utf-8")
    erros = analyze(source)
    if erros:
        for d in erros:
            print(d.formatar(programa.name))
        sys.exit(1)
    avisos = analisar(source, args.pasta, dict(args.gama))
    for d in avisos:
        print(d.formatar(programa.name))
    if not avisos:
        print("Sem avisos.")
    print("\n" + tabela_cenas(source))


if __name__ == "__main__":
    try:
        main()
    except ZeroDivisionError as erro:
        sys.exit(str(erro))
