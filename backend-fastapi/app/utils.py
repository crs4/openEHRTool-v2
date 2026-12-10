import base64
from app.backend_redis.myredis import get_redis_status
from datetime import datetime
import asyncio
from fastapi import HTTPException, Request
import json
from json_tools import diff
from lxml import etree
from typing import Any, Callable
import re
from app.xdiff import xdiff
import collections.abc
import copy


def getauth(username, password):
    message = username + ":" + password
    message_bytes = message.encode("utf-8")
    base64_bytes = base64.b64encode(message_bytes)
    base64_message = base64_bytes.decode("ascii")
    auth = "Basic " + base64_message
    return auth


def setEHRbasepaths(input_url):
    """set base paths for EHRBase"""
    # tolerate a missing trailing slash in the login URL
    if not input_url.endswith("/"):
        input_url += "/"
    url_base = input_url + "rest/openehr/v1/"
    url_base_ecis = input_url + "rest/ecis/v1/"
    url_base_admin = input_url + "rest/admin/"
    url_base_management = input_url + "management/"
    url_base_status = input_url + "rest/status"
    # Item Tag experimental API, served when the server runs with
    # ehrbase.rest.experimental.tags.enabled=true
    url_base_tags = input_url + "rest/experimental/tags/"
    return (
        url_base,
        url_base_ecis,
        url_base_admin,
        url_base_management,
        url_base_status,
        url_base_tags,
    )


def get_url_base_tags(session) -> str:
    """Base of the EHRbase experimental Item Tag API for this session.

    Sessions stored before the key existed derive it from the openEHR base,
    so tag calls keep working without forcing a new login.
    """
    tags_base = session.get("url_base_tags")
    if tags_base:
        return tags_base
    return session["url_base"].replace("rest/openehr/v1/", "rest/experimental/tags/")


def setFerroEHRpaths(input_url):
    """set base paths for FerroEHR

    FerroEHR serves the openEHR API under ``rest/openehr/v1`` (same convention
    the login URL already follows for EHRbase), its own extensions under
    ``rest/extensions/v1`` and its admin operations inside those two groups.
    There is no ECIS endpoint, so ``url_base_ecis`` stays empty; the
    ``url_base_management`` slot carries the extensions admin base (template,
    query and party deletes live there) and ``url_base_ext`` the extensions
    root itself.
    """
    if not input_url.endswith("/"):
        input_url += "/"
    url_base = input_url + "rest/openehr/v1/"
    url_base_ecis = ""
    url_base_admin = url_base + "admin/"
    url_base_ext = input_url + "rest/extensions/v1/"
    url_base_management = url_base_ext + "admin/"
    url_base_status = input_url + "rest/status"
    return (
        url_base,
        url_base_ecis,
        url_base_admin,
        url_base_management,
        url_base_status,
        url_base_ext,
    )


def is_ferroehr(session) -> bool:
    """True when the session was created against a FerroEHR server."""
    return (session or {}).get("platform", "ehrbase") == "ferroehr"


def select_backend(session, fn_ehrbase, fn_ferroehr):
    """Pick the backend function matching the session platform.

    The two functions are passed by reference from the route module, so the
    module-level names stay patchable by the tests.
    """
    return fn_ferroehr if is_ferroehr(session) else fn_ehrbase


def template_ids(payload) -> set:
    """The template ids of a template-list response.

    EHRbase lists ``[{"template_id": ..., "concept": ...}]``, FerroEHR spells
    the same key ``templateId``: both are read, so a check never reports a
    stored template as missing because of a spelling. A response that wraps
    the list in an object is unwrapped, and a list of plain ids is accepted.
    """
    if isinstance(payload, dict):
        payload = payload.get("templates") or payload.get("template") or []
    ids = set()
    for item in payload or []:
        if isinstance(item, dict):
            for key in ("template_id", "templateId", "template-id"):
                value = item.get(key)
                if value:
                    ids.add(value)
                    break
        elif isinstance(item, str):
            ids.add(item)
    return ids


