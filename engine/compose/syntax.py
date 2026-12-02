"""Syntax colouring shared by every compose renderer (Manim scenes, thumbnails, stories).

    tokens("for i in range(n):", "python", palette) -> [("for", "#FF4D63"), (" ", ...), ...]

Languages: python, cpp, java, html, css, and auto (html when the line has "<", otherwise css).
`palette` maps roles (keyword, builtin, number, string, comment, ...) to #hex colours; it comes
from the spec's brand.syntax merged over schema.DEFAULT_SYNTAX.
"""
from __future__ import annotations

import re

from engine.compose.schema import DEFAULT_SYNTAX

PY_KEYWORDS = {"class", "def", "for", "in", "if", "elif", "else", "return", "while", "not", "and", "or", "is",
               "import", "from", "None", "True", "False", "break", "continue", "lambda", "with", "as", "pass",
               "yield", "try", "except", "finally", "raise", "global", "nonlocal", "del", "assert"}
PY_BUILTINS = {"enumerate", "range", "len", "List", "int", "str", "dict", "set", "list", "print", "sorted", "min",
               "max", "sum", "abs", "Optional", "bool", "float", "zip", "map", "heapq", "collections", "defaultdict",
               "Counter", "deque", "tuple", "reversed", "any", "all", "ord", "chr", "isinstance", "ListNode", "TreeNode"}
PY_TOKEN = re.compile(r"(#.*$|\"[^\"]*\"|'[^']*'|\d+\.?\d*|[A-Za-z_][A-Za-z0-9_]*|->|==|!=|<=|>=|//|\*\*"
                      r"|[-+*/%=<>]|[()\[\]{}:,.]|\s+|.)")
HTML_TOKEN = re.compile(r'(</?[a-zA-Z0-9]+|/?>|[a-zA-Z-]+(?==)|"[^"]*"|&[a-z]+;|=|[^<>&"=]+|.)')
CSS_TOKEN = re.compile(
    r'(/\*.*?\*/|/\*.*$|"[^"]*"|\'[^\']*\'|![a-z]+|-?\d*\.?\d+(?:px|r?em|%|s|ms|vh|vw|deg|fr)?'
    r'|--[a-zA-Z0-9-]+|[#.]?[a-zA-Z_][a-zA-Z0-9_-]*|[{}():;,>*+~/]|\s+|.)')
CSS_NUM = re.compile(r'-?\d*\.?\d+(?:px|r?em|%|s|ms|vh|vw|deg|fr)?')


def _python(line, p):
    prev = ""
    for tok in PY_TOKEN.findall(line):
        role = "plain"
        if tok.startswith("#"):
            role = "comment"
        elif tok[0] in "\"'":
            role = "string"
        elif tok[0].isdigit():
            role = "number"
        elif tok in PY_KEYWORDS:
            role = "keyword"
        elif tok in PY_BUILTINS:
            role = "builtin"
        elif tok == "self":
            role = "self"
        elif prev in ("def", "class"):
            role = "def_name"
        elif re.fullmatch(r"[-+*/%=<>]|->|==|!=|<=|>=|//|\*\*", tok):
            role = "operator"
        elif tok in "()[]{}:,.":
            role = "punct"
        yield tok, p[role]
        if tok.strip():
            prev = tok


CPP_KEYWORDS = {"class", "public", "private", "protected", "return", "for", "while", "if", "else", "do", "break",
                "continue", "const", "auto", "static", "struct", "new", "delete", "nullptr", "true", "false", "this",
                "using", "namespace", "template", "typename", "switch", "case", "default", "operator", "virtual"}
CPP_TYPES = {"int", "long", "short", "double", "float", "bool", "char", "void", "size_t", "unsigned", "string",
             "vector", "unordered_map", "unordered_set", "map", "set", "pair", "queue", "stack", "deque",
             "priority_queue", "array", "ListNode", "TreeNode", "std", "min", "max", "sort", "swap", "reverse"}
JAVA_KEYWORDS = {"class", "public", "private", "protected", "static", "final", "return", "for", "while", "if",
                 "else", "do", "break", "continue", "new", "null", "true", "false", "this", "import", "void",
                 "switch", "case", "default", "extends", "implements", "interface", "throws", "throw", "try",
                 "catch", "finally"}
