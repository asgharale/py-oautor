"""Exact equivalence for bounded polynomials in single-letter variables."""

import ast
import re
from decimal import Decimal
from fractions import Fraction


TOKEN = re.compile(r"\d+(?:\.\d*)?|\.\d+|[a-z()+*/-]")
FRACTION = re.compile(r"\\(?:d?frac|tfrac)\{([^{}]+)\}\{([^{}]+)\}")
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def polynomial(text):
    if len(text) > 160:
        raise ValueError("Expression is too long.")
    text = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+", lambda m: "^" + m[0].translate(SUPERSCRIPTS), text)
    text = text.replace("−", "-").replace("÷", "/").replace(r"\div", "/")
    while FRACTION.search(text):
        text = FRACTION.sub(r"((\1)/(\2))", text)
    text = text.replace("^", "**").replace("{", "(").replace("}", ")")
    tokens = TOKEN.findall(text)
    if not tokens or "".join(tokens) != text or len(tokens) > 100:
        raise ValueError("Unsupported polynomial syntax.")
    expression = [tokens[0]]
    for previous, current in zip(tokens, tokens[1:]):
        if (previous[-1].isalnum() or previous == ")") and (current.isalpha() or current == "("):
            expression.append("*")
        expression.append(current)
    source = "".join(expression)
    tree = ast.parse(source, mode="eval")

    def bounded(terms):
        terms = {key: value for key, value in terms.items() if value}
        if len(terms) > 128 or any(
            len(key) > 20 or max(value.numerator.bit_length(), value.denominator.bit_length()) > 512
            for key, value in terms.items()
        ):
            raise ValueError("Polynomial outside the supported range.")
        return terms

    def multiply(left, right):
        terms = {}
        for a, first in left.items():
            for b, second in right.items():
                key = "".join(sorted(a + b))
                terms[key] = terms.get(key, 0) + first * second
        return bounded(terms)

    def evaluate(node):
        if isinstance(node, ast.Name) and len(node.id) == 1:
            return {node.id: Fraction(1)}
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return bounded({"": Fraction(Decimal(ast.get_source_segment(source, node)))})
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            terms = evaluate(node.operand)
            return {key: -value for key, value in terms.items()} if isinstance(node.op, ast.USub) else terms
        if not isinstance(node, ast.BinOp):
            raise ValueError("Unsupported polynomial term.")
        left, right = evaluate(node.left), evaluate(node.right)
        if isinstance(node.op, (ast.Add, ast.Sub)):
            sign = -1 if isinstance(node.op, ast.Sub) else 1
            for key, value in right.items():
                left[key] = left.get(key, 0) + sign * value
            return bounded(left)
        if isinstance(node.op, ast.Mult):
            return multiply(left, right)
        if isinstance(node.op, ast.Div) and right.keys() == {""}:
            return bounded({key: value / right[""] for key, value in left.items()})
        if isinstance(node.op, ast.Pow) and right.keys() <= {""}:
            exponent = right.get("", Fraction(0))
            if exponent.denominator == 1 and 0 <= exponent <= 12:
                terms = {"": Fraction(1)}
                for _ in range(int(exponent)):
                    terms = multiply(terms, left)
                return terms
        raise ValueError("Unsupported polynomial operation.")

    return evaluate(tree.body)


def equivalent_polynomial(left, right):
    if "=" in left or "=" in right:
        # A scaffold can require a particular intermediate equation. Compare
        # each side separately so a later equation with the same solution fails.
        if left.count("=") != 1 or right.count("=") != 1:
            return False
        try:
            return all(polynomial(a) == polynomial(b) for a, b in zip(left.split("="), right.split("=")))
        except (ValueError, SyntaxError, ArithmeticError):
            return False
    # Keep authored numeric tolerances and require a symbolic answer key.
    if not re.search(r"[a-z]", re.sub(r"\\[a-z]+", "", right)):
        return False
    try:
        return polynomial(left) == polynomial(right)
    except (ValueError, SyntaxError, ArithmeticError):
        return False
