"""Present executed SQL receipts to the writer without confusing filters and results."""
import json
import re
from decimal import Decimal


_IDENTIFIER = r'(?:"(?:[^"]|"")+"|`[^`]+`|\[[^\]]+\]|[A-Za-z_]\w*)'
_RELATIONS = {
    ">": r"(?:greater than|more than|exceeds?|above|over|>)",
    ">=": r"(?:greater than or equal to|at least|>=|≥)",
    "<": r"(?:less than|fewer than|below|under|<)",
    "<=": r"(?:less than or equal to|at most|<=|≤)",
    "=": r"(?:equal to|equals?|is|=)",
    "!=": r"(?:not equal to|does not equal|!=|<>)",
}
_RELATION_TEXT = {">": "greater than", ">=": "at least", "<": "less than",
                  "<=": "at most", "=": "equal to", "!=": "not equal to"}


def _unquote(value):
    if value.startswith('"'):
        return value[1:-1].replace('""', '"')
    return value.strip('`[]')


def numeric_filters(source):
    """Read simple AND-only predicates from an already executed SQL receipt.

    Complex SQL remains visible verbatim to the model, but is not interpreted
    here. Quoted literals/comments are masked so their question marks cannot
    be confused with positional parameter bindings.
    """
    sql = source.get("sql", "")
    masked = re.sub(r"'(?:''|[^'])*'|--[^\n]*|/\*[\s\S]*?\*/", lambda m: " " * len(m[0]), sql)
    where = re.search(r"\bWHERE\b(.*?)(?=\b(?:GROUP\s+BY|ORDER\s+BY|HAVING|LIMIT|UNION)\b|$)", masked, re.I | re.S)
    if not where or re.search(r"\b(?:OR|NOT|SELECT)\b", where[1], re.I):
        return []
    parameters = source.get("parameters") or []
    filters = []
    for match in re.finditer(r"(" + _IDENTIFIER + r")\s*(>=|<=|<>|!=|>|<|=)\s*(\?|[+-]?\d+(?:\.\d+)?)(?![\w.])", where[1]):
        value = match[3]
        if value == "?":
            absolute = where.start(1) + match.start(3)
            # Ignore quoted identifiers when numbering anonymous placeholders.
            prefix = re.sub(_IDENTIFIER, "", masked[:absolute])
            index = prefix.count("?")
            if index >= len(parameters):
                continue
            bound = parameters[index]
            if type(bound) not in {int, float} and not (isinstance(bound, str) and re.fullmatch(r"[+-]?\d+(?:\.\d+)?", bound)):
                continue
            value = str(bound)
        filters.append((_unquote(match[1]), "!=" if match[2] == "<>" else match[2], value))
    return filters


def requested_filters(question, columns):
    """Bind explicit numeric comparisons to nearby real schema column names.

    Recognize both 'stock above 30' and 'more than 30 in stock'. Ambiguous
    column references are left to the model, never guessed from an answer.
    """
    relations = sorted(_RELATIONS, key=lambda op: len(_RELATIONS[op]), reverse=True)
    pattern = "|".join("(?P<r" + str(i) + ">" + _RELATIONS[op] + ")" for i, op in enumerate(relations))
    result = []
    for match in re.finditer(r"(?<!\w)(?:" + pattern + r")\s*([+-]?\d+(?:\.\d+)?)(?!\d|\.\d)", question, re.I):
        operator = next(op for i, op in enumerate(relations) if match.group("r" + str(i)) is not None)
        value = match.groups()[-1]
        names = []
        grammar = {"is", "of", "value", "values", "level", "levels", "currently", "units", "item", "items", "pieces", "available", "in", "with", "a", "an", "the", "has", "have"}
        for column in columns:
            for mention in re.finditer(r"\b" + re.escape(column).replace("_", r"[ _]") + r"\b", question, re.I):
                between = (question[mention.end():match.start()] if mention.end() <= match.start() else
                           question[match.end():mention.start()] if mention.start() >= match.end() else None)
                if between is not None and len(between) <= 35 and set(re.findall(r"\w+", between.lower())) <= grammar:
                    names.append(column)
                    break
        if len(names) == 1:
            result.append((names[0], operator, value))
    return result


