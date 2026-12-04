// Rendering for the answers that carry ADL source.
//
// Retrieve Archetype ADL1.4 answers with the ADL 1.4 source as plain text,
// and the two ADL 2 conversions answer with JSON whose `adl2` fields hold ADL
// source themselves. Running either through JSON.stringify escapes every line
// break, so the source showed up as one long line full of \r and \n. These
// helpers keep source text exactly as the server sent it, and lay the
// conversion answers out as one readable block per root.

function isConversion(data) {
  return data && typeof data === 'object' && Array.isArray(data.roots);
}

function block(value) {
  return typeof value === 'string' ? value : JSON.stringify(value, null, 2);
}

export function formatAdlResults(data) {
  // plain ADL source: show it as it is
  if (typeof data === 'string') {
    return data;
  }
  // a conversion: one block of ADL 2 source per root, then the slot structure
  if (isConversion(data)) {
    const parts = data.roots.map((root) => {
      const head = `=== ${root.archetype_id || 'root'} ===`;
      const body = block(root.adl2);
      const log = root.log && block(root.log);
      return log ? `${head}\n\n${body}\n\n--- log ---\n${log}` : `${head}\n\n${body}`;
    });
    if (Array.isArray(data.structure) && data.structure.length) {
      parts.push(`=== structure ===\n\n${JSON.stringify(data.structure, null, 2)}`);
    }
    return parts.join('\n\n');
  }
  // everything else (id lists, counts, store receipts) stays JSON
  return JSON.stringify(data, null, 2);
}

// The reason the server gave for a failed request, never axios' generic
// "Request failed with status code NNNN": the route wraps its failure under
// the entity name and the platform guard is a plain FastAPI 400, so both
// shapes are read.
export function errorDetail(data) {
  return data?.archetype?.detail ?? data?.template?.detail ?? data?.detail ?? data;
}
