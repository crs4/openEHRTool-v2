import { describe, it, expect } from 'vitest';
import {
  buildFlatPayload,
  childPath,
  conflictingFields,
  countKey,
  dropOccurrence,
  fieldKey,
  missingRequired,
  occurrences,
} from '@/formspec';

// The field tree the backend sends for a small template: the composition
// context outside the tree, one mandatory code phrase, one repeatable entry
// with a repeatable activity inside it. A field is always keyed by the path
// of its own node, plus `|<suffix>` when the input has one.
const ROOT = {
  id: 'prescription',
  name: 'Prescription',
  rm_type: 'COMPOSITION',
  min: 1,
  max: 1,
  path: 'prescription',
  repeatable: false,
  fields: [
    { key: 'ctx/composer_name', ctx: true, id: 'composer', suffix: 'name',
      name: 'Composer name', type: 'TEXT', required: true },
    { key: 'ctx/language', ctx: true, id: 'language', suffix: null,
      name: 'Language', type: 'TEXT', required: true, default: 'en' },
  ],
  children: [
    {
      id: 'category',
      name: 'Category',
      rm_type: 'DV_CODED_TEXT',
      min: 1,
      max: 1,
      path: 'prescription/category',
      repeatable: false,
      fields: [
        { key: 'prescription/category|code', ctx: false, id: 'category', suffix: 'code',
          name: 'Category (code)', type: 'CODED_TEXT', required: true,
          options: [{ value: '433', label: 'Event' }] },
      ],
      children: [],
    },
    {
      id: 'medication_order',
      name: 'Medication order',
      rm_type: 'INSTRUCTION',
      min: 0,
      max: -1,
      path: 'prescription/medication_order',
      repeatable: true,
      fields: [],
      children: [
        {
          id: 'narrative',
          name: 'Narrative',
          rm_type: 'DV_TEXT',
          min: 1,
          max: 1,
          path: 'prescription/medication_order/narrative',
          repeatable: false,
          fields: [
            { key: 'prescription/medication_order/narrative', ctx: false,
              id: 'narrative', suffix: null, name: 'Narrative', type: 'TEXT',
              required: true },
          ],
          children: [],
        },
        {
          id: 'order',
          name: 'Order',
          rm_type: 'ACTIVITY',
          min: 0,
          max: -1,
          path: 'prescription/medication_order/order',
          repeatable: true,
          fields: [
            { key: 'prescription/medication_order/order|magnitude', ctx: false,
              id: 'order', suffix: 'magnitude', name: 'Strength (magnitude)',
              type: 'DECIMAL' },
          ],
          children: [],
        },
      ],
    },
  ],
};

describe('formspec (chiavi della rappresentazione flat)', () => {
  it('scrive l\'indice solo sui nodi ripetibili', () => {
    expect(childPath('prescription', ROOT.children[0], 0)).toBe('prescription/category');
    expect(childPath('prescription', ROOT.children[1], 1))
      .toBe('prescription/medication_order:1');
  });

  it('la chiave di un campo è il percorso del nodo più il suffisso', () => {
    const category = ROOT.children[0];
    expect(fieldKey('prescription/category', category.fields[0]))
      .toBe('prescription/category|code');
    const order = ROOT.children[1].children[1];
    expect(fieldKey('prescription/medication_order:0/order:0', order.fields[0]))
      .toBe('prescription/medication_order:0/order:0|magnitude');
    // ctx sta fuori dall'albero: nessun indice, nessun percorso
    expect(fieldKey('prescription', ROOT.fields[0])).toBe('ctx/composer_name');
  });

  it('le occorrenze partono da una anche per un gruppo opzionale', () => {
    expect(occurrences('prescription', ROOT.children[1], {})).toBe(1);
    expect(occurrences('prescription', ROOT.children[1], { 'prescription/medication_order': 3 }))
      .toBe(3);
    expect(occurrences('prescription', ROOT.children[1], { 'prescription/medication_order': 0 }))
      .toBe(0);
  });

  it('il payload usa la chiave di ogni occorrenza, anche annidate', () => {
    const values = {
      'ctx/composer_name': 'Dr House',
      'prescription/category|code': '433',
      'prescription/medication_order:0/narrative': 'first',
      'prescription/medication_order:1/narrative': 'second',
      'prescription/medication_order:0/order:0|magnitude': '1.5',
      'prescription/medication_order:0/order:1|magnitude': '2',
    };
    const counts = {
      'prescription/medication_order': 2,
      'prescription/medication_order:0/order': 2,
    };

    const payload = buildFlatPayload(ROOT, values, counts);

    expect(payload).toEqual({
      'ctx/composer_name': 'Dr House',
      'prescription/category|code': '433',
      'prescription/medication_order:0/narrative': 'first',
      'prescription/medication_order:1/narrative': 'second',
      'prescription/medication_order:0/order:0|magnitude': 1.5,
      'prescription/medication_order:0/order:1|magnitude': 2,
    });
  });

  it('un campo vuoto non finisce nel payload', () => {
    const payload = buildFlatPayload(ROOT, { 'ctx/composer_name': '', 'ctx/language': 'en' }, {});

    expect(payload).toEqual({ 'ctx/language': 'en' });
  });

  it('un\'occorrenza rimossa porta via i suoi valori', () => {
    const values = {
      'prescription/medication_order:0/narrative': 'first',
      'prescription/medication_order:1/narrative': 'second',
      'prescription/medication_order:1/order:0|magnitude': '9',
    };
    const counts = {
      'prescription/medication_order': 2,
      'prescription/medication_order:1/order': 1,
    };

    dropOccurrence('prescription', ROOT.children[1], 1, values, counts);

    expect(values).toEqual({ 'prescription/medication_order:0/narrative': 'first' });
    // il contatore delle occorrenze del figlio rimosso non resta orfano
    expect(counts).toEqual({ 'prescription/medication_order': 2 });
  });

  it('segnala i campi obbligatori lasciati vuoti', () => {
    const missing = missingRequired(ROOT, { 'ctx/composer_name': 'Dr House' }, {});

    expect(missing).toEqual(['Language', 'Category (code)', 'Narrative']);
  });

  it('non segnala un campo obbligatorio dentro un\'occorrenza rimossa', () => {
    const missing = missingRequired(ROOT, { 'ctx/composer_name': 'x', 'ctx/language': 'en',
      'prescription/category|code': '433' }, { 'prescription/medication_order': 0 });

    expect(missing).toEqual([]);
  });

  it('segnala code e other riempiti insieme', () => {
    const withOther = JSON.parse(JSON.stringify(ROOT));
    withOther.children[0].fields.push({
      key: 'prescription/category|other', ctx: false, id: 'category', suffix: 'other',
      name: 'Category (other)', type: 'TEXT',
    });

    expect(conflictingFields(withOther, {
      'prescription/category|code': '433',
      'prescription/category|other': 'whatever',
    }, {})).toEqual(['Category']);
    expect(conflictingFields(withOther, { 'prescription/category|code': '433' }, {}))
      .toEqual([]);
  });

  it('il contatore delle occorrenze appartiene al genitore', () => {
    expect(countKey('prescription', ROOT.children[1])).toBe('prescription/medication_order');
    expect(countKey('prescription/medication_order:0', ROOT.children[1].children[1]))
      .toBe('prescription/medication_order:0/order');
  });
});
