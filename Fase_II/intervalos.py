"""Análise 3: interpretação abstrata com intervalos (NB08, secção 8.3).

Avisa sobre o que pode correr mal no Nau: divisões por zero, objetos invisíveis, esferas
sobrepostas, câmaras e cores erradas, for e if que nunca correm. É uma sobre-aproximação,
por isso pode dar falsos alarmes.
"""

from math import inf, radians, sin

from lark import Token, Tree
from lark.visitors import Interpreter

from cfg import parser, texto, validar
from diagnostico import aviso

NEGADO = {"<": ">=", "<=": ">", ">": "<=", ">=": "<", "==": "!=", "!=": "=="}


class IntervalDomain:
    """O domínio do NB08, com mais operações."""

    TOP = (-inf, inf)
    BOTTOM = (inf, -inf)

    def is_bottom(self, interval):
        return interval[0] > interval[1]

    def constant(self, value):
        return (value, value)

    def join(self, left, right):
        if self.is_bottom(left):
            return right
        if self.is_bottom(right):
            return left
        return (min(left[0], right[0]), max(left[1], right[1]))

    def intersect(self, interval, lower, upper):
        if self.is_bottom(interval):
            return self.BOTTOM
        lo = max(interval[0], lower)
        hi = min(interval[1], upper)
        return self.BOTTOM if lo > hi else (lo, hi)

    def has_zero(self, interval):
        return interval[0] <= 0 <= interval[1]

    def binary(self, operator, left, right):
        if self.is_bottom(left) or self.is_bottom(right):
            return self.BOTTOM
        if operator == "+":
            return (left[0] + right[0], left[1] + right[1])
        if operator == "-":
            return (left[0] - right[1], left[1] - right[0])
        if operator == "*":
            produtos = [x * y if x and y else 0 for x in left for y in right]
            return (min(produtos), max(produtos))
        if operator == "/":
            if self.has_zero(right):
                return self.TOP
            return self.binary("*", left, (1 / right[1], 1 / right[0]))
        if operator == "%" and right[0] > 0 and left[0] >= 0:
            return left if left[1] < right[0] else (0, right[1])
        return self.TOP

    def compare(self, operator, left, right):
        """True ou False se a comparação dá sempre isso, None se depende."""
        if operator == "<":
            if left[1] < right[0]:
                return True
            return False if left[0] >= right[1] else None
        if operator == "==":
            if left[0] == left[1] == right[0] == right[1]:
                return True
            return False if left[1] < right[0] or right[1] < left[0] else None
        if operator == ">":
            return self.compare("<", right, left)
        contrario = self.compare(NEGADO[operator], left, right)
        return None if contrario is None else not contrario

    def refine(self, operator, interval, right):
        """O intervalo de uma variável num ramo em que "variável operator right"."""
        if operator == "<":
            return self.intersect(interval, -inf, right[1] - 1e-9)
        if operator == "<=":
            return self.intersect(interval, -inf, right[1])
        if operator == ">":
            return self.intersect(interval, right[0] + 1e-9, inf)
        if operator == ">=":
            return self.intersect(interval, right[0], inf)
        if operator == "==":
            return self.intersect(interval, *right)
        return interval


def mostrar(interval):
    def num(v):
        return f"{v:.4g}".replace("inf", "∞")
    lo, hi = interval
    return num(lo) if lo == hi else f"[{num(lo)}, {num(hi)}]"


def nomes(t):
    return {str(x) for x in t.scan_values(lambda v: isinstance(v, Token) and v.type == "ID")}


def e_vetor(valor):
    """Um vec3 ou uma cor são três intervalos."""
    return isinstance(valor, tuple) and isinstance(valor[0], tuple)


