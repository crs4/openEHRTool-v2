// The openEHR common terminology, for the dropdowns of the form editor.
//
// The table lives in this project's terminology/ folder, next to the code
// that reads it, so the Docker image builds from this folder alone; it is
// written by terminology/build_terminology_table.py from the release XML kept
// in the repository's terminology/ folder.
// One row per common codeset: the property of a composition it answers for
// (`category`, `setting`, ...) and the codes behind it (`433` = event).
//
// A WebTemplate does not always say which values a property takes: the
// composition setting is a DV_CODED_TEXT whose inputs are plain TEXT, so the
// form would otherwise ask the user to type a code number from memory. Where
// the template does offer its own list (the archetype `category` usually
// allows one code only), that list wins: it is narrower than the common
// codeset, and a code outside it is refused by the server.
import release from '../terminology/openehr-terminology-3.0.json';

// The RM types that hold a code phrase: only these properties are answered by
// a common codeset, so a free-text element that happens to be called "reason"
// keeps its text box.
const CODED_TYPES = new Set(['CODE_PHRASE', 'DV_CODED_TEXT']);

// composition property name -> table row, including the alternate spellings.
// A name is only registered once: the table is built so that no name has two
// candidates, and the first row keeps a name if one ever did.
const byPropertyName = new Map();
for (const row of release.properties) {
  for (const name of [row.composition_property, ...(row.other_names || [])]) {
    if (!byPropertyName.has(name)) {
      byPropertyName.set(name, row);
    }
  }
}

// The table itself, for anything that wants to show where a code came from.
export function terminologyRows() {
  return release.properties;
}

export function terminologySource() {
  return release.source;
}

// The property a field answers for: the last part of its flat key, without
// the |code / |value suffix the flat format adds. `ctx/setting` and
// `prescription/category|code` both name a composition property.
export function propertyName(key) {
  if (!key) {
    return '';
  }
  const leaf = key.split('/').pop() || '';
  return leaf.split('|')[0];
}

// The row behind a field, or null when no common codeset answers for it.
export function terminologyRowFor(field) {
  if (!field) {
    return null;
  }
  return byPropertyName.get(propertyName(field.key)) || null;
}

// The dropdown for a field: codes for the |code half of a code phrase,
// rubrics for the |value half. A suffix that carries no concept of its own
// (|terminology, |other) gets nothing.
export function terminologyOptions(field) {
  const row = terminologyRowFor(field);
  if (!row) {
    return null;
  }
  const suffix = field.suffix || null;
  if (suffix && suffix !== 'code' && suffix !== 'value') {
    return null;
  }
  const useRubric = suffix === 'value';
  return row.codes.map((entry) => ({
    value: useRubric ? entry.rubric : entry.code,
    label: entry.rubric,
  }));
}

// Fills in the dropdowns of a generated form, in place. Only a field the
// template left without a list of its own is touched, and only under a node
// that holds a code phrase.
export function applyTerminology(root) {
  if (!root) {
    return root;
  }
  const stack = [root];
  while (stack.length) {
    const node = stack.pop();
    const coded = CODED_TYPES.has(node.rm_type);
    for (const field of node.fields || []) {
      if (!coded || field.options && field.options.length) {
        continue;
      }
      const options = terminologyOptions(field);
      if (options) {
        field.options = options;
        field.terminology = `${rowName(field)} (${release.source.terminology} ${release.source.version})`;
      }
    }
    stack.push(...(node.children || []));
  }
  return root;
}

function rowName(field) {
  const row = terminologyRowFor(field);
  return row ? row.terminology_name : '';
}