JAVA_TYPES = {"int", "long", "short", "double", "float", "boolean", "char", "byte", "String", "Integer", "Long",
              "Boolean", "Character", "Double", "Map", "HashMap", "TreeMap", "Set", "HashSet", "TreeSet", "List",
              "ArrayList", "LinkedList", "Deque", "ArrayDeque", "Queue", "PriorityQueue", "Arrays", "Collections",
              "Math", "StringBuilder", "Object", "ListNode", "TreeNode"}
CLIKE_TOKEN = re.compile(r"(//.*$|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|\d+\.?\d*[LlFf]?|#\s*[a-z]+"
                         r"|[A-Za-z_][A-Za-z0-9_]*|->|::|==|!=|<=|>=|&&|\|\||\+\+|--|[-+*/%=<>!&|^~?]|[()\[\]{};:,.]|\s+|.)")


def _clike(line, p, keywords, types):
    prev = ""
    toks = CLIKE_TOKEN.findall(line)
    for k, tok in enumerate(toks):
        nxt = next((t for t in toks[k + 1:] if t.strip()), "")
        role = "plain"
        if tok.startswith("//") or tok.startswith("/*"):
            role = "comment"
        elif tok[0] in "\"'":
            role = "string"
        elif tok[0].isdigit():
            role = "number"
        elif tok.startswith("#"):
            role = "keyword"
        elif tok in keywords:
            role = "keyword"
        elif tok in types:
            role = "builtin"
        elif prev in ("class", "struct"):
            role = "def_name"
        elif re.fullmatch(r"[A-Za-z_]\w*", tok) and nxt == "(" and prev not in (".", "->", "new", "return", "="):
            role = "def_name" if prev in types or prev in (">", "]", "*", "&") or prev[:1].isupper() else "plain"
        elif re.fullmatch(r"->|::|==|!=|<=|>=|&&|\|\||\+\+|--|[-+*/%=<>!&|^~?]", tok):
            role = "operator"
        elif tok in "()[]{};:,.":
            role = "punct"
        yield tok, p[role]
        if tok.strip():
            prev = tok


def _html(line, p):
    in_tag = False
    for tok in HTML_TOKEN.findall(line):
        role = "plain"
        if tok.startswith("<"):
            role, in_tag = "tag", True
        elif tok in (">", "/>"):
            role, in_tag = "tag", False
        elif tok.startswith('"'):
            role = "value"
        elif tok.startswith("&") and tok.endswith(";"):
            role = "entity"
        elif in_tag and re.fullmatch(r"[a-zA-Z-]+", tok):
            role = "attr"
        elif tok == "=":
            role = "punct"
        yield tok, p[role]


def _css(line, p):
    s = line.strip()
    mode = "sel" if ("{" in s or s.startswith("}")) else "prop" if (":" in s or s.startswith("--")) else "val"
    for tok in CSS_TOKEN.findall(line):
        role = "plain"
        if tok.startswith("/*"):
            role = "comment"
        elif tok.isspace():
            pass
        elif tok == "{":
            role, mode = "punct", "prop"
        elif tok == "}":
            role, mode = "punct", "sel"
        elif tok == ";":
            role, mode = "punct", "prop"
        elif tok == ":":
            role = "punct"
            if mode == "prop":
                mode = "val"
            elif mode == "sel":
                role = "tag"
        elif tok in "(),":
            role = "punct"
        elif mode == "sel":
            role = "number" if CSS_NUM.fullmatch(tok) else "tag"
        elif mode == "prop":
            role = "attr"
        elif tok.startswith("!"):
            role = "tag"
        elif CSS_NUM.fullmatch(tok):
            role = "number"
        elif tok.startswith("--"):
            role = "attr"
        elif tok not in "+-*/":
            role = "value"
        yield tok, p[role]


def tokens(line: str, language: str = "python", palette: dict | None = None) -> list[tuple[str, str]]:
    p = {**DEFAULT_SYNTAX, **(palette or {})}
    if language == "auto":
        language = "html" if "<" in line else "css"
    if language == "cpp":
        return list(_clike(line, p, CPP_KEYWORDS, CPP_TYPES))
    if language == "java":
        return list(_clike(line, p, JAVA_KEYWORDS, JAVA_TYPES))
    fn = {"python": _python, "html": _html, "css": _css}[language]
    return list(fn(line, p))


def rgb(hex_col: str) -> tuple[int, int, int]:
    return tuple(int(hex_col[i:i + 2], 16) for i in (1, 3, 5))