class AnaliseIntervalos(Interpreter):
    """O AbstractAnalysis do NB08, para a Caravela."""

    def __init__(self, tree, domain, gamas=None, escolhas=()):
        self.domain = domain
        self.gamas = gamas or {}        # intervalos dados pelo utilizador para alguns let
        self.escolhas = set(escolhas)
        self.state = []
        self.loops = []
        self.avisos = {}
        self.decls = [c.children[0] for c in tree.children if c.data == "decl"]
        self.lets = {str(d.children[0]): d for d in self.decls if d.data == "let_decl"}
        self.params = {str(d.children[0]): {str(p.children[0]): domain.BOTTOM for p in d.find_data("param")}
                       for d in self.decls if d.data == "template_decl"}

    def correr(self):
        # ponto fixo: repete até os parâmetros dos templates estabilizarem
        antes = None
        while antes != self.params:
            antes = {t: dict(params) for t, params in self.params.items()}
            self.avisos = {}
            for d in self.decls:
                self.visit(d)
        return list(self.avisos.values())

    def avisar(self, token, message, code):
        self.avisos.setdefault((token.line, token.column, code), aviso(token, message, code))

    # valores

    def nome(self, n):
        for locais in reversed(self.state):
            if n in locais:
                return locais[n]
        if n in self.gamas:
            return self.gamas[n]
        if n not in self.lets:
            return self.domain.TOP
        state, self.state = self.state, []
        valor = self.visit(self.lets[n].children[1])
        self.state = state
        return valor

    def filho(self, t):
        c = t.children[0]
        return self.nome(str(c)) if isinstance(c, Token) else self.visit(c)

    value = vec3_val = color_val = filho

    def vec3(self, t):
        return tuple(self.visit_children(t))

    def num(self, t):
        if len(t.children) == 1:
            return self.visit(t.children[0])
        left, op, right = t.children
        return self.domain.binary(str(op), self.visit(left), self.visit(right))

    def term(self, t):
        if len(t.children) == 3:
            op, divisor = t.children[1], self.visit(t.children[2])
            if op in ("/", "%") and self.domain.has_zero(divisor):
                if divisor == (0, 0):
                    self.avisar(op, "divisão por zero: o divisor é 0", "divisao-por-zero")
                else:
                    self.avisar(op, f"divisão por zero possível: o divisor vale {mostrar(divisor)}",
                                "divisao-por-zero")
        return self.num(t)

    def factor(self, t):
        c = t.children[-1]
        if isinstance(c, Token):
            return self.domain.constant(float(c)) if c.type == "NUMBER" else self.nome(str(c))
        valor = self.visit(c)
        return self.domain.binary("-", (0, 0), valor) if len(t.children) == 2 else valor

    def color(self, t):
        cor = self.visit(t.children[0])
        for letra, v in zip("rgb", cor):
            if v[0] < 0 or v[1] > 1:
                self.avisar(primeiro_token(t), f"a componente {letra} da cor vale {mostrar(v)}: "
                            "tem de estar entre 0 e 1", "cor-fora")
        return cor

    # templates

    def args(self, t):                  # args: value | args "," value
        *resto, c = t.children
        return (self.visit(resto[0]) if resto else []) + [self.visit(c)]

    def juntar(self, left, right):
        if left == self.domain.BOTTOM:
            return right
        if e_vetor(left) and e_vetor(right):
            return tuple(self.domain.join(a, b) for a, b in zip(left, right))
        if e_vetor(left) or e_vetor(right):
            return self.domain.TOP
        return self.domain.join(left, right)

    def template_call(self, t):
        params = self.params[str(t.children[0])]
        args = self.visit(t.children[1]) if len(t.children) == 3 else []
        for p, valor in zip(params, args):
            params[p] = self.juntar(params[p], valor)
        self.visit(t.children[-1])

    def template_decl(self, t):
        params = self.params[str(t.children[0])]
        if self.domain.BOTTOM not in params.values():    # senão, nunca é chamado
            self.bloco(dict(params), t.children[1:])

    # cenas

    def bloco(self, locais, filhos):
        self.state.append(locais)
        for c in filhos:
            if isinstance(c, Tree) and c.data != "params":
                self.visit(c)
        self.state.pop()

    def scene_decl(self, t):
        self.bloco({}, t.children[1:])

    def scene_block(self, t):
        self.bloco({}, t.children)

    def let_decl(self, t):
        name, value = t.children
        valor = self.visit(value)
        if self.state:
            self.state[-1][str(name)] = valor

    def scene_for(self, t):
        var, inicio, fim, *corpo = t.children
        a, b = self.visit(inicio), self.visit(fim)
        if b[1] <= a[0]:
            self.avisar(var, f"o for {var} nunca corre: vai de {mostrar(a)} até {mostrar(b)}", "for-vazio")
            return
        self.loops.append(str(var))
        self.bloco({str(var): (a[0], b[1] - 1)}, corpo)
        self.loops.pop()

    def scene_if(self, t):
        cond, entao, *senao = t.children
        left, op, right = cond.children
        a, b = self.visit(left), self.visit(right)
        resultado = self.domain.compare(str(op), a, b)
        if nomes(cond) - self.escolhas:    # os if das escolhas são da análise 2
            token = primeiro_token(cond)
            if resultado is False:
                self.avisar(token, f"a condição {texto(cond)} nunca é verdadeira", "if-sempre-falso")
            if resultado is True and senao:
                self.avisar(token, f"a condição {texto(cond)} é sempre verdadeira: o else nunca corre",
                            "if-sempre-verdadeiro")
        if resultado is not False:
            self.ramo(left, str(op), b, entao)
        if resultado is not True and senao:
            self.ramo(left, NEGADO[str(op)], b, senao[0])

    pass_if = scene_if

    def ramo(self, left, op, right, bloco):
        nome = texto(left)
        refinado = {}
        if any(nome in locais for locais in self.state):
            refinado[nome] = self.domain.refine(op, self.nome(nome), right)
        self.bloco(refinado, [bloco])

    # objetos

    def scale(self, t):
        valor = self.visit(t.children[0])
        if not e_vetor(valor):
            return
        for eixo, v in zip("xyz", valor):
            if v[1] < 0:
                self.avisar(primeiro_token(t), f"o scale em {eixo} é negativo ({mostrar(v)})", "scale-negativo")
            elif self.domain.has_zero(v):
                self.avisar(primeiro_token(t), f"o scale em {eixo} pode ser 0 (vale {mostrar(v)}): "
                            "o objeto fica invisível", "scale-zero")

    def object(self, t):
        self.visit(t.children[-1])
        if self.loops and texto(t.children[0]) == "sphere":
            self.esferas_em_circulo(t)

    def esferas_em_circulo(self, t):
        """Num círculo, duas esferas vizinhas estão a 2 * raio * sen(passo / 2)."""
        var = self.loops[-1]
        corpo = {tr.children[0].data: tr.children[0].children for tr in t.children[-1].children}
        if not {"rotate", "translate", "scale"} <= corpo.keys():
            return
        i = self.nome(var)
        angulo, posicao, tamanho = corpo["rotate"][0], self.visit(corpo["translate"][0]), self.visit(corpo["scale"][0])
        if var not in nomes(angulo) or i[1] - i[0] < 1 or not (e_vetor(posicao) and e_vetor(tamanho)):
            return

        angulos = []                    # o ângulo da primeira e da segunda esfera
        for n in (i[0], i[0] + 1):
            self.state.append({var: (n, n)})
            angulos.append(self.visit(angulo))
            self.state.pop()
        passo = self.domain.binary("-", angulos[1], angulos[0])
        if inf in passo or -inf in passo:
            return
        passo = sorted(min(abs(v) % 360, 360 - abs(v) % 360) for v in passo)

        x, _, z = posicao
        perto = 0 if self.domain.has_zero(x) else min(abs(x[0]), abs(x[1]))
        longe = max(abs(x[0]), abs(x[1])) + max(abs(z[0]), abs(z[1]))
        distancia = [2 * raio * sin(radians(a) / 2) for raio, a in zip((perto, longe), passo)]
        menor, maior = min(v[0] for v in tamanho), max(v[1] for v in tamanho)
        if 2 * maior > distancia[0]:
            verbo = "sobrepõem-se" if 2 * menor > distancia[1] else "podem sobrepor-se"
            self.avisar(t.children[1], f"as esferas {t.children[1]} do for {var} {verbo}: vizinhas a "
                        f"{distancia[0]:.3g} uma da outra, cada uma com tamanho até {maior:.3g} "
                        f"(cabem até {distancia[0] / 2:.3g})", "sobreposicao")

    # câmaras

    def camera_decl(self, t):
        nome = t.children[0]
        props = {p.children[0].data: p.children[0] for p in t.children[1:]}
        valores = {k: self.visit(p.children[0]) for k, p in props.items()}
        near, far, fov = (valores.get(k) for k in ("near", "far", "fov"))
        if near and near[0] <= 0:
            self.avisar(primeiro_token(props["near"]), f"o near da câmara {nome} tem de ser maior do que 0 "
                        f"(vale {mostrar(near)})", "camera-near")
        if near and far and near[1] >= far[0]:
            verbo = "é" if near[0] >= far[1] else "pode ser"
            self.avisar(primeiro_token(props["far"]), f"na câmara {nome} o near ({mostrar(near)}) {verbo} "
                        f"maior ou igual ao far ({mostrar(far)}): não se vê nada", "camera-near-far")
        if fov and (fov[0] <= 0 or fov[1] >= 180):
            self.avisar(primeiro_token(props["fov"]), f"o fov da câmara {nome} tem de estar entre 0 e 180 "
                        f"(vale {mostrar(fov)})", "camera-fov")


def primeiro_token(t):
    return min(t.scan_values(lambda v: isinstance(v, Token)), key=lambda v: (v.line, v.column))


def intervalos(source, gamas=None, escolhas=()):
    validar(source)
    return AnaliseIntervalos(parser.parse(source), IntervalDomain(), gamas, escolhas).correr()
