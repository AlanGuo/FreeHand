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
    "mid": "∣", "vert": "|", "subset": "⊂", "subseteq": "⊆", "emptyset": "∅",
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
    "^": str.maketrans("0123456789+-=()abcdefghijklmnoprstuvwxyz/",
                       "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ⁄"),
}
DELIMITERS = {r"\[": r"\]", r"\(": r"\)", "$$": "$$", "$": "$"}
ALIGNED = re.compile(r"\\begin\{(aligned|align\*?|gathered)\}(.*?)\\end\{\1\}", re.S)


def expression(source: str) -> str:
    tokens = iter(re.findall(r"\\[a-zA-Z]+|\\.|.", source))

    def argument() -> str:
        token = next(tokens)
        while token.isspace():
            token = next(tokens)
        return atom(token, argument_group=True)

    def grouped(value: str) -> str:
        return value if re.fullmatch(r"√?[\w.]+", value) else f"({value})"

    def atom(token: str, argument_group: bool = False) -> str:
        if token == "{":
            parts = []
            while (part := next(tokens)) != "}":
                parts.append(atom(part))
            value = "".join(parts)
            return value if argument_group else "{" + value + "}"
        if token == "}":
            raise ValueError
        if token in SCRIPTS:
            value = argument()
            table = SCRIPTS[token]
            script = value
            if token == "^":
                script = re.sub(r" *([/+=()-]) *", r"\1", value.strip().replace("−", "-"))
            if script and all(ord(c) in table for c in script):
                # A fraction slash is full height. Keep the whole exponent visibly grouped.
                if "/" in script and not re.fullmatch(r"\([^()]*\)", script):
                    script = f"({script})"
                return script.translate(table)
            if token == "^" and value and not any(c in value for c in "\\{}"):
                return f"^({value})"
            if token == "_" and value.isalnum():
                return "_" + value
            return token + "{" + value + "}"
        if not token.startswith("\\"):
            return token
        cmd = token[1:]
        if cmd in ("frac", "dfrac", "tfrac"):
            return grouped(argument()) + "/" + grouped(argument())
        if cmd == "boxed":
            return "【" + argument() + "】"
        if cmd == "sqrt":
            if (value := argument()) == "[":
                raise ValueError
            return "√" + grouped(value)
        if cmd in ("text", "mathrm", "mathbf", "mathit", "operatorname"):
            return argument()
        if cmd in ("log", "ln", "exp", "sin", "cos", "tan", "max", "min", "lim"):
            return cmd
        if cmd in ("begin", "end"):
            raise ValueError
        return SYMBOLS.get(cmd, token)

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
            rows.append(re.sub(r" ?(<=|>=|[=<>≤≥≠≈×∣∩∪∈∉⊂⊆]) ?", r" \1 ", text).strip())
    return "\n".join(rows)


# Bound lookahead so an unclosed bracket cannot hold the rest of a streamed response.
MAX_ROWS = 32
DISPLAY = {r"\[": r"\]", "$$": "$$", "[": "]"}
MATH_HINT = re.compile(r"[_^]\{|\\(?:boxed|mid|cap|cup|frac|sqrt|sum|geq|leq)\b")


def display_start(line: str) -> str:
    if line.startswith("[") and (line == "[" or MATH_HINT.search(line)):
        return "["
    return line[:2] if line[:2] in DISPLAY else ""


def pending_display(lines: list[str]) -> bool:
    closing = ""
    for line in lines[-MAX_ROWS:]:
        if not closing:
            opening = display_start(line.strip())
            if not opening:
                continue
            closing = DISPLAY[opening]
            line = line.strip()[len(opening):]
        if closing in line:
            closing = ""
    return bool(closing)


def normalize_displays(source: str) -> str:
    """Repair standalone pasted math before blank lines or '=' become Markdown block boundaries."""
    lines = source.split("\n")
    fence = ""
    out = []
    skip = 0
    for i, line in enumerate(lines):
        if i < skip:
            continue
        out.append(line)
        first = line.strip()
        if fence:
            if first.startswith(fence) and not first.strip(fence[0]):
                fence = ""
            continue
        if match := re.match(r"`{3,}|~{3,}", first):
            fence = match[0]
            continue
        opening = display_start(first)
        if not opening or line.startswith(("    ", "\t")):
            continue
        closing = DISPLAY[opening]
        for j in range(i, min(i + MAX_ROWS, len(lines))):
            part = lines[j].strip().removesuffix("\\").rstrip()
            if j == i:
                part = part[len(opening):]
            if closing in part or "`" in part or "~~~" in part:
                break
        if not part.endswith(closing):
            continue
        raw = "\n".join(lines[i:j + 1]).strip().removesuffix("\\").strip()
        body = raw[len(opening):-len(closing)]
        if not body.strip() or "`" in body or closing in body:
            continue
        if opening == "[":
            if not MATH_HINT.search(body) or "[" in body or "$" in body:
                continue
            body = body.replace(r"\_", "_")
            opening, closing = r"\[", r"\]"
        body = re.sub(r"(?<!\\)\\[ \t]*$", "", body, flags=re.M).strip()
        body = re.sub(r"\n\s*=\s*\n", " = ", body)
        body = re.sub(r"\n[ \t]*\n\s*", lambda _: r"\\", body)
        out[-1] = opening + body.replace("\n", " ") + closing
        skip = j + 1
    return "\n".join(out)


BOXED = re.compile(r"\\boxed[ \t]*\{")


def boxed_end(source: str, start: int, limit: int) -> int | None:
    """Find the matching brace, including nested arguments and escaped literal braces."""
    match = BOXED.match(source, start, limit)
    if not match:
        return None
    depth, pos = 1, match.end()
    while pos < limit:
        char = source[pos]
        pos += 1
        if char == "\\":
            pos += 1
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if not depth:
                return pos
    return None


def formula(state: StateInline, silent: bool) -> bool:
    """Read math before Markdown consumes backslashes, underscores and double backslashes."""
    src, start = state.src, state.pos
    opening = src[start:start + 2]
    if box_end := boxed_end(src, start, state.posMax):
        body = src[start:box_end]
        state.pos = box_end
    elif aligned := ALIGNED.match(src, start, state.posMax):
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
        stripped = body.strip()
        boxed = boxed_end(stripped, 0, len(stripped)) == len(stripped)
        try:
            text = render(stripped[stripped.index("{") + 1:-1] if boxed else body)
            if not text or (text == body and "\\" in text):
                raise ValueError
        except (ValueError, StopIteration, RecursionError):
            boxed = False
            text = src[start:state.pos]
        if boxed:
            before = src[src.rfind("\n", 0, start) + 1:start]
            after = src[state.pos:state.posMax].partition("\n")[0]
            if before.strip() or after.strip():
                text, boxed = "【" + text + "】", False
        display = boxed or opening not in (r"\(", "$")
        if display and state.tokens and not state.pending and state.tokens[-1].type == "softbreak":
            state.tokens[-1].type = "hardbreak"
        state.push("boxed" if boxed else "text", "", 0).content = text
        if display and state.pos < state.posMax and src[state.pos] == "\n":
            state.push("hardbreak", "br", 0)
            state.pos += 1
    return True


markdown = MarkdownIt().enable("strikethrough").enable("table")
markdown.inline.ruler.before("escape", "formula", formula)
