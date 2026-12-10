#!/usr/bin/env python3
"""Build openehr-terminology-3.0.json from the openEHR terminology release XML.

The release file lists every openEHR common codeset under the name the
terminology itself uses (``composition_category``, ``setting``, ...). A form
needs the other half of the name: the property of the composition that the
codeset fills in (``category``, ``setting``, ...). This script joins the two
and writes one JSON file that holds the table and the codes behind it, so the
form editor can offer a dropdown wherever a composition property is answered
by a common codeset.

Run it again whenever a new release XML arrives:

    python3 terminology/build_terminology_table.py <release.xml>

The table is written to ``frontend-vue/terminology/``, where the form editor
reads it from: the frontend builds its Docker image from its own folder, so a
table the page imports has to sit inside that folder.

The mapping below is the RM attribute each common codeset answers for, taken
from the openEHR RM (``COMPOSITION.category``, ``EVENT_CONTEXT.setting``,
``PARTICIPATION.mode``, ...). Two names are deliberately spelled the way the
form sees them and not the way the RM does, so a lookup by the last part of a
form key never has two candidates:

* ``subject_relationship`` keeps the archetype element name, because the RM
  spells the same thing ``PARTY_RELATED.setting`` and the plain ``setting`` of
  a form is always the composition context.
* ``math_function`` keeps the RM name (``ITEM_SINGLE.math_function``), because
  the plain ``function`` of a form is always a participation.
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# terminology id -> (composition property, other names, RM path, note)
COMPOSITION_PROPERTIES = {
    "composition_category": (
        "category", [], "/content[openEHR-EHR-COMPOSITION.*].category",
        "the kind of composition: persistent, episodic, event or report",
    ),
    "setting": (
        "setting", [], "/context/setting",
        "where the care event happened; the form writes it as ctx/setting",
    ),
    "participation_mode": (
        "mode", [], "/context/participations/mode",
        "how the participant took part, e.g. face-to-face",
    ),
    "participation_function": (
        "function", [], "/context/participations/function",
        "the role the participant had in the care event",
    ),
    "audit_change_type": (
        "change_type", [], "AUDIT_DETAILS.change_type",
        "why an audit entry was written: creation, amendment, ...",
    ),
    "attestation_reason": (
        "reason", [], "ATTESTATION.reason",
        "why a party attested the data: signed or witnessed",
    ),
    "version_lifecycle_state": (
        "lifecycle_state", ["version_lifecycle_state"],
        "ORIGINAL_VERSION.lifecycle_state",
        "state of a version: complete, incomplete, deleted, ...",
    ),
    "null_flavours": (
        "null_flavour", [], "ATTRIBUTE.null_flavour",
        "why an element carries no value instead of a code",
    ),
    "normal_statuses": (
        "normal_status", [], "DV_ORDINAL/DV_COUNT/DV_QUANTITY.normal_status",
        "how far a result stands from the normal range: H, HH, L, ...",
    ),
    "property": (
        "property", [], "DV_QUANTITY/DV_COUNT.property",
        "the physical or countable property a quantity measures",
    ),
    "compression_algorithms": (
        "compression_algorithm", [], "GENERIC_ENTRY.compression_algorithm",
        "algorithm a generic content was compressed with",
    ),
    "integrity_check_algorithms": (
        "integrity_check", [], "GENERIC_ENTRY.integrity_check",
        "checksum algorithm of a generic content",
    ),
    "instruction_states": (
        "instruction_state", [], "INSTRUCTION_DETAILS.instruction_state",
        "state of an instruction in a careflow",
    ),
    "instruction_transitions": (
        "transition", [], "INSTRUCTION_DETAILS.transition",
        "transition that moved an instruction to its state",
    ),
    "subject_relationship": (
        "subject_relationship", [], "PARTY_RELATED.setting",
        "how a subject party is related to the record's subject; the RM calls "
        "it setting, the archetypes call it subject_relationship",
    ),
    "term_mapping_purpose": (
        "purpose", [], "TERM_MAPPING.purpose",
        "why a term was mapped to another terminology",
    ),
    "event_math_function": (
        "math_function", [], "ITEM_SINGLE.math_function",
        "how a single measurement was derived: minimum, maximum, ...",
    ),
    "extract_content_type": (
        "content_type", [], "EHR_EXTRACT.content_type",
        "kind of content an extract asks for",
    ),
    "extract_action_type": (
        "action", [], "EHR_EXTRACT.action",
        "what an extract asks to be done with the content",
    ),
    "extract_update_trigger_event_type": (
        "update_trigger_event_type", [], "EHR_EXTRACT.update_trigger_event_type",
        "change that triggers an extract update",
    ),
}


def read_release(path: Path) -> dict:
    """Every codeset of the release, in the order the file lists them."""
    root = ET.parse(path).getroot()
    sets = []
    for kind in ("codeset", "group"):
        for element in root.findall(kind):
            codes = []
            for code in element.findall("code"):
                # a codeset carries only a value: its rubric is that value
                codes.append({"code": code.get("value"), "rubric": code.get("value")})
            for concept in element.findall("concept"):
                codes.append(
                    {"code": concept.get("id"), "rubric": concept.get("rubric")}
                )
            sets.append(
                {
                    "terminology_id": element.get("openehr_id"),
                    "terminology_name": element.get("name"),
                    "kind": kind,
                    "codes": codes,
                }
            )
    return {
        "terminology": root.get("name"),
        "language": root.get("language"),
        "version": root.get("version"),
        "date": root.get("date"),
        "sets": sets,
    }


def build_table(release: dict) -> list:
    """One row per codeset: composition property, terminology property, codes."""
    rows = []
    for entry in release["sets"]:
        terminology_id = entry["terminology_id"]
        if terminology_id not in COMPOSITION_PROPERTIES:
            raise SystemExit(
                f"No composition property known for {terminology_id!r}: "
                "add it to COMPOSITION_PROPERTIES"
            )
        name, other, rm_path, note = COMPOSITION_PROPERTIES[terminology_id]
        rows.append(
            {
                "composition_property": name,
                "other_names": other,
                "terminology_property": terminology_id,
                "terminology_name": entry["terminology_name"],
                "kind": entry["kind"],
                "rm_path": rm_path,
                "note": note,
                "codes": entry["codes"],
            }
        )
    known = {row["terminology_property"] for row in rows}
    missing = sorted(set(COMPOSITION_PROPERTIES) - known)
    if missing:
        raise SystemExit(f"COMPOSITION_PROPERTIES names not in the release: {missing}")
    return rows


def main() -> None:
    here = Path(__file__).resolve().parent
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else here / "OpenEHRTerminologyRelease3.0.xml"
    release = read_release(source)
    table = build_table(release)
    out = here.parent / "frontend-vue" / "terminology" / "openehr-terminology-3.0.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "source": {
                    "terminology": release["terminology"],
                    "language": release["language"],
                    "version": release["version"],
                    "date": release["date"],
                    "file": source.name,
                },
                "properties": table,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{out}: {len(table)} properties, "
          f"{sum(len(row['codes']) for row in table)} codes")


if __name__ == "__main__":
    main()