def check_requested_filters(question, actual, columns):
    for column, operator, value in requested_filters(question, columns):
        if not any(c == column and op == operator and Decimal(str(v)) == Decimal(value)
                   for c, op, v in actual if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", str(v))):
            return f"Preserve the requested condition exactly: {column} {operator} {value}."
    return None


def writer_source_text(source):
    content = source["content"]
    if source.get("source_type") != "database" or not source.get("sql"):
        return content
    ranked = ranking_column(source.get("sql", ""))
    if ranked:
        fields = dict(part.split(' = ', 1) for part in content.split('; ') if ' = ' in part)
        labels = [key for key in fields if key.casefold() in {'name', 'title', 'label', 'display_name', 'item_name', 'product_name'}]
        if labels and ranked in fields:
            content = '; '.join(key + ' = ' + fields[key] for key in [*labels, ranked])
    filters = numeric_filters(source)
    return ("Database source: " + source.get("filename", "")
            + "\nReturned matching database result (actual values, not filter thresholds):\n" + content
            + "\nExecuted read-only SQL:\n" + source["sql"]
            + "\nBound parameters (query conditions, not the result): " + json.dumps(source.get("parameters") or [])
            + ("\nApplied filters: " + "; ".join(column + " " + _RELATION_TEXT[operator] + " " + value
                                                  for column, operator, value in filters) if filters else ""))


def result_vocabulary(source):
    """Equivalent SQL terms for the lexical check; no values or new facts."""
    words = []
    if re.search(r"\bstock\b", source.get("content", ""), re.I):
        words.extend(["inventory", "quantity", "units", "item"])
    if re.search(r"\bORDER\s+BY\b.*\bDESC\b", source.get("sql", ""), re.I):
        words.extend(["most", "highest", "largest"])
    if re.search(r"\bORDER\s+BY\b.*\bASC\b", source.get("sql", ""), re.I):
        words.extend(["least", "lowest", "smallest"])
    if re.search(r"\bCOUNT\s*\(", source.get("sql", ""), re.I):
        words.extend(["count", "number", "total"])
    for _, operator, _ in numeric_filters(source):
        words.extend({">": ["greater", "above", "over", "more", "exceeds", "exceed"], "<": ["less", "fewer", "below", "under"],
                      ">=": ["least", "greater", "equal"], "<=": ["most", "less", "equal"],
                      "=": ["equal", "equals"], "!=": ["not", "equal", "unequal"]}[operator])
    return " ".join(words)


def check_database_claims(answer, source, normalize_numbers):
    """Authorize numeric filter descriptions while requiring the actual COUNT.

    Returns (valid, permitted_filter_values). Merely finding a threshold in SQL
    never makes that number an acceptable answer to a count question.
    """
    answer = normalize_numbers(answer)
    allowed = set()
    actual = numeric_filters(source)
    # Natural prose often puts the condition before its field: "more than
    # 30 in stock". Validate that form as strictly as "stock greater than 30".
    for column, operator, value in requested_filters(answer, {column for column, _, _ in actual}):
        if not any(c == column and op == operator and Decimal(str(v)) == Decimal(value) for c, op, v in actual):
            return False, set()
        allowed.add(value)
    for column, operator, value in actual:
        column_pattern = re.escape(column).replace("_", r"[ _]")
        # Natural prose can insert "is" or "of" between the column and relation.
        lead = r"\b" + column_pattern + r"\b[`\"']?\s*(?:(?:is|of|values?|levels?)\s+){0,2}"
        for actual_operator, relation in _RELATIONS.items():
            for claim in re.finditer(lead + relation + r"\s*([+-]?\d+(?:\.\d+)?)(?!\d|\.\d)", answer, re.I):
                if actual_operator != operator or Decimal(claim[1]) != Decimal(value):
                    return False, set()
                allowed.add(claim[1])
    if re.match(r"\s*SELECT\s+COUNT\s*\(", source.get("sql", ""), re.I):
        result = re.fullmatch(r"[^=;\n]+\s*=\s*(\d+)\s*", source["content"])
        if result:
            expected = result[1]
            if not re.search(r"(?<!\d)" + re.escape(expected) + r"(?!\d)", answer):
                return False, set()
            for claim in re.finditer(r"\b(?:count|number|total)\s*(?:is|=|:)\s*(\d+)\b", answer, re.I):
                if claim[1] != expected:
                    return False, set()
            table = re.search(r"\bFROM\s+(" + _IDENTIFIER + r")", source["sql"], re.I)
            if table:
                name = _unquote(table[1]).replace("_", " ")
                noun = re.escape(name[:-1] if name.endswith("s") else name) + "s?"
                for claim in re.finditer(r"\b(\d+)\s+(?:matching\s+)?" + noun + r"\b", answer, re.I):
                    if claim[1] != expected:
                        return False, set()
    return True, allowed


def ranking_column(sql):
    match = re.search(r'\bORDER\s+BY\s+(' + _IDENTIFIER + r')', sql, re.I)
    if not match:
        match = re.search(r'\b(?:MAX|MIN)\s*\(\s*(' + _IDENTIFIER + r')', sql, re.I)
    return _unquote(match[1]) if match else None


def check_ranking_answer(answer, sources):
    """A ranked-row answer must identify a returned label and its value."""
    answer = answer.casefold()
    for source in sources:
        column = ranking_column(source.get('sql', ''))
        if not column:
            continue
        fields = dict(part.split(' = ', 1) for part in source['content'].split('; ') if ' = ' in part)
        if column not in fields or not re.search(r'(?<!\d)' + re.escape(fields[column]) + r'(?!\d)', answer):
            continue
        labels = [value for key, value in fields.items() if key.casefold() in {'name', 'title', 'label', 'display_name', 'item_name', 'product_name'}]
        if not labels:
            labels = [value for key, value in fields.items() if key != column and not re.fullmatch(r'[+-]?\d+(?:\.\d+)?|None', value)]
        if any(label.casefold() in answer for label in labels):
            return True
    return False