def insertlogline(redis_client, line):
    if get_redis_status(redis_client) == "ok":
        now = datetime.now()
        timestamp = now.strftime("%Y/%m/%d-%H:%M:%S-")
        mykey = "log"
        try:
            redis_client.rpush(mykey, timestamp + line)
        except Exception as e:
            return "error:", e
    else:
        return "error: redis not initialized"


def check_event_loop_status():
    loop = asyncio.get_event_loop()
    if loop.is_running():
        print("ok")
    else:
        print("Event loop is not running.")


def get_logger(request: Request):
    return request.app.state.logger


class EHRBaseVersion(HTTPException):
    def __init__(self, message="Error in parsing ehrbase version", code=400):
        super().__init__(status_code=code, detail=message)


def compareEhrbaseVersions(runningversion, specificversion):
    if runningversion == "latest":
        return 1
    if not runningversion or not str(runningversion)[-1:].isdigit():
        raise EHRBaseVersion(message="Error in parsing ehrbase version")
    try:
        rv = [int(part) for part in str(runningversion).split(".")]
        sv = [int(part) for part in str(specificversion).split(".")]
    except (TypeError, ValueError):
        raise EHRBaseVersion(message="Error in parsing ehrbase version") from None
    # pad the shorter list with zeros: "2.5.0.1" must NOT compare equal to "2.5.0"
    length = max(len(rv), len(sv))
    rv += [0] * (length - len(rv))
    sv += [0] * (length - len(sv))
    for r, s in zip(rv, sv):
        if r > s:
            return 1
        elif r < s:
            return 0
    return 0


def composition_check(composition, composition_get, format):
    comparison_results = compare_compositions(composition, composition_get, format)
    ndiff = analyze_comparison(comparison_results, format)
    if ndiff > 0:
        return comparison_results
    else:
        return None


def compare_compositions(composition, composition_get, format):
    if format == "xml":
        return compare_xmls(composition, composition_get)
    else:  # json,structured,flat
        return compare_jsons(composition, composition_get)


def compare_xmls(firstxml, secondxml):
    origcompositiontree = etree.fromstring(firstxml)
    retrievedcompositiontree = etree.fromstring(secondxml)
    xml_parser = etree.XMLParser(
        remove_blank_text=True, remove_comments=False, remove_pis=False
    )
    firststring = etree.tostring(origcompositiontree)
    secondstring = etree.tostring(retrievedcompositiontree)
    firstxml = etree.fromstring(firststring, xml_parser)
    secondxml = etree.fromstring(secondstring, xml_parser)
    difference = xdiff(firstxml, secondxml)
    return difference


def compare_jsons(firstjson, secondjson):
    origcomposition = json.loads(firstjson)
    retrievedcomposition = json.loads(secondjson)
    origchanged = change_naming(origcomposition)
    retrchanged = change_naming(retrievedcomposition)
    one = flatten(origchanged)
    two = flatten(retrchanged)
    return json.dumps((diff(one, two)), indent=4)


def change_naming(myjson: json) -> json:
    """change naming convention on the json"""
    return change_dict_naming_convention(myjson, convertcase)


