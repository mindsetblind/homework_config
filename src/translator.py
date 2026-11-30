"""Parse the configuration language and translate its values to XML."""

from decimal import Decimal
from enum import Enum, auto
from xml.etree import ElementTree as ET

from lark import Lark, Transformer, UnexpectedInput, v_args
from lark.exceptions import UnexpectedToken, VisitError


PARSER = Lark.open(
    "config.lark",
    rel_to=__file__,
    parser="lalr",
    propagate_positions=True,
)
UNARY_ARITY = 1
BINARY_ARITY = 2


class ConfigError(ValueError):
    """Configuration syntax or evaluation error with a source position."""

    def __init__(self, line, column, message):
        super().__init__(f"Строка {line}, столбец {column}: {message}")


class Operator(Enum):
    """Postfix operations supported by the configuration language."""

    ADD = auto()
    LENGTH = auto()


def apply_operator(operator, stack, position):
    """Replace the required operands with one result on the postfix stack."""
    if operator is Operator.ADD:
        if len(stack) < BINARY_ARITY:
            raise ConfigError(*position, "операция + требует два операнда")
        right = stack.pop()
        left = stack.pop()
        if not isinstance(left, int) or not isinstance(right, int):
            raise ConfigError(*position, "операция + требует два числа")
        stack.append(left + right)
        return

    if len(stack) < UNARY_ARITY:
        raise ConfigError(*position, "операция len() требует операнд")
    value = stack.pop()
    if not isinstance(value, list):
        raise ConfigError(*position, "операция len() требует массив")
    stack.append(len(value))


class Evaluator(Transformer):
    """Evaluate declarations and values in document order."""

    def __init__(self):
        super().__init__()
        self.constants = {}

    def start(self, values):
        """Return the document values after processing all declarations."""
        return [value for value in values if value is not None]

    def number(self, children):
        """Convert a positive decimal literal to an exact integer."""
        return int(Decimal(children[0]))

    def array(self, values):
        """Collect the evaluated elements of an array in input order."""
        return values

    @v_args(inline=True)
    def declaration(self, name, value):
        """Bind a value to a new constant for subsequent expressions."""
        if name in self.constants:
            message = f"константа {name!s} уже объявлена"
            raise ConfigError(name.line, name.column, message)
        self.constants[name] = value

    @v_args(inline=True)
    def reference(self, name):
        """Resolve an earlier constant declaration or report an error."""
        if name not in self.constants:
            message = f"константа {name!s} не объявлена"
            raise ConfigError(name.line, name.column, message)
        return self.constants[name]

    def add_operator(self, children):
        """Return the addition operator for postfix evaluation."""
        return Operator.ADD

    def length_operator(self, children):
        """Return the array length operator for postfix evaluation."""
        return Operator.LENGTH

    @v_args(meta=True)
    def expression(self, meta, instructions):
        """Evaluate a postfix expression and require exactly one result."""
        stack = []
        position = (meta.line, meta.column)
        for instruction in instructions:
            if isinstance(instruction, Operator):
                apply_operator(instruction, stack, position)
            else:
                stack.append(instruction)
        if len(stack) != UNARY_ARITY:
            message = "выражение должно вернуть одно значение"
            raise ConfigError(*position, message)
        return stack.pop()


def evaluate(source):
    """Parse the source and return its evaluated top-level values."""
    try:
        tree = PARSER.parse(source)
        return Evaluator().transform(tree)
    except UnexpectedInput as error:
        message = "синтаксическая ошибка"
        if isinstance(error, UnexpectedToken) and error.token.type == "$END":
            message += ": неожиданный конец ввода"
        raise ConfigError(error.line, error.column, message) from None
    except VisitError as error:
        if isinstance(error.orig_exc, ConfigError):
            raise error.orig_exc from None
        raise


def append_value(parent, value):
    """Add a number or a recursively nested array to an XML element."""
    if isinstance(value, list):
        array = ET.SubElement(parent, "array")
        for item in value:
            append_value(array, item)
    else:
        number = ET.SubElement(parent, "number")
        number.text = str(Decimal(value))


def translate(source):
    """Return an XML tree with the evaluated configuration."""
    root = ET.Element("config")
    for value in evaluate(source):
        append_value(root, value)
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    return tree
