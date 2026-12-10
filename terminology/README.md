# openEHR common terminology

The codes every openEHR archetype and template refers to by name, kept here so
the form editor can offer a dropdown instead of asking for a code number.

| file | what it is |
| --- | --- |
| `OpenEHRTerminologyRelease3.0.xml` | the release as the openEHR foundation publishes it (version 3.0.0, 2023-03-05) |
| `build_terminology_table.py` | reads that XML and writes the table below; run it again for a new release |
| `frontend-vue/terminology/openehr-terminology-3.0.json` | the table the page reads: one row per codeset, with its codes, written into the frontend so its Docker image carries it |

## The table

The release names a codeset after the concept it holds (`composition_category`);
a composition names the property that codeset fills in (`category`). The table
puts the two side by side, and carries the codes with them:

```json
{
  "composition_property": "category",
  "terminology_property": "composition_category",
  "terminology_name": "composition category",
  "kind": "group",
  "rm_path": "/content[openEHR-EHR-COMPOSITION.*].category",
  "note": "the kind of composition: persistent, episodic, event or report",
  "codes": [
    { "code": "431", "rubric": "persistent" },
    { "code": "451", "rubric": "episodic" },
    { "code": "433", "rubric": "event" },
    { "code": "815", "rubric": "report" }
  ]
}
```

| composition property | terminology property | codes |
| --- | --- | --- |
| `category` | `composition_category` | 4 |
| `setting` | `setting` | 14 |
| `mode` | `participation_mode` | 32 |
| `function` | `participation_function` | 1 |
| `change_type` | `audit_change_type` | 9 |
| `reason` | `attestation_reason` | 2 |
| `lifecycle_state` | `version_lifecycle_state` | 5 |
| `null_flavour` | `null_flavours` | 4 |
| `normal_status` | `normal_statuses` | 7 |
| `property` | `property` | 86 |
| `compression_algorithm` | `compression_algorithms` | 5 |
| `integrity_check` | `integrity_check_algorithms` | 7 |
| `instruction_state` | `instruction_states` | 10 |
| `transition` | `instruction_transitions` | 20 |
| `subject_relationship` | `subject_relationship` | 36 |
| `purpose` | `term_mapping_purpose` | 3 |
| `math_function` | `event_math_function` | 11 |
| `content_type` | `extract_content_type` | 6 |
| `action` | `extract_action_type` | 3 |
| `update_trigger_event_type` | `extract_update_trigger_event_type` | 3 |

Two names are spelled as the form sees them rather than as the RM does, so that
a lookup by the last part of a form key never finds two candidates:

* `subject_relationship` - the RM calls the same thing `PARTY_RELATED.setting`,
  and the plain `setting` of a form is always the composition context.
* `math_function` - the RM name for `ITEM_SINGLE.math_function`; the plain
  `function` of a form is always a participation.

## How the form editor uses it

`frontend-vue/src/terminology.js` reads the table and fills the dropdowns of a
generated form:

* a field is offered a dropdown when its node holds a code phrase
  (`CODE_PHRASE` or `DV_CODED_TEXT`) and the last part of its key names one of
  the properties above - `ctx/setting` and `…/category|code` both do;
* the `|code` half is offered as codes (`238`), the `|value` half as rubrics
  (`other care`);
* a list the WebTemplate already carries wins over the table: an archetype that
  pins `category` to `433 event` must not offer `431 persistent`, which the
  server would refuse. The table then only explains the code it shows.
