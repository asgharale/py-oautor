import re


FRACTION_PRODUCT_STEPS = {f"a8583b4FracDec{number}a" for number in range(10, 15)}

INTERVAL_ANSWERS = {
    "afaf721inequalities2c": r"$$[\frac{3}{4},\infty)$$",
    "afaf721inequalities3c": r"$$(-\infty,\frac{-2}{3})$$",
}


def fraction_products(text):
    """Keep the parenthesized expression outside the fraction bar."""
    return re.sub(
        r"\\frac\{([^{}]+)\}\{(\d+)(\\left\([^{}]+\\right\))\}",
        r"\\frac{\1}{\2}\3",
        text,
    )


def correct_equation_inequality_step(step):
    key = step["id"]
    hints = step.get("hints", {}).get("DefaultPathway", [])
    if key in FRACTION_PRODUCT_STEPS:
        step["stepTitle"] = fraction_products(step["stepTitle"])
        for hint in hints:
            hint["text"] = fraction_products(hint["text"])
            if hint["id"] == "a8583b4FracDec11a-h4":
                hint["text"] = hint["text"].replace('"s"', '"p"')
    if key in INTERVAL_ANSWERS:
        previous = step["stepAnswer"][0]
        corrected = INTERVAL_ANSWERS[key]
        step["stepAnswer"] = [corrected]
        step["choices"] = [corrected if choice == previous else choice for choice in step["choices"]]
