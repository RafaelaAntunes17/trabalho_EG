"""Caravela editor support, adapted from the NB09 demonstration."""

from dataclasses import asdict, dataclass
import json
import sys
from pathlib import Path


from lark import Lark
from lark.exceptions import UnexpectedCharacters, UnexpectedToken



# Find Fase_I relative to this file.
FASE_I = Path(__file__).resolve().parents[3] / "Fase_I"
sys.path.insert(0, str(FASE_I))


# Use our group's Caravela parser.
from caravela.sintaxe import GRAMATICA
from caravela.semantica import analisar
from lark_ag import ContextConditionError

parser = Lark(
    GRAMATICA,
    parser="lalr",
    lexer="basic",
    strict=True,
    propagate_positions=True,
)


@dataclass
class Diagnostic:
    message: str
    line: int
    column: int
    end_line: int
    end_column: int
    phase: str
    code: str
    severity: str = "error"

    def to_dict(self):
        return asdict(self)


def parse_document(text):
    try:
        return parser.parse(text), []
    except UnexpectedCharacters as error:
        return None, [Diagnostic(
            f"Unexpected character {error.char!r}.",
            error.line, error.column, error.line, error.column + 1,
            phase="lexical", code="unexpected-character",
        )]
    except UnexpectedToken as error:
        token = error.token
        if token.type == "$END":
            line = text.count("\n") + 1
            column = len(text.rsplit("\n", 1)[-1]) + 1
            message, span, code = "Unexpected end of input.", (line, column, line, column), "unexpected-end"
        else:
            message = f"Unexpected {token.type} {str(token)!r}."
            span, code = (token.line, token.column, token.end_line, token.end_column), "unexpected-token"
        if error.expected:
            message += f" Expected: {', '.join(sorted(error.expected))}."
        return None, [Diagnostic(message, *span, phase="syntactic", code=code)]


def outline_symbol(tree, name):
    return {
        "name": str(name),
        "line": tree.meta.line, "column": tree.meta.column,
        "end_line": tree.meta.end_line, "end_column": tree.meta.end_column,
        "name_line": name.line, "name_column": name.column,
        "name_end_line": name.end_line, "name_end_column": name.end_column,
    }

def analyze(text):
    tree, diagnostics = parse_document(text)
    if diagnostics:
        return diagnostics

    try:
        analisar(text)
        return []
    except ContextConditionError as error:
        return [Diagnostic(
            message=str(error),
            line=1,
            column=1,
            end_line=1,
            end_column=1,
            phase="semantic",
            code="context-condition",
        )]


def document_symbols(text):
    tree, diagnostics = parse_document(text)
    if diagnostics:
        return []

    symbols = []

    for item in tree.children:
        if item.data != "decl":
            continue

        declaration = item.children[0]

        if declaration.data == "background_decl":
            continue

        name = declaration.children[0]
        symbol = outline_symbol(declaration, name)
        symbol["detail"] = str(declaration.data).removesuffix("_decl")
        symbols.append(symbol)

    return symbols


def main():
    text = sys.stdin.read()
    if "--symbols" in sys.argv[1:]:
        print(json.dumps(document_symbols(text)))
    else:
        print(json.dumps([diagnostic.to_dict() for diagnostic in analyze(text)]))


if __name__ == "__main__":
    main()