def flatten(d: dict, parent_key: str = "", sep: str = "_") -> dict:
    items = []
    for k, v in d.items():
        new_key = parent_key + sep + k if parent_key else k
        if isinstance(v, collections.abc.MutableMapping):
            items.extend(flatten(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)


def change_dict_naming_convention(
    d: Any, convert_function: Callable[[str], str]
) -> dict:
    """
    Convert a nested dictionary from one convention to another.
    Args:
        d (dict): dictionary (nested or not) to be converted.
        convert_function (func): function that takes the string in one convention and returns it in the other one.
    Returns:
            Dictionary with the new keys.
    """
    if not isinstance(d, dict):
        return d
    new = {}
    for k, v in d.items():
        new_v = v
        if isinstance(v, dict):
            new_v = change_dict_naming_convention(v, convert_function)
        elif isinstance(v, list):
            new_v = list()
            for x in v:
                new_v.append(change_dict_naming_convention(x, convert_function))
        new[convert_function(k)] = new_v
    return new


def convertcase(name: str) -> str:
    s1 = re.sub("(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub("([a-z0-9])([A-Z])", r"\1_\2", s1).lower()


def analyze_comparison(comparison_results, format):
    if format == "xml":
        return analyze_comparison_xml(comparison_results)
    else:
        return analyze_comparison_json(comparison_results)


def analyze_comparison_xml(comparison_results):
    ndifferences = 0
    for l in comparison_results:
        if not l or "hunk" not in l[0]:
            continue
        if len(l) < 3:
            continue
        if "<uid" in l[1]:  # uid
            continue
        if "<value>" in l[1]:
            text1 = l[1].split("<value>")[1].split("</value>")[0]
            if text1.startswith("P"):
                text2 = l[2].split("<value>")[1].split("</value>")[0]
                if convert_duration_to_days(text1) == convert_duration_to_days(
                    text2
                ):
                    continue
            ndifferences += 1
    return ndifferences


def analyze_comparison_json(comparison_results: list) -> int:
    ndifferences = 0
    for l in comparison_results:
        if "add" in l:
            if "_uid" in l["add"]:  # ignore if it is _uid
                continue
            else:
                ndifferences += 1
                print(f"difference add:{l['add']} value={l['value']}")
        elif "remove" in l:
            ndifferences += 1
            print(f"difference remove:{l['remove']} value={l['value']}")
        elif "replace" in l:
            if l["value"].endswith("Z") and l["value"][:3].isnumeric():
                if l["value"][:18] == l["prev"][:18]:
                    continue
                ndifferences += 1
                print(
                    f"difference replace:{l['replace']} value={l['value']} prev={l['prev']}"
                )
            elif l["value"].startswith("P") and l["prev"].startswith("P"):
                daysvalue = duration_to_days(l["value"])
                daysprev = duration_to_days(l["prev"])
                if daysvalue is not None and daysvalue == daysprev:
                    continue
                ndifferences += 1
                print(
                    f"difference replace:{l['replace']} value={l['value']} prev={l['prev']}"
                )
            else:
                ndifferences += 1
                print(
                    f"difference replace:{l['replace']} value={l['value']} prev={l['prev']}"
                )
    return ndifferences


def duration_to_days(duration_string):
    """Converte una durata ISO 8601 semplificata in giorni.

    Supporta solo giorni (D), settimane (W) e anni (Y). Per valori non
    supportati (mesi, ore, formato libero) restituisce None, così i chiamanti
    possono trattarli come non confrontabili.
    """
    if not isinstance(duration_string, str) or len(duration_string) < 3:
        return None
    if not duration_string.startswith("P"):
        return None
    if duration_string[-1] not in ("D", "W", "Y"):
        return None
    body = duration_string[1:-1]
    if not body.isdigit():
        return None
    return convert_duration_to_days(duration_string)


def convert_duration_to_days(duration_string):
    argument = duration_string[-1]
    duration = int(duration_string[1:-1])
    if argument == "D":
        return duration
    elif argument == "W":
        return 7 * duration
    elif argument == "Y":
        return 365 * duration
    else:
        return -1


def get_exception_status_code(exception, default: int = 500) -> int:
    """Restituisce lo status code di un'eccezione, con fallback per quelle generiche."""
    status_code = getattr(exception, "status_code", None)
    if isinstance(status_code, int):
        return status_code
    return default


def _log_line_segment(line, index=2):
    """Colon-separated segment of a log line, "" when the line is malformed
    (a malformed line must not crash the whole log endpoint)."""
    parts = line.split(":")
    if len(parts) <= index:
        return ""
    return parts[index]


def filter_methods(dvalues, methodType):
    if methodType == "All":
        return dvalues
    else:
        results = []
        dvaluesuntilcolon = [_log_line_segment(d) for d in dvalues]
        for i, d in enumerate(dvaluesuntilcolon):
            if methodType in d:
                results.append(dvalues[i])
        return results


def filter_type(dvalues, onwhat):
    if onwhat == "All":
        return dvalues
    else:
        results = []
        onwhat = onwhat.lower()
        dvaluesuntilcolon = [_log_line_segment(d) for d in dvalues]
        for i, d in enumerate(dvaluesuntilcolon):
            if onwhat in d.lower():
                results.append(dvalues[i])
        return results


def filter_outcome(dvalues, outcome):
    outcome_normalized = outcome.strip().lower()
    if outcome_normalized == "all":
        return dvalues
    if outcome_normalized not in ("success", "failure"):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid outcome {outcome!r}: allowed values are All, Success, Failure",
        )
    success = []
    failure = []
    dvaluesuntilcolon = [_log_line_segment(d) for d in dvalues]
    for i, d in enumerate(dvaluesuntilcolon):
        if "template" in d:
            if "could not" in dvalues[i]:
                failure.append(dvalues[i])
            else:
                success.append(dvalues[i])
        elif "query" in d:
            if "could not" in dvalues[i] or "unsuccessfully" in dvalues[i]:
                failure.append(dvalues[i])
            else:
                success.append(dvalues[i])
        elif "composition" in d:
            if "could not" in dvalues[i]:
                failure.append(dvalues[i])
            else:
                success.append(dvalues[i])
        elif "ehrstatus" in d:
            if "could not" in dvalues[i]:
                failure.append(dvalues[i])
            else:
                success.append(dvalues[i])
        elif "directory" in d:
            if "could not" in dvalues[i]:
                failure.append(dvalues[i])
            else:
                success.append(dvalues[i])
        elif "EHR" in d:
            if "could not" in dvalues[i]:
                failure.append(dvalues[i])
            else:
                success.append(dvalues[i])
        elif "contribution" in d:
            if "could not" in dvalues[i]:
                failure.append(dvalues[i])
            else:
                success.append(dvalues[i])
        elif "form" in d:
            if "could not" in dvalues[i]:
                failure.append(dvalues[i])
            else:
                success.append(dvalues[i])
        elif "logged in" in d:
            if "Unsuccessfully" in dvalues[i]:
                failure.append(dvalues[i])
            else:
                success.append(dvalues[i])

    if outcome_normalized == "success":
        return success
    return failure


def filter_order(dvalues, order):
    time_format = "%Y/%m/%d-%H:%M:%S"
    order_normalized = order.strip().lower()
    if order_normalized == "oldest":  # oldest first = ascending
        return sorted(dvalues, key=lambda x: datetime.strptime(x[:19], time_format))
    elif order_normalized == "newest":  # newest first = descending
        return sorted(
            dvalues, key=lambda x: datetime.strptime(x[:19], time_format), reverse=True
        )
    raise HTTPException(
        status_code=400,
        detail=f"Invalid order {order!r}: allowed values are oldest, newest",
    )


def is_input_safe(user_input):
    # List of dangerous keywords/patterns (case insensitive)
    dangerous_pattern = re.compile(
        r"(os\.)|(sys\.)|(open\s*\()|(exec\s*\()|(eval\s*\()|(__import__)",
        re.IGNORECASE,
    )
    # Reject if double underscore (__)
    if "__" in user_input:
        return False
    if dangerous_pattern.search(user_input):
        return False
    return True


def findexprandtokens(custom_search):
    line = custom_search.strip()
    python_expr = (
        line.replace("AND", "and")
        .replace("OR", "or")
        .replace("NOT", "not")
        .replace("and", " and ")
        .replace("or", " or ")
        .replace("not", " not ")
    )
    line = re.sub(r"\s+", " ", line)
    tokens = set(
        line.replace("(", "")
        .replace(")", "")
        .replace(" and ", " ")
        .replace(" or ", " ")
        .replace(" not ", " ")
        .replace(" AND ", " ")
        .replace(" OR ", " ")
        .replace(" NOT ", " ")
        .split()
    )
    return python_expr, tokens


# -- custom search: safe parser (no eval of user input) --------------------

SEARCH_OPERATORS = ("and", "or", "not")


def _tokenize_search_expression(expression):
    tokens = []
    current = ""
    for char in expression:
        if char in "()":
            if current:
                tokens.append(current)
                current = ""
            tokens.append(char)
        elif char.isspace():
            if current:
                tokens.append(current)
                current = ""
        else:
            current += char
    if current:
        tokens.append(current)
    return tokens


def _parse_search_or(tokens, pos):
    node, pos = _parse_search_and(tokens, pos)
    while pos < len(tokens) and tokens[pos].lower() == "or":
        right, pos = _parse_search_and(tokens, pos + 1)
        node = ("or", node, right)
    return node, pos


def _parse_search_and(tokens, pos):
    node, pos = _parse_search_not(tokens, pos)
    while pos < len(tokens) and tokens[pos].lower() == "and":
        right, pos = _parse_search_not(tokens, pos + 1)
        node = ("and", node, right)
    return node, pos


def _parse_search_not(tokens, pos):
    if pos < len(tokens) and tokens[pos].lower() == "not":
        node, pos = _parse_search_not(tokens, pos + 1)
        return ("not", node), pos
    if pos >= len(tokens):
        raise ValueError("unexpected end of search expression")
    if tokens[pos] == "(":
        node, pos = _parse_search_or(tokens, pos + 1)
        if pos >= len(tokens) or tokens[pos] != ")":
            raise ValueError("missing closing parenthesis in search expression")
        return node, pos + 1
    term = tokens[pos]
    if term.lower() in SEARCH_OPERATORS or term in "()":
        raise ValueError(f"unexpected token {term!r} in search expression")
    return ("term", term), pos + 1


def parse_search_expression(custom_search):
    """Parse a custom search into a small AST (no eval involved).

    Grammar: or := and ('or' and)* ; and := not ('and' not)* ;
    not := 'not' not | '(' or ')' | term.
    """
    tokens = _tokenize_search_expression(custom_search)
    if not tokens:
        raise ValueError("empty search expression")
    node, pos = _parse_search_or(tokens, 0)
    if pos != len(tokens):
        raise ValueError("unbalanced search expression")
    return node


def _search_terms(node):
    if node[0] == "term":
        return {node[1]}
    if node[0] == "not":
        return _search_terms(node[1])
    return _search_terms(node[1]) | _search_terms(node[2])


def evaluate_custom_search(node, test_string):
    """Evaluate a parsed search AST against a log line."""
    kind = node[0]
    if kind == "not":
        return not evaluate_custom_search(node[1], test_string)
    if kind == "and":
        return evaluate_custom_search(node[1], test_string) and evaluate_custom_search(
            node[2], test_string
        )
    if kind == "or":
        return evaluate_custom_search(node[1], test_string) or evaluate_custom_search(
            node[2], test_string
        )
    term = node[1]
    words = [word for word in test_string.split() if word.lower() not in SEARCH_OPERATORS]
    if "*" in term:
        if term.startswith("*") and term.endswith("*") and len(term) > 2:
            return any(term[1:-1] in word for word in words)
        if term.startswith("*"):
            return any(word.endswith(term[1:]) for word in words)
        if term.endswith("*"):
            return any(word.startswith(term[:-1]) for word in words)
        return False
    return term in words


def filter_customsearch(dvalues, customsearch):
    if not customsearch:
        return dvalues
    try:
        ast = parse_search_expression(customsearch)
    except ValueError as e:
        raise HTTPException(
            status_code=400, detail=f"Invalid search expression: {e}"
        ) from e
    return [d for d in dvalues if evaluate_custom_search(ast, d)]
