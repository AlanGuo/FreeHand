"""Render common TeX expressions as selectable text in the terminal."""
from __future__ import annotations

import re

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline

SYMBOLS = {
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠", "approx": "≈", "equiv": "≡",
    "times": "×", "cdot": "·", "div": "÷", "pm": "±", "mp": "∓", "propto": "∝", "infty": "∞",
    "sum": "∑", "prod": "∏", "int": "∫", "partial": "∂", "nabla": "∇", "to": "→", "rightarrow": "→",
    "leftarrow": "←", "Rightarrow": "⇒", "in": "∈", "notin": "∉", "cup": "∪", "cap": "∩",
    "ldots": "…", "cdots": "⋯", "left": "", "right": "", "quad": "  ", "qquad": "    ",
    ",": " ", ";": " ", "!": "", " ": " ", "%": "%", "_": "_", "&": "&", "{": "{", "}": "}", "$": "$",
}
GREEK = ("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron "
         "pi rho sigma tau upsilon phi chi psi omega")
for name, letter in zip(GREEK.split(), "αβγδεζηθικλμνξοπρστυφχψω"):
    SYMBOLS[name] = letter
    SYMBOLS[name.capitalize()] = letter.upper()

SCRIPTS = {
    "_": str.maketrans("0123456789+-=()aehijklmnoprstuvx",
                       "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ"),
    "^": str.maketrans("0123456789+-=()abcdefghijklmnoprstuvwxyz",
                       "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ"),
}
DELIMITERS = {r"\[": r"\]", r"\(": r"\)", "$$": "$$", "$": "$"}
ALIGNED = re.compile(r"\\begin\{(aligned|align\*?|gathered)\}(.*?)\\end\{\1\}", re.S)


def expression(source: str) -> str:
    tokens = iter(re.findall(r"\\[a-zA-Z]+|\\.|.", source))

    def argument() -> str:
        token = next(tokens)
        while token.isspace():
            token = next(tokens)
        return atom(token)

    def grouped(value: str) -> str:
        return value if re.fullmatch(r"√?[\w.]+", value) else f"({value})"

    def atom(token: str) -> str:
        if token == "{":
            parts = []
            while (part := next(tokens)) != "}":
                parts.append(atom(part))
            return "".join(parts)
        if token == "}":
            raise ValueError
        if token in SCRIPTS:
            value = argument()
            table = SCRIPTS[token]
            return value.translate(table) if all(ord(c) in table for c in value) else token + "{" + value + "}"
        if not token.startswith("\\"):
            return token
        cmd = token[1:]
        if cmd in ("frac", "dfrac", "tfrac"):
            return grouped(argument()) + "/" + grouped(argument())
        if cmd == "sqrt":
            if (value := argument()) == "[":
                raise ValueError
            return "√" + grouped(value)
        if cmd in ("text", "mathrm", "mathbf", "mathit", "operatorname"):
            return argument()
        if cmd in ("log", "ln", "exp", "sin", "cos", "tan", "max", "min", "lim"):
            return cmd
        return SYMBOLS[cmd]

    result = []
    for token in tokens:
        if token == " " and result and result[-1] in ("  ", "    "):
            continue
        result.append(atom(token))
    return "".join(result)


def render(body: str) -> str:
    aligned = ALIGNED.fullmatch(body.strip())
    if aligned:
        body = re.sub(r"(?<!\\)&", "", aligned[2])
    rows = []
    for line in body.split(r"\\"):
        if line.strip():
            text = expression(" ".join(line.split()))
            rows.append(re.sub(r" ?(<=|>=|[=<>≤≥≠≈×]) ?", r" \1 ", text).strip())
    return "\n".join(rows)


def formula(state: StateInline, silent: bool) -> bool:
    """Read math before Markdown consumes backslashes, underscores and double backslashes."""
    src, start = state.src, state.pos
    opening = src[start:start + 2]
    if aligned := ALIGNED.match(src, start, state.posMax):
        body = aligned[0]
        state.pos = aligned.end()
    else:
        if opening not in DELIMITERS:
            if src[start] != "$":
                return False
            opening = "$"
        begin = start + len(opening)
        closing = DELIMITERS[opening]
        end = src.find(closing, begin, state.posMax)
        if end <= begin:
            return False
        body = src[begin:end]
        if opening == "$":
            # Don't pair a price with the opening dollar of the next formula.
            if body[0].isspace() or body[-1].isspace() or body[-1] in "，。；：、,;:":
                return False
            if "\n" in body or "`" in body or src[end + 1:end + 2].isdigit():
                return False
        state.pos = end + len(closing)
    if not silent:
        try:
            text = render(body)
        except (KeyError, ValueError, StopIteration, RecursionError):
            text = src[start:state.pos]
        display = opening not in (r"\(", "$")
        if display and state.tokens and not state.pending and state.tokens[-1].type == "softbreak":
            state.tokens[-1].type = "hardbreak"
        state.push("text", "", 0).content = text
        if display and state.pos < state.posMax and src[state.pos] == "\n":
            state.push("hardbreak", "br", 0)
            state.pos += 1
    return True


markdown = MarkdownIt().enable("strikethrough").enable("table")
markdown.inline.ruler.before("escape", "formula", formula)
