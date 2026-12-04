import { describe, it, expect } from 'vitest';
import {
  applyTerminology,
  propertyName,
  terminologyOptions,
  terminologyRows,
  terminologySource,
} from '@/terminology';

// A field of a generated form, as the backend builds it: the flat key, the
// suffix of the input, and the node's RM type one level up.
function field(key, suffix, type = 'TEXT') {
  return { key, suffix, id: propertyName(key), name: key, type, options: null };
}

describe('the terminology table', () => {
  it('comes from the openEHR release file', () => {
    expect(terminologySource()).toMatchObject({
      terminology: 'openehr',
      version: '3.0.0',
      file: 'OpenEHRTerminologyRelease3.0.xml',
    });
  });

  it('relates a composition property to the terminology property behind it', () => {
    const category = terminologyRows().find((row) => row.composition_property === 'category');
    expect(category.terminology_property).toBe('composition_category');
    expect(category.codes).toEqual([
      { code: '431', rubric: 'persistent' },
      { code: '451', rubric: 'episodic' },
      { code: '433', rubric: 'event' },
      { code: '815', rubric: 'report' },
    ]);
  });

  it('names every property once, so a lookup never has two candidates', () => {
    const names = terminologyRows().flatMap(
      (row) => [row.composition_property, ...(row.other_names || [])]
    );
    expect(new Set(names).size).toBe(names.length);
    for (const row of terminologyRows()) {
      expect(row.codes.length).toBeGreaterThan(0);
    }
  });
});

describe('propertyName', () => {
  it('is the last part of a flat key, without the suffix', () => {
    expect(propertyName('ctx/setting')).toBe('setting');
    expect(propertyName('prescription/category|code')).toBe('category');
    expect(propertyName('prescription')).toBe('prescription');
    expect(propertyName('')).toBe('');
  });
});

describe('terminologyOptions', () => {
  it('offers the codes of the codeset for the |code half', () => {
    const options = terminologyOptions(field('ctx/setting', 'code'));
    expect(options).toHaveLength(14);
    expect(options).toContainEqual({ value: '238', label: 'other care' });
  });

  it('offers the rubrics for the |value half', () => {
    const options = terminologyOptions(field('prescription/category|value', 'value'));
    expect(options).toContainEqual({ value: 'event', label: 'event' });
  });

  it('leaves a field alone when no codeset answers for it', () => {
    expect(terminologyOptions(field('prescription/medication_order/name', null))).toBeNull();
    // |terminology and |other carry no concept of their own
    expect(terminologyOptions(field('prescription/category|terminology', 'terminology'))).toBeNull();
    expect(terminologyOptions(field('prescription/category|other', 'other'))).toBeNull();
  });
});

describe('applyTerminology', () => {
  // The shape the backend sends: the composition context as nodes inside a
  // `context` child, whose setting field is aliased to the flat `ctx/setting`
  // key, and the category as its own node.
  function root() {
    return {
      id: 'prescription',
      rm_type: 'COMPOSITION',
      path: 'prescription',
      fields: [field('ctx/language', null)],
      children: [
        {
          id: 'context',
          rm_type: 'EVENT_CONTEXT',
          path: 'prescription/context',
          fields: [],
          children: [
            {
              id: 'setting',
              rm_type: 'DV_CODED_TEXT',
              path: 'prescription/context/setting',
              fields: [{ ...field('ctx/setting', 'code'), ctx: true }],
              children: [],
            },
          ],
        },
        {
          id: 'category',
          rm_type: 'DV_CODED_TEXT',
          path: 'prescription/category',
          fields: [
            { ...field('prescription/category|code', 'code'), options: [{ value: '433', label: 'event' }] },
            field('prescription/category|value', 'value'),
          ],
          children: [],
        },
        {
          id: 'reason',
          rm_type: 'DV_TEXT',
          path: 'prescription/reason',
          fields: [field('prescription/reason|value', 'value')],
          children: [],
        },
      ],
    };
  }

  it('fills the dropdown the template left empty', () => {
    const filled = applyTerminology(root());
    const setting = filled.children[0].children[0].fields[0];
    expect(setting.options.map((option) => option.value)).toContain('225');
    expect(setting.terminology).toBe('setting (openehr 3.0.0)');
  });

  it('keeps the list the template already offers, and fills the value beside it', () => {
    const category = applyTerminology(root()).children[1];
    expect(category.fields[0].options).toEqual([{ value: '433', label: 'event' }]);
    expect(category.fields[0].terminology).toBeUndefined();
    expect(category.fields[1].options).toContainEqual({ value: 'event', label: 'event' });
  });

  it('leaves a free text element alone, even when its name matches a codeset', () => {
    const reason = applyTerminology(root()).children[2];
    expect(reason.fields[0].options).toBeNull();
  });
});
