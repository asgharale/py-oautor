import ast
import operator
import re
from decimal import Decimal
from fractions import Fraction

from .symbolic import equivalent_polynomial


PLACEHOLDER = re.compile(r"@\{([^{}]+)\}")
SCALE = 2 ** 32
LOCALIZED_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫٬", "01234567890123456789.,")


def original_choice(seed, count):
    """Reproduce the first random-seed draw used by OATutor's chooseVariables."""
    state = 0xEFC8249D

    def mash(codes):
        nonlocal state
        for code in codes:
            state += code
            value = 0.02519603282416938 * state
            state = int(value) % SCALE
            value = (value - state) * state
            state = int(value) % SCALE
            state += (value - state) * SCALE
        return (int(state) % SCALE) / SCALE

    values = [mash((32,)) for _ in range(48)]
    clean = re.sub(r"[\x00-\x1f]", "", seed.strip()).encode("utf-16-le", "surrogatepass")
    codes = [int.from_bytes(clean[i:i + 2], "little") for i in range(0, len(clean), 2)]
    if codes:
        mash(codes)
    else:
        state = 0xEFC8249D
    for code in codes:
        digits = tuple(map(ord, str(code))) if code else ()
        for index, value in enumerate(values):
            values[index] = (value - mash(digits)) % 1
    first = 1768863 * values[0] + 1 / SCALE
    second = 1768863 * values[1] + int(first) / SCALE
    return int(count * (first % 1 + int((second % 1) * 2 ** 21) / 2 ** 53))


def choose_variables(options, seed):
    options = {name: values for name, values in (options or {}).items() if values}
    if not options:
        return {}
    choice = original_choice(seed, max(map(len, options.values()))) + 1
    return {name: values[choice % len(values)] for name, values in options.items()}


def substitute(text, variables):
    return PLACEHOLDER.sub(lambda match: str(variables.get(match[1], match[0])), str(text or ""))


def normalize(text):
    text = text.translate(LOCALIZED_DIGITS)
    text = re.sub(r"\s+", "", text).replace(r"\left", "").replace(r"\right", "").replace("$", "")
    return text.replace(r"\times", "*").replace(r"\cdot", "*").replace("×", "*")


OPERATIONS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def numeric_expression(text):
    text = normalize(text).replace("−", "-").replace("×", "*").replace("÷", "/")
    text = text.replace(r"\div", "/")
    if re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?", text):
        text = text.replace(",", "")
    text = re.sub(r"\\(?:d?frac)\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", text)
    text = text.replace("^", "**").replace("{", "(").replace("}", ")")
    if len(text) > 160 or not re.fullmatch(r"[0-9eE+*/().-]+", text):
        raise ValueError("Unsupported numeric syntax.")

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            literal = Decimal(ast.get_source_segment(text, node))
            if not literal.is_finite() or abs(literal.adjusted()) > 100:
                raise ValueError("Number outside the supported range.")
            value = Fraction(literal)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            if isinstance(node.op, ast.USub):
                value = -value
        elif isinstance(node, ast.BinOp):
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and right.denominator == 1 and abs(right) <= 16:
                value = left ** int(right)
            elif type(node.op) in OPERATIONS:
                value = OPERATIONS[type(node.op)](left, right)
            else:
                raise ValueError("Unsupported operation.")
        else:
            raise ValueError("Unsupported expression.")
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > 512:
            raise ValueError("Expression outside the supported range.")
        return value

    return evaluate(ast.parse(text, mode="eval").body)


def keyboard_fraction(answer):
    """Render a simple algebraic fraction with explicit grouping for text inputs."""
    match = re.fullmatch(r"\\(?:d?frac)\{([^{}]+)\}\{([^{}]+)\}", normalize(answer))
    if not match:
        return None
    top, bottom = match.groups()
    if "+" in top or "-" in top[1:]:
        top = f"({top})"
    if not re.fullmatch(r"\d+|[a-z]", bottom):
        bottom = f"({bottom})"
    return f"{top}/{bottom}"


def grade_answer(attempt, answers, answer_type, precision=5, *, symbolic=True):
    normalized = normalize(attempt)
    if not normalized:
        return False
    if normalized in map(normalize, answers):
        return True
    if answer_type == "string":
        return False
    if "/" in normalized and any(normalized == keyboard_fraction(answer) for answer in answers):
        return True
    if symbolic and any(equivalent_polynomial(normalized, normalize(answer)) for answer in answers):
        return True
    try:
        submitted = numeric_expression(attempt)
    except (ValueError, SyntaxError, ArithmeticError):
        return False
    for answer in answers:
        try:
            expected = numeric_expression(answer)
        except (ValueError, SyntaxError, ArithmeticError):
            continue
        if answer_type == "arithmetic" and submitted == expected:
            return True
        if answer_type != "arithmetic":
            scale = 10 ** precision
            if (submitted * scale + Fraction(1, 2)) // 1 == (expected * scale + Fraction(1, 2)) // 1:
                return True
    return False
