"""Check visible CLI output, including the Markdown escapes and code spans around formulas."""
from io import StringIO

from rich.console import Console

from freehand import tui, ui


def render(source):
    output = StringIO()
    Console(file=output, width=120, force_terminal=False).print(ui.Md(source))
    return "\n".join(line.rstrip() for line in output.getvalue().strip().splitlines())


conditions = (r"\begin{aligned} ①\quad &Close>MA200\\ ②\quad &MA200_t>MA200_{t-60}\\ "
              r"③\quad &Close>MA60 \end{aligned}")
expected = "①  Close > MA200\n②  MA200ₜ > MA200ₜ₋₆₀\n③  Close > MA60"
assert render(r"\[ " + conditions + r" \]") == expected
assert render("条件\n$$\n" + conditions + "\n$$\n结束") == "条件\n" + expected + "\n结束"
assert render(r"**公式** $x^2 \geq \alpha$ 和 \(\frac{a+b}{\sqrt{x}}\)") == "公式 x² ≥ α 和 (a+b)/√x"
assert render(r"$$\sum_{i=1}^{n} x_i \times \frac{a}{b}$$") == "∑ᵢ₌₁ⁿ xᵢ × a/b"
assert render(r"单价 $20 到 $40，另有 $x_1$") == "单价 $20 到 $40，另有 x₁"
assert render(r"`$x^2$` 和 `\(\alpha\)`") == r"$x^2$ 和 \(\alpha\)"
assert render("~~~text\n$x^2$\n~~~") == "$x^2$"
assert render(r"\[\unknown{x}\]") == r"\[\unknown{x}\]"
assert render(r"$\frac{x}$") == r"$\frac{x}$"
assert render(r"价格 $20 到 $30，$x_i \leq \alpha$。") == "价格 $20 到 $30，xᵢ ≤ α。"
assert render(conditions) == expected
assert render(r"\$\alpha and \$25") == r"$\alpha and $25"
assert render(r"$\sqrt{x^2+y^2}$") == "√(x²+y²)"
assert render(r"$\frac{1}{1+\frac{a}{b}}$") == "1/(1+a/b)"

log = tui.ScreenLog()
console = Console(file=log, force_terminal=True, width=60, highlight=False, color_system=None)
renderer = ui.Renderer(console, live=True, draw_spinner=False)
source = "过滤条件\n\\[\n" + conditions.replace(r"\\", "\\\\\n") + "\n\\]\n结束\n"
for offset in range(0, len(source), 5):
    renderer.write(source[offset:offset + 5], "text")
renderer.close_line()
log.view(20)
first = next(i for i in range(len(log.lines)) if "①" in log.plain(i))
log.press(first, 0)
log.drag(first + 2, 59)
assert log.selected() == expected, repr(log.selected())
