"""Executa um programa Caravela: desenrola os for, os if e os templates."""

import operator

from lark import Token
from lark.visitors import Interpreter

from cfg import texto

OPERADORES = {
    "+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv, "%": operator.mod,
    "==": operator.eq, "!=": operator.ne, "<": operator.lt, "<=": operator.le,
    ">": operator.gt, ">=": operator.ge,
}


class Desenrolar(Interpreter):
    """Como o AbstractAnalysis do NB08, mas com números em vez de intervalos."""

    def __init__(self, tree, valores=None):
        self.valores = valores or {}    # valores escolhidos para alguns let
        self.env = []                   # nomes locais: parâmetros, variáveis dos for, let locais
        self.caminho = []               # templates em que estamos
        self.objetos = []
        self.passes = []
        self.desenhadas = []
        self.decls = {}
        for c in tree.children:
            if c.data == "decl":
                d = c.children[0]
                self.decls[str(d.children[0])] = d

    def correr(self):
        for d in self.decls.values():
            if d.data == "pass_decl":
                self.visit(d)
        for nome in dict.fromkeys(self.desenhadas):
            self.visit(self.decls[nome])
        return self

    # valores

    def nome(self, n):
        for locais in reversed(self.env):
            if n in locais:
                return locais[n]
        if n in self.valores:
            return self.valores[n]
        d = self.decls.get(n)
        if d is None or d.data != "let_decl":
            return n                    # um material ou uma cor
        env, self.env = self.env, []    # um let global não vê os nomes locais
        valor = self.visit(d.children[1])
        self.env = env
        return valor

    def filho(self, t):
        c = t.children[0]
        return self.nome(str(c)) if isinstance(c, Token) else self.visit(c)

    value = color = vec3_val = color_val = filho

    def vec3(self, t):
        return tuple(self.visit_children(t))

    def num(self, t):
        if len(t.children) == 1:
            return self.visit(t.children[0])
        left, op, right = t.children
        try:
            return OPERADORES[str(op)](self.visit(left), self.visit(right))
        except ZeroDivisionError:
            raise ZeroDivisionError(f"Divisão por zero na linha {op.line}.") from None

    term = cond = num

    def factor(self, t):
        c = t.children[-1]
        if isinstance(c, Token):
            return float(c) if c.type == "NUMBER" else self.nome(str(c))
        valor = self.visit(c)
        return -valor if len(t.children) == 2 else valor

    def args(self, t):                  # args: value | args "," value
        *resto, c = t.children
        ultimo = str(c) if isinstance(c, Token) else self.visit(c)
        return (self.visit(resto[0]) if resto else []) + [ultimo]

    params = id_list = args

    def param(self, t):
        return str(t.children[0])

    # cenas

    def scene_decl(self, t):
        self.cena = str(t.children[0])
        self.env.append({})
        for c in t.children[1:]:
            self.visit(c)
        self.env.pop()

    def scene_source(self, t):          # um modelo ou um grid conta como um objeto
        self.objetos.append((self.cena,))

    def scene_block(self, t):
        self.env.append({})
        self.visit_children(t)
        self.env.pop()

    def let_decl(self, t):
        name, value = t.children
        self.env[-1][str(name)] = self.visit(value)

    def object(self, t):
        self.objetos.append((*self.caminho, str(t.children[1])))

    def template_call(self, t):
        nome = str(t.children[0])
        args = self.visit(t.children[1]) if len(t.children) == 3 else []
        params, corpo = [], self.decls[nome].children[1:]
        if corpo and corpo[0].data == "params":
            params, corpo = self.visit(corpo[0]), corpo[1:]

        env, self.env = self.env, [dict(zip(params, args))]
        self.caminho.append(nome)
        for c in corpo:
            self.visit(c)
        self.caminho.pop()
        self.env = env

    def scene_for(self, t):
        var, inicio, fim, *corpo = t.children
        for i in range(int(self.visit(inicio)), int(self.visit(fim))):
            self.env.append({str(var): float(i)})
            for c in corpo:
                self.visit(c)
            self.env.pop()

    def scene_if(self, t):
        if self.visit(t.children[0]):
            self.visit(t.children[1])
        elif len(t.children) > 2:
            self.visit(t.children[2])

    pass_if = scene_if

    # passes

    def pass_decl(self, t):
        self.passes.append((str(t.children[0]), []))
        for c in t.children[1:]:
            self.visit(c)

    def instrucao(self, t):
        self.passes[-1][1].append(instrucao(t))

    pass_camera = pass_lights = pass_lighting = pass_material = instrucao

    def draw(self, t):
        self.instrucao(t)
        self.desenhadas += self.visit(t.children[0])


def instrucao(t):
    """O texto de uma instrução de um passe."""
    if t.data == "pass_lighting":
        params = [f"{p.children[0].data} {texto(p.children[0])};" for c in t.children[1:] for p in c.children]
        return f"lighting {texto(t.children[0])}" + (f" {{ {' '.join(params)} }}" if params else "")
    return f"{t.data.removeprefix('pass_')} {texto(t.children[0])}"
