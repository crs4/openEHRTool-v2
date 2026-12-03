// Flat-key helpers shared by the form editor, its occurrence counters and the
// live payload preview.
//
// The flat (simplified) representation of a composition keys every value by
// its path in the template tree, with a zero-based occurrence index written
// on every repeatable node:
//
//   prescription/medication_order:0/order:0/narrative
//   prescription/medication_order:0/order:0/strength|magnitude
//
// The composition context sits outside the tree, under `ctx/`
// (`ctx/composer_name`, `ctx/time`, ...), so no index is ever inserted in a
// context key. The backend sends the field tree with the index-free key of
// every field; the real key is rebuilt here from the occurrence indices, so
// what the preview shows is exactly what gets posted.
//
// Every helper takes the path of the node it is about, the same path the
// backend built the field key from: a field of a node is keyed by that
// node's own path, plus `|<suffix>` when the input has a suffix.

// Path of one occurrence of a child node, inside one occurrence of its parent.
export function childPath(parentPath, node, index) {
  const base = `${parentPath}/${node.id}`;
  return node.repeatable ? `${base}:${index}` : base;
}

// Key of the occurrence counter of a child node: index-free, because it
// belongs to the parent occurrence, not to one occurrence of the child.
export function countKey(parentPath, node) {
  return `${parentPath}/${node.id}`;
}

// Flat key of a field of the node at `path`.
export function fieldKey(path, field) {
  if (field.ctx) {
    return field.key;
  }
  return field.suffix ? `${path}|${field.suffix}` : path;
}

// How many occurrences a node starts with. An optional group is still shown
// once: hiding it behind a "+" would make the form impossible to read, and
// the user can remove it again.
export function defaultCount(node) {
  return Math.max(1, node.min || 0);
}

export function occurrences(parentPath, node, counts) {
  const stored = counts[countKey(parentPath, node)];
  return typeof stored === 'number' ? stored : defaultCount(node);
}

// The flat format carries numbers as JSON numbers, not as strings.
export function coerce(field, raw) {
  if (raw === '' || raw === null || raw === undefined) {
    return null;
  }
  if (field.type === 'DECIMAL' || field.type === 'INTEGER') {
    const asNumber = Number(raw);
    return Number.isNaN(asNumber) ? raw : asNumber;
  }
  if (field.type === 'BOOLEAN') {
    return raw === true || raw === 'true';
  }
  return raw;
}

function collect(node, path, values, counts, out) {
  for (const field of node.fields || []) {
    const value = coerce(field, values[fieldKey(path, field)]);
    if (value !== null) {
      out[fieldKey(path, field)] = value;
    }
  }
  for (const child of node.children || []) {
    for (let index = 0; index < occurrences(path, child, counts); index += 1) {
      collect(child, childPath(path, child, index), values, counts, out);
    }
  }
}

// The composition the form currently describes, ready to be posted.
export function buildFlatPayload(root, values, counts) {
  const payload = {};
  if (root) {
    collect(root, root.path, values || {}, counts || {}, payload);
  }
  return payload;
}

function collectMissing(node, path, values, counts, out) {
  for (const field of node.fields || []) {
    if (field.required && coerce(field, values[fieldKey(path, field)]) === null) {
      out.push(field.name || fieldKey(path, field));
    }
  }
  for (const child of node.children || []) {
    for (let index = 0; index < occurrences(path, child, counts); index += 1) {
      collectMissing(child, childPath(path, child, index), values, counts, out);
    }
  }
}

// Required elements left empty. The server still has the last word: this
// only warns before a POST that is certain to be refused.
export function missingRequired(root, values, counts) {
  const missing = [];
  if (root) {
    collectMissing(root, root.path, values || {}, counts || {}, missing);
  }
  return missing;
}

// Drops the values and the occurrence counters of one occurrence of a node,
// so removing it does not leave its data attached to another occurrence.
export function dropOccurrence(parentPath, node, index, values, counts) {
  const removed = childPath(parentPath, node, index);
  for (const key of Object.keys(values)) {
    if (key === removed || key.startsWith(`${removed}/`) || key.startsWith(`${removed}|`)) {
      delete values[key];
    }
  }
  for (const key of Object.keys(counts)) {
    if (key.startsWith(`${removed}/`)) {
      delete counts[key];
    }
  }
}

function collectConflicts(node, path, values, counts, out) {
  const hasCode = (node.fields || []).some(field => field.suffix === 'code');
  const hasOther = (node.fields || []).some(field => field.suffix === 'other');
  if (hasCode && hasOther) {
    const code = values[`${path}|code`];
    const other = values[`${path}|other`];
    if (code !== undefined && code !== '' && other !== undefined && other !== '') {
      out.push(node.name || path);
    }
  }
  for (const child of node.children || []) {
    for (let index = 0; index < occurrences(path, child, counts); index += 1) {
      collectConflicts(child, childPath(path, child, index), values, counts, out);
    }
  }
}

// Code phrases given both a code and a free text "other" value. The server
// refuses them together ("|other is mutually exclusive with |code"), so the
// page warns before posting instead of showing the 400 afterwards.
export function conflictingFields(root, values, counts) {
  const conflicts = [];
  if (root) {
    collectConflicts(root, root.path, values || {}, counts || {}, conflicts);
  }
  return conflicts;
}
