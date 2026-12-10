"""Forms: one field per template element, generated from the WebTemplate.

A form is the tool's own document, stored on disk under ``forms/`` (one file
per template). It holds the field tree generated from the template's
WebTemplate, the values the user typed, and enough of the template identity
to rebuild the flat composition the server expects.

Everything in this module is platform-neutral on purpose: the same file serves
an EHRbase session and a FerroEHR session. What makes that possible is that
both servers speak the same flat (simplified) representation, which is what a
form is posted as. Both were probed with the same payload — FerroEHR 5.7 and
EHRbase 2.38.0, template ``vcf_report``:

* the context is written under ``ctx/`` (``ctx/composer_name``, ``ctx/time``,
  ``ctx/setting``, ``ctx/language``, ``ctx/territory``); the tree-path
  spelling is refused by both, EHRbase with "Exception NullPointerException
  invoking invariant Territory_valid", FerroEHR with a DV_DATE_TIME failure;
* a repeatable node carries a zero-based occurrence index in its key
  (``laboratory_test_result:0/any_event:0/test_name``), and a repeatable
  element needs one too (``overall_test_status:0|code``);
* ``DV_DURATION`` has no per-component suffix: the whole duration is one
  ISO 8601 string at the node path;
* a code phrase takes a ``|code`` or a free text ``|other``, never both.

Why the WebTemplate and not the flat example: the WebTemplate carries the
labels, the value types, the candidate lists (``CODED_TEXT`` inputs with a
``list``) and the cardinality, which is what makes a usable form. The flat
example only shows a subset of the keys with made-up values, and it is emitted
with tree-path keys, which is not what the servers accept as input.

What is platform-specific is only where the WebTemplate is fetched from, so
that part lives in ``app/backend_ehrbase/form`` and
``app/backend_ferroehr/form``.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone

from fastapi import HTTPException

# The composition context is written under ``ctx/``, not under the tree id:
# both servers reject most of the tree-path spellings (``prescription/context/
# start_time`` fails the DV_DATE_TIME invariant, ``context/setting|code`` is
# read as a code of a code phrase). The keys are the ones the ITS-REST
# "Simplified Formats" grammar names, and the ones both servers accept.
CONTEXT_ALIASES = {
    "composer|name": "ctx/composer_name",
    "composer|id": "ctx/composer_id",
    "composer|id_scheme": "ctx/id_scheme",
    "composer|id_namespace": "ctx/id_namespace",
    "context/start_time": "ctx/time",
    "context/setting|code": "ctx/setting",
}

# No ctx key carries them and the tree-path spelling is refused: the server
# fills the terminology of a CODE_PHRASE itself.
CONTEXT_SKIPS = frozenset({"context/setting|value", "context/setting|terminology"})

# Readable labels for the aliased context fields: the WebTemplate names them
# after the archetype element, which reads badly in a form header.
CONTEXT_LABELS = {
    "ctx/composer_name": "Composer name",
    "ctx/composer_id": "Composer id",
    "ctx/id_scheme": "Composer id scheme",
    "ctx/id_namespace": "Composer id namespace",
    "ctx/time": "Composition start time",
    "ctx/setting": "Setting (code)",
    "ctx/language": "Language",
    "ctx/territory": "Territory",
}

# The WebTemplate declares no inputs for the composition language and
# territory (they are CODE_PHRASE nodes), yet the flat payload needs both,
# so the form always offers them.
CONTEXT_ALWAYS = (
    {"id": "language", "type": "TEXT", "default_from": "defaultLanguage"},
    {"id": "territory", "type": "TEXT"},
)

# ``DV_DURATION`` has no per-component suffix in the flat format: writing
# ``.../duration_value|day`` is refused with "unknown attribute suffix
# |day for DV_DURATION". The whole duration is one ISO 8601 string at the
# node path, so the form offers one field instead of seven.
DURATION_SUFFIXES = frozenset(
    {"year", "month", "week", "day", "hour", "minute", "second"}
)
DURATION_HINT = "ISO 8601 duration, e.g. P1Y2M3DT4H5M6S"

# A code phrase takes either a code from its list or a free-text "other"
# value: sending both is refused with "|other is mutually exclusive with
# |code/|value/|terminology", so the field says so before the POST.
OTHER_SUFFIX = "other"
OTHER_HINT = "free text, used instead of the code: the two cannot be sent together"

# A form file is named after its template, so the id doubles as a filename:
# only the characters template ids actually use are allowed, and never a
# path separator or a leading dot.
TEMPLATE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$")


def forms_directory() -> str:
    """Folder holding one JSON file per saved form."""
    override = os.environ.get("OPENEHRTOOL_FORMS_DIR")
    if override:
        return override
    # the ``forms`` folder next to backend-fastapi: this file lives in
    # backend-fastapi/app, so two levels up is the repository root.
    here = os.path.dirname(os.path.abspath(__file__))
    for _ in range(2):
        here = os.path.dirname(here)
    return os.path.join(here, "forms")


def check_template_id(template_id: str) -> str:
    """Reject anything that would escape the forms folder as a filename."""
    if not template_id or not TEMPLATE_ID_PATTERN.match(template_id) or ".." in template_id:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid template id: {template_id!r}. A form is stored as "
            "<template_id>.json, so only letters, digits, '.', '-' and '_' "
            "are allowed",
        )
    return template_id


def form_path(template_id: str) -> str:
    return os.path.join(forms_directory(), check_template_id(template_id) + ".json")


def _is_repeatable(node: dict) -> bool:
    """True when the node can occur more than once (``max`` -1 or > 1)."""
    maximum = node.get("max", 1)
    return maximum == -1 or maximum > 1


def _node_name(node: dict) -> str:
    return node.get("localizedName") or node.get("name") or node.get("id") or ""


def _relative_path(path: str, root_id: str) -> str:
    """Path of a node seen from the composition root, used for the aliases."""
    if path == root_id:
        return ""
    return path[len(root_id) + 1:]


def _is_duration(node: dict, inputs: list) -> bool:
    if node.get("rmType") != "DV_DURATION" or not inputs:
        return False
    return all(inp.get("suffix") in DURATION_SUFFIXES for inp in inputs)


def _field(node: dict, path: str, inp: dict, root_id: str) -> dict | None:
    """One enterable input as a form field, or None when it must be skipped."""
    suffix = inp.get("suffix")
    relative = _relative_path(path, root_id)
    alias_key = f"{relative}|{suffix}" if suffix else relative
    if alias_key in CONTEXT_SKIPS:
        return None
    if alias_key in CONTEXT_ALIASES:
        key = CONTEXT_ALIASES[alias_key]
    else:
        key = f"{path}|{suffix}" if suffix else path
    name = _node_name(node)
    if key in CONTEXT_LABELS:
        name = CONTEXT_LABELS[key]
    elif suffix:
        name = f"{name} ({suffix})"
    return {
        "key": key,
        # a ctx field sits outside the tree: no occurrence index is ever
        # inserted in its key
        "ctx": key.startswith("ctx/"),
        "id": node.get("id"),
        "suffix": suffix,
        "name": name,
        "type": inp.get("type") or "TEXT",
        "options": inp.get("list") or None,
        "validation": inp.get("validation") or None,
        "min": node.get("min", 0),
        "max": node.get("max", 1),
        "required": node.get("min", 0) >= 1,
        "hint": OTHER_HINT if suffix == OTHER_SUFFIX else None,
    }


def _build_node(node: dict, path: str, root_id: str) -> dict:
    inputs = node.get("inputs") or []
    spec = {
        "id": node.get("id"),
        "name": _node_name(node),
        "rm_type": node.get("rmType"),
        "node_id": node.get("nodeId"),
        "min": node.get("min", 0),
        "max": node.get("max", 1),
        "path": path,
        "repeatable": _is_repeatable(node),
        "fields": [],
        "children": [],
    }
    if _is_duration(node, inputs):
        spec["fields"].append(
            {
                "key": path,
                "ctx": False,
                "id": node.get("id"),
                "suffix": None,
                "name": _node_name(node),
                "type": "TEXT",
                "options": None,
                "validation": None,
                "min": node.get("min", 0),
                "max": node.get("max", 1),
                "required": node.get("min", 0) >= 1,
                "hint": DURATION_HINT,
            }
        )
    else:
        for inp in inputs:
            field = _field(node, path, inp, root_id)
            if field is not None:
                spec["fields"].append(field)
    for child in node.get("children") or []:
        child_id = child.get("id")
        if not child_id:
            continue
        child_spec = _build_node(child, f"{path}/{child_id}", root_id)
        # a node with nothing to enter (the CODE_PHRASE language and
        # territory, an entry's subject) would only add an empty heading
        if child_spec["fields"] or child_spec["children"]:
            spec["children"].append(child_spec)
    return spec


def build_form_spec(webtemplate: dict) -> dict:
    """Field tree for a WebTemplate, with the flat key of every field.

    EHRbase and FerroEHR both answer ``Accept: application/openehr.wt+json``
    with the same WebTemplate shape (``tree``, ``templateId``, ``version``,
    ``defaultLanguage``, and per node ``id``, ``rmType``, ``min``, ``max``,
    ``localizedName`` and ``inputs``), so one builder covers both.
    """
    tree = webtemplate.get("tree") or {}
    root_id = tree.get("id")
    if not root_id:
        raise HTTPException(
            status_code=400,
            detail="The WebTemplate has no tree: unable to build a form",
        )
    spec = _build_node(tree, root_id, root_id)
    # the composition language and territory have no inputs in the
    # WebTemplate but the flat payload cannot be converted without them
    for always in CONTEXT_ALWAYS:
        key = f"ctx/{always['id']}"
        spec["fields"].append(
            {
                "key": key,
                "ctx": True,
                "id": always["id"],
                "suffix": None,
                "name": CONTEXT_LABELS[key],
                "type": always["type"],
                "options": None,
                "validation": None,
                "min": 1,
                "max": 1,
                "required": True,
                "hint": None,
                "default": webtemplate.get(always["default_from"])
                if always.get("default_from")
                else None,
            }
        )
    return spec


def form_field_keys(root: dict) -> set:
    """Every field key a form can write, without occurrence indices."""
    keys = set()
    stack = [root]
    while stack:
        node = stack.pop()
        for field in node.get("fields", []):
            keys.add(field["key"])
        stack.extend(node.get("children", []))
    return keys


def form_defaults(root: dict) -> dict:
    """Starting values for a freshly generated form."""
    values = {}
    stack = [root]
    while stack:
        node = stack.pop()
        for field in node.get("fields", []):
            if field.get("default"):
                values[field["key"]] = field["default"]
        stack.extend(node.get("children", []))
    return values


def keep_surviving_values(old_values: dict, root: dict) -> dict:
    """Values that still exist after a form is regenerated.

    Occurrence indices are dropped before the comparison: a value typed in
    ``medication_order:1`` survives as long as the element is still
    repeatable in the new template version.
    """
    keys = form_field_keys(root)
    surviving = {}
    for key, value in (old_values or {}).items():
        base = re.sub(r":\d+", "", key)
        if base in keys:
            surviving[key] = value
    return surviving


def save_form(form: dict) -> str:
    template_id = check_template_id(form.get("template_id", ""))
    directory = forms_directory()
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, template_id + ".json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(form, handle, indent=1)
    return path


def load_form(template_id: str) -> dict:
    check_template_id(template_id)
    path = form_path(template_id)
    if not os.path.exists(path):
        raise HTTPException(
            status_code=400,
            detail=f"No form saved for template {template_id}: create it first",
        )
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"The saved form for template {template_id} is not valid JSON: {exc}",
        ) from exc


def list_forms() -> list:
    """One row per saved form, newest first is left to the caller's sorting."""
    directory = forms_directory()
    if not os.path.isdir(directory):
        return []
    forms = []
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".json"):
            continue
        template_id = name[: -len(".json")]
        if not TEMPLATE_ID_PATTERN.match(template_id):
            continue
        try:
            with open(os.path.join(directory, name), encoding="utf-8") as handle:
                document = json.load(handle)
        except (OSError, json.JSONDecodeError):
            # a broken file must not hide the other forms: it is reported
            # as such instead of ending the listing
            forms.append({"template_id": template_id, "status": "unreadable"})
            continue
        forms.append(
            {
                # the file name is the id the action routes take, so it is the
                # id the page must offer: an id read out of the document could
                # name another file
                "template_id": template_id,
                "template_version": document.get("template_version"),
                "updated_at": document.get("updated_at"),
                "fields": len(form_field_keys(document.get("root") or {})),
            }
        )
    return forms


def delete_form(template_id: str) -> None:
    check_template_id(template_id)
    path = form_path(template_id)
    if not os.path.exists(path):
        raise HTTPException(
            status_code=400,
            detail=f"No form saved for template {template_id}: nothing to delete",
        )
    os.remove(path)


def stamp_form(form: dict) -> dict:
    """Set the generation and update timestamps of a freshly built form."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    form.setdefault("generated_at", now)
    form["updated_at"] = now
    return form


def form_document(template_id: str, webtemplate: dict) -> dict:
    """The form document for a WebTemplate, ready to be saved.

    Only ADL 1.4 templates have a WebTemplate: neither platform serves
    ``application/openehr.wt+json`` for an ADL 2 template, so an ADL 2
    template has no labels, types or candidate lists to build a form from.
    """
    if not isinstance(webtemplate, dict) or not webtemplate.get("tree"):
        raise HTTPException(
            status_code=400,
            detail=f"No WebTemplate returned for template {template_id}",
        )
    root = build_form_spec(webtemplate)
    form = {
        "template_id": template_id,
        "template_version": webtemplate.get("version"),
        "root": root,
        "values": form_defaults(root),
    }
    return stamp_form(form)
