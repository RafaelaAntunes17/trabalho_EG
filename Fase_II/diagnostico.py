"""Erros e avisos da Caravela, com linha e coluna (NB09)."""

from dataclasses import asdict, dataclass

from lark import Token
from lark.exceptions import UnexpectedCharacters, UnexpectedToken
from lark_ag import ContextConditionError

from cfg import parser
from caravela import semantica


@dataclass
class Diagnostic:
    """Um erro ou aviso (NB09)."""
    message: str
    line: int
    column: int
    end_line: int
    end_column: int
    phase: str
    code: str
    severity: str = "error"

    def to_dict(self):
        """Um dicionário, para converter em JSON (é o que o VS Code recebe)."""
        return asdict(self)

    def formatar(self, ficheiro="programa.cav"):
        """Uma linha para o terminal, por exemplo 'terra.cav:9:20  erro  Nome não declarado: eart'."""
        tipo = {"error": "erro", "warning": "aviso"}.get(self.severity, "info")
        return f"{ficheiro}:{self.line}:{self.column}  {tipo:5}  {self.message}"


def aviso(token, message, code, severity="warning"):
    """Um aviso de uma análise estática, na posição de um token."""
    return Diagnostic(message, token.line, token.column, token.end_line, token.end_column,
                      phase="analysis", code=code, severity=severity)


# --- erros léxicos e sintáticos ---

def lexical_diagnostic(error):
    """Um carácter que não pertence à linguagem, por exemplo '@'."""
    return Diagnostic(
        f"Carácter inesperado {error.char!r}.",
        error.line, error.column, error.line, error.column + 1,
        phase="lexical", code="caracter-inesperado",
    )


def parse_document(text):
    """Devolve (árvore, []) se o programa estiver bem escrito, ou (None, [o erro])."""
    try:
        return parser.parse(text), []
    except UnexpectedCharacters as error:
        return None, [lexical_diagnostic(error)]
    except UnexpectedToken as error:
        token = error.token
        if token.type == "$END":
            line = text.count("\n") + 1
            column = len(text.rsplit("\n", 1)[-1]) + 1
            message, span, code = "O programa acaba antes do tempo.", (line, column, line, column), "fim-inesperado"
        else:
            message = f"Não se esperava {str(token)!r} ({token.type})."
            span, code = (token.line, token.column, token.end_line, token.end_column), "token-inesperado"
        if error.expected:
            message += f" Esperava-se: {', '.join(sorted(error.expected))}."
        return None, [Diagnostic(message, *span, phase="syntactic", code=code)]


# --- erros semânticos (Fase I) ---

# o código curto de cada mensagem da gramática de atributos (gramatica_ag.lark)
CODIGOS = {
    "Nome não declarado": "nome-nao-declarado",
    "Nome declarado mais de uma vez": "nome-repetido",
    "Tipo errado": "tipo-errado",
    "Argumentos do template com tipo errado": "argumentos-errados",
    "Template recursivo": "template-recursivo",
    "Dependência circular entre let": "let-circular",
}


def _no_do_erro(error):
    """O nó da árvore onde a condição de contexto falhou.

    O LarkAG não o guarda na exceção, mas o método que a lançou tem uma variável `node`:
    vamos buscá-la ao traceback (o último sítio onde aparece é o mais fundo).
    """
    node, tb = None, error.__traceback__
    while tb is not None:
        node = tb.tb_frame.f_locals.get("node", node)
        tb = tb.tb_next
    return node


def _nomes(node):
    """Os tokens ID do nó, separados em declarações (o nome logo a seguir a texture, material, ...) e usos."""
    declaracoes, usos = [], []
    for sub in node.iter_subtrees_topdown():
        ids = [c for c in sub.children if isinstance(c, Token) and c.type == "ID"]
        if "decl" in sub.data and ids:
            declaracoes.append(ids[0])
            ids = ids[1:]
        usos += ids
    por_ordem = lambda ts: sorted(ts, key=lambda t: (t.line, t.column))
    return por_ordem(declaracoes), por_ordem(usos)


def _culpado(node, message):
    """O nome que causou o erro, para as condições que a Fase I verifica no programa todo."""
    tabela = getattr(node, "tabela", None) or {}
    if message == "Nome não declarado" and hasattr(node, "usos"):
        return {(n, e) for n, e, *_ in node.usos if n not in tabela}, "uso"
    if message == "Tipo errado" and hasattr(node, "usos"):
        compativel = semantica.auxiliares.compativel
        return {(n, e) for n, e, *_ in node.usos
                if tabela.get(n) is not None and not compativel(tabela[n], e)}, "uso"
    if message == "Argumentos do template com tipo errado" and hasattr(node, "usos"):
        argumentos_ok = semantica.auxiliares.argumentos_ok
        return {(u[0], u[1]) for u in node.usos
                if len(u) > 2 and u[2] is not None and not argumentos_ok([u], tabela)}, "uso"
    if message == "Nome declarado mais de uma vez" and hasattr(node, "nomes"):
        vistos, repetidos = set(), set()
        for n, *_ in node.nomes:
            (repetidos if n in vistos else vistos).add(n)
        return repetidos, "segunda declaração"
    return set(), None


def _posicao(node, message):
    """O token a sublinhar: o nome culpado (se der para saber) ou o início do nó que falhou."""
    if node is None:
        return None, None
    nomes, onde = _culpado(node, message)
    declaracoes, usos = _nomes(node)
    if onde == "uso":
        tem = lambda sub, par: par in {(u[0], u[1]) for u in getattr(sub, "usos", None) or []}
        candidatos = []
        for par in nomes:
            for sub in node.iter_subtrees():
                filhos = [c for c in sub.children if hasattr(c, "children")]
                if tem(sub, par) and not any(tem(c, par) for c in filhos):
                    _, usos_ali = _nomes(sub)
                    candidatos += [t for t in usos_ali if str(t) == par[0]]
        if candidatos:
            t = min(candidatos, key=lambda t: (t.line, t.column))
            return t, str(t)
    if onde == "segunda declaração":
        for t in declaracoes:
            if str(t) in nomes and [str(d) for d in declaracoes if d.line <= t.line].count(str(t)) > 1:
                return t, str(t)
    tokens = [t for t in node.scan_values(lambda v: isinstance(v, Token)) if t.line is not None]
    return (min(tokens, key=lambda t: (t.line, t.column)) if tokens else None), None


def semantic_diagnostics(text):
    """Os erros semânticos da Fase I (no máximo um: a gramática de atributos pára no primeiro)."""
    try:
        semantica.analisar(text)
        return []
    except ContextConditionError as error:
        message = str(error)
        token, nome = _posicao(_no_do_erro(error), message)
        texto = f"{message}: {nome}" if nome else message
        code = CODIGOS.get(message, "semantica")
        if token is None:
            return [Diagnostic(texto, 1, 1, 1, 1, phase="semantic", code=code)]
        return [Diagnostic(texto, token.line, token.column, token.end_line, token.end_column,
                           phase="semantic", code=code)]


def analyze(text):
    """Primeiro léxico e sintaxe; só se estiver bem escrito é que se vê a semântica."""
    tree, diagnostics = parse_document(text)
    if diagnostics:
        return diagnostics
    return semantic_diagnostics(text)
