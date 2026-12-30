"""Safe fixed-point arithmetic calculator using Decimal."""

from decimal import Decimal, DecimalException, localcontext

MAX_EXPRESSION_LENGTH = 120
MAX_LITERAL_DIGITS = 12
MAX_DEPTH = 32
ERROR = "invalid expression"


def _fail() -> None:
    raise ValueError(ERROR)


def _format(value: Decimal) -> str:
    if value == 0:
        return "0"
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def calculate(expression: str) -> str:
    """Evaluate an arithmetic expression and return fixed-point text."""
    if (
        not isinstance(expression, str)
        or not expression
        or len(expression) > MAX_EXPRESSION_LENGTH
    ):
        _fail()

    length = len(expression)
    pos = 0

    def skip_spaces() -> None:
        nonlocal pos
        while pos < length and expression[pos] == " ":
            pos += 1

    def number() -> Decimal:
        nonlocal pos
        start = pos
        digits = 0

        while pos < length and "0" <= expression[pos] <= "9":
            pos += 1
            digits += 1

        if pos < length and expression[pos] == ".":
            pos += 1
            fraction_start = pos
            while pos < length and "0" <= expression[pos] <= "9":
                pos += 1
                digits += 1
            if pos == fraction_start:
                _fail()

        if digits == 0 or digits > MAX_LITERAL_DIGITS:
            _fail()
        try:
            return Decimal(expression[start:pos])
        except DecimalException:
            _fail()

    def parse_sum(depth: int) -> Decimal:
        nonlocal pos
        if depth > MAX_DEPTH:
            _fail()
        value = term(depth)
        while True:
            skip_spaces()
            if pos < length and expression[pos] == "+":
                pos += 1
                value += term(depth)
            elif pos < length and expression[pos] == "-":
                pos += 1
                value -= term(depth)
            else:
                return value

    def term(depth: int) -> Decimal:
        nonlocal pos
        value = unary(depth)
        while True:
            skip_spaces()
            if pos < length and expression[pos] == "*":
                pos += 1
                value *= unary(depth)
            elif pos < length and expression[pos] == "/":
                pos += 1
                divisor = unary(depth)
                if divisor == 0:
                    _fail()
                value /= divisor
            else:
                return value

    def unary(depth: int) -> Decimal:
        nonlocal pos
        skip_spaces()
        if pos < length and expression[pos] in "+-":
            sign = expression[pos]
            pos += 1
            if depth >= MAX_DEPTH:
                _fail()
            value = unary(depth + 1)
            return -value if sign == "-" else value
        return primary(depth)

    def primary(depth: int) -> Decimal:
        nonlocal pos
        skip_spaces()
        if pos < length and expression[pos] == "(":
            pos += 1
            if depth >= MAX_DEPTH:
                _fail()
            value = parse_sum(depth + 1)
            skip_spaces()
            if pos >= length or expression[pos] != ")":
                _fail()
            pos += 1
            return value
        return number()

    try:
        with localcontext() as context:
            context.prec = 28
            skip_spaces()
            result = parse_sum(0)
            skip_spaces()
            if pos != length:
                _fail()
            return _format(result)
    except DecimalException:
        _fail()
