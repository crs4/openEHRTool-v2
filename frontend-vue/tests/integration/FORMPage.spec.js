import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import FORMPage from '@/views/FORMPage.vue';
import { makeRouter, blankRoutes, resetStorage, flush, until, httpError } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
];

// The field tree the backend builds from the template's WebTemplate: the
// composition context outside the tree, one mandatory code phrase with a
// candidate list, one repeatable entry holding a mandatory text element. A
// leaf is a node of its own, and its single field is keyed by that node's
// path, exactly as the backend built it.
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
      name: 'Composer name', type: 'TEXT', min: 1, max: 1, required: true },
    { key: 'ctx/language', ctx: true, id: 'language', suffix: null,
      name: 'Language', type: 'TEXT', min: 1, max: 1, required: true, default: 'en' },
  ],
  children: [
    {
      id: 'context',
      name: 'Context',
      rm_type: 'EVENT_CONTEXT',
      min: 1,
      max: 1,
      path: 'prescription/context',
      repeatable: false,
      fields: [],
      children: [
        {
          // the composition setting: a code phrase whose WebTemplate inputs
          // are plain TEXT, so the template offers no candidate list
          id: 'setting',
          name: 'Setting',
          rm_type: 'DV_CODED_TEXT',
          min: 1,
          max: 1,
          path: 'prescription/context/setting',
          repeatable: false,
          fields: [
            { key: 'ctx/setting', ctx: true, id: 'setting', suffix: 'code',
              name: 'Setting (code)', type: 'TEXT', min: 1, max: 1, required: true },
          ],
          children: [],
        },
      ],
    },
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
          name: 'Category (code)', type: 'CODED_TEXT', min: 1, max: 1, required: true,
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
              min: 1, max: 1, required: true },
          ],
          children: [],
        },
      ],
    },
  ],
};

function formDocument(values = { 'ctx/language': 'en' }) {
  return {
    template_id: 'ePrescription',
    template_version: '2.3',
    root: ROOT,
    values,
  };
}

function responseFor(url) {
  if (url.includes('/rsidebar/')) {
    return { status: 200, data: { ehrs: [], templates: [], compositions: [], queries: [] } };
  }
  if (url.includes('/template/templates')) {
    return { status: 200, data: { template: [{ template_id: 'ePrescription' }] } };
  }
  if (url.includes('/form/forms')) {
    return {
      status: 200,
      data: { form: { forms: [{ template_id: 'ePrescription', template_present: true }] } },
    };
  }
  if (url.includes('/form/values/')) {
    return { status: 200, data: { form: { status: 'success', values: 3 } } };
  }
  if (url.includes('/form/')) {
    return { status: 200, data: { form: formDocument() } };
  }
  if (url.includes('/composition')) {
    return { status: 200, data: { composition: { compositionid: '01a23af0::ferroehr.local::1' } } };
  }
  return { status: 200, data: {} };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/form', name: 'form', component: FORMPage, meta: { sidebarIndex: 5 } },
  ]);
  const wrapper = mount(FORMPage, { global: { plugins: [router] } });
  router.push('/form');
  return { wrapper, router };
}

function buttonByText(wrapper, label) {
  return wrapper.findAll('button').find((b) => b.text() === label);
}

async function selectMethod(wrapper, label) {
  await buttonByText(wrapper, label).trigger('click');
  await flush();
}

// The row of the generated form whose label carries the flat key, and the
// control the user types into.
function fieldByTitle(wrapper, title) {
  const row = wrapper.findAll('.form-field')
    .find((el) => el.find('label').attributes('title') === title);
  if (!row) {
    return null;
  }
  return row.find('select').exists() ? row.find('select') : row.find('input');
}

function payloadOf(wrapper) {
  return JSON.parse(wrapper.find('.form-payload pre').text());
}

function addButtonOf(wrapper, nodeName) {
  const node = wrapper.findAll('.form-node')
    .find((el) => el.find('.form-node-name').text() === nodeName);
  return node.findAll('.occurrence-button')[0];
}

describe('FORMPage (integration)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async (url, config = {}) => responseFor(url, config));
    axios.post = vi.fn(async (url, data, config = {}) => responseFor(url, config));
    axios.put = vi.fn(async (url, data, config = {}) => responseFor(url, config));
    axios.delete = vi.fn(async (url, config = {}) => responseFor(url, config));
  });

  it('su una sessione ehrbase offre gli stessi metodi dei form', async () => {
    localStorage.setItem('platform', 'ehrbase');
    const { wrapper } = makeWrapper();
    await flush();

    // i form non sono una risorsa della piattaforma: le route e i file sono
    // gli stessi, cambia solo da quale server arriva il WebTemplate
    expect(wrapper.text()).not.toContain('ONLY AVAILABLE ON A FERROEHR SESSION');
    expect(wrapper.findAll('.method-item button').map((b) => b.text())).toEqual([
      'Create Form', 'Update Form', 'Run Form', 'Delete Form',
    ]);
  });

  it('su una sessione ehrbase crea il form e posta la stessa flat', async () => {
    localStorage.setItem('platform', 'ehrbase');
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    await wrapper.find('.form-group input[placeholder^="01a237f2"]').setValue('ehr-1');
    await fieldByTitle(wrapper, 'prescription/category|code').setValue('433');
    await buttonByText(wrapper, 'insert composition').trigger('click');
    await until(() => wrapper.find('.results-content pre').text().includes('compositionid'));

    // la stessa flat, la stessa route: EHRbase accetta ctx/ e gli indici di
    // occorrenza esattamente come FerroEHR
    const [, postedBody, postedConfig] = axios.post.mock.calls
      .find(([url]) => url.includes('/composition/'));
    expect(JSON.parse(postedBody.composition)).toEqual({
      'ctx/language': 'en',
      'prescription/category|code': '433',
    });
    expect(postedConfig.params).toEqual({
      ehrid: 'ehr-1',
      templateid: 'ePrescription',
      format: 'flat',
    });
  });

  it('Create Form offre i template che il server conserva', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Create Form');

    expect(axios.get).toHaveBeenCalledWith(
      expect.stringContaining('/template/templates'),
      expect.anything(),
    );
    const options = wrapper.findAll('.form-group select option').map((o) => o.text());
    expect(options).toContain('ePrescription');
  });

  it('Generate form crea il form e mostra un campo per elemento del template', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');

    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledWith(
      expect.stringContaining('/form/'),
      null,
      expect.objectContaining({ params: { templateid: 'ePrescription' } }),
    );
    // the label title is the flat key of that occurrence: an index appears on
    // every repeatable node above the element
    const titles = wrapper.findAll('.form-field label').map((l) => l.attributes('title'));
    expect(titles).toEqual([
      'ctx/composer_name',
      'ctx/language',
      // the setting dropdown says where its list comes from
      'ctx/setting · setting (openehr 3.0.0)',
      'prescription/category|code',
      'prescription/medication_order:0/narrative',
    ]);
    // il valore di default del WebTemplate è già nel campo
    expect(fieldByTitle(wrapper, 'ctx/language').element.value).toBe('en');
  });

  it('una code phrase con lista di candidati diventa una select', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    const category = fieldByTitle(wrapper, 'prescription/category|code');

    expect(category.element.tagName).toBe('SELECT');
    expect(category.findAll('option').map((o) => o.text())).toContain('433 - Event');
  });

  it('una code phrase senza lista di candidati prende i codici della terminologia openEHR', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    // the template gives the setting two plain text inputs: the code would
    // have to be typed from memory, so the common codeset fills the gap
    const setting = fieldByTitle(wrapper, 'ctx/setting · setting (openehr 3.0.0)');

    expect(setting.element.tagName).toBe('SELECT');
    const options = setting.findAll('option').map((o) => o.text());
    expect(options).toContain('225 - home');
    expect(options).toContain('238 - other care');

    await setting.setValue('238');
    expect(payloadOf(wrapper)['ctx/setting']).toBe('238');
  });

  it('i campi compilati descrivono la composizione flat mostrata sotto', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    await fieldByTitle(wrapper, 'ctx/composer_name').setValue('Dr House');
    await fieldByTitle(wrapper, 'prescription/medication_order:0/narrative').setValue('one pill');

    expect(payloadOf(wrapper)).toEqual({
      'ctx/language': 'en',
      'ctx/composer_name': 'Dr House',
      'prescription/medication_order:0/narrative': 'one pill',
    });
  });

  it('il "+" aggiunge un\'occorrenza, la "-" la toglie con i suoi valori', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    await addButtonOf(wrapper, 'Medication order').trigger('click');
    await flush();

    const second = fieldByTitle(wrapper, 'prescription/medication_order:1/narrative');
    expect(second).toBeTruthy();
    await second.setValue('second order');
    expect(payloadOf(wrapper)['prescription/medication_order:1/narrative']).toBe('second order');

    const removeButton = wrapper.findAll('.form-node')
      .find((el) => el.find('.form-node-name').text() === 'Medication order')
      .findAll('.occurrence-button')[1];
    await removeButton.trigger('click');
    await flush();

    expect(payloadOf(wrapper)['prescription/medication_order:1/narrative']).toBeUndefined();
  });

  it('insert composition posta la flat con la route dei composition', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    await wrapper.find('.form-group input[placeholder^="01a237f2"]').setValue('ehr-1');
    await fieldByTitle(wrapper, 'ctx/composer_name').setValue('Dr House');
    await fieldByTitle(wrapper, 'prescription/category|code').setValue('433');
    await fieldByTitle(wrapper, 'prescription/medication_order:0/narrative').setValue('one pill');
    await buttonByText(wrapper, 'insert composition').trigger('click');
    await until(() => wrapper.find('.results-content pre').text().includes('compositionid'));

    // the flat composition is posted by the same route the Composition page uses
    const [, postedBody, postedConfig] = axios.post.mock.calls
      .find(([url]) => url.includes('/composition/'));
    expect(JSON.parse(postedBody.composition)).toEqual({
      'ctx/composer_name': 'Dr House',
      'ctx/language': 'en',
      'prescription/category|code': '433',
      'prescription/medication_order:0/narrative': 'one pill',
    });
    expect(postedConfig.params).toEqual({
      ehrid: 'ehr-1',
      templateid: 'ePrescription',
      format: 'flat',
    });
    expect(wrapper.find('.results-content pre').text()).toContain('01a23af0::ferroehr.local::1');
  });

  it('save form scrive i valori del form senza toccare l\'albero', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    await fieldByTitle(wrapper, 'ctx/composer_name').setValue('Dr House');
    await buttonByText(wrapper, 'save form').trigger('click');
    await flush();

    expect(axios.put).toHaveBeenCalledWith(
      expect.stringContaining('/form/values/'),
      { values: { 'ctx/language': 'en', 'ctx/composer_name': 'Dr House' } },
      expect.objectContaining({ params: { templateid: 'ePrescription' } }),
    );
  });

  it('Run Form legge il form salvato e ne riempie i campi', async () => {
    axios.get = vi.fn(async (url, config = {}) => {
      if (url.includes('/form/forms')) {
        return responseFor(url, config);
      }
      if (url.includes('/form/')) {
        return { status: 200, data: { form: formDocument({ 'ctx/composer_name': 'Dr House' }) } };
      }
      return responseFor(url, config);
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Form');
    expect(wrapper.findAll('.form-group select option').map((o) => o.text()))
      .toContain('ePrescription');

    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Get form').trigger('click');
    await flush();

    expect(axios.get).toHaveBeenCalledWith(
      expect.stringContaining('/form/'),
      expect.objectContaining({ params: { templateid: 'ePrescription' } }),
    );
    expect(fieldByTitle(wrapper, 'ctx/composer_name').element.value).toBe('Dr House');
  });

  it('Update Form rigenera dal template con la PUT', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Update Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Update form').trigger('click');
    await flush();

    expect(axios.put).toHaveBeenCalledWith(
      expect.stringContaining('/form/'),
      null,
      expect.objectContaining({ params: { templateid: 'ePrescription' } }),
    );
    expect(wrapper.find('.form-editor').exists()).toBe(true);
  });

  it('Delete Form toglie il form salvato', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Delete Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Delete form').trigger('click');
    await flush();

    expect(axios.delete).toHaveBeenCalledWith(
      expect.stringContaining('/form/'),
      expect.objectContaining({ params: { templateid: 'ePrescription' } }),
    );
    expect(wrapper.find('.form-editor').exists()).toBe(false);
  });

  it('Run Form di un form senza template sulla piattaforma e bloccato', async () => {
    axios.get = vi.fn(async (url, config = {}) => {
      if (url.includes('/form/forms')) {
        return {
          status: 200,
          data: { form: { forms: [{ template_id: 'ePrescription', template_present: false }] } },
        };
      }
      return responseFor(url, config);
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await flush();

    // il file del form c'e', il template della piattaforma no: la pagina lo
    // dice e non fa partire una chiamata che il backend rifiuterebbe
    expect(buttonByText(wrapper, 'Get form').attributes('disabled')).toBeDefined();
    expect(wrapper.find('.form-warning').text())
      .toContain('Template ePrescription is not stored on this platform');
    expect(axios.get.mock.calls.filter(([url]) => url.endsWith('/form/'))).toEqual([]);
  });

  it('Update Form senza template e bloccato, Delete Form no', async () => {
    axios.get = vi.fn(async (url, config = {}) => {
      if (url.includes('/form/forms')) {
        return {
          status: 200,
          data: { form: { forms: [{ template_id: 'ePrescription', template_present: false }] } },
        };
      }
      return responseFor(url, config);
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Update Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await flush();
    expect(buttonByText(wrapper, 'Update form').attributes('disabled')).toBeDefined();
    expect(wrapper.find('.form-warning').text()).toContain('cannot be updated');

    await selectMethod(wrapper, 'Delete Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await flush();
    // togliere un file dello strumento non ha bisogno del template
    expect(buttonByText(wrapper, 'Delete form').attributes('disabled')).toBeUndefined();
  });

  it('il filtro Del lascia vedere gli input di Delete Form', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    const radio = wrapper.findAll('.radio-group-container input[type=radio]')
      .find((input) => input.element.value === 'Del');
    await radio.setValue('Del');
    await flush();

    // col filtro Delete Form e' l'unico metodo visibile, quindi il suo indice
    // nella lista mostrata e' 0: leggerlo per posizione aprirebbe Create Form
    expect(wrapper.findAll('.method-item button').map((b) => b.text()))
      .toEqual(['Delete Form']);

    await selectMethod(wrapper, 'Delete Form');

    expect(wrapper.find('.form-group label').text()).toBe('Saved form:');
    expect(buttonByText(wrapper, 'Delete form')).toBeTruthy();
    expect(buttonByText(wrapper, 'Generate form')).toBeFalsy();
  });

  it('Run Form di un form non creato porta il motivo del backend', async () => {
    axios.get = vi.fn(async (url, config = {}) => {
      if (url.includes('/form/forms')) {
        return responseFor(url, config);
      }
      if (url.includes('/form/')) {
        throw httpError(400, {
          form: { detail: 'No form saved for template ePrescription: create it first' },
        });
      }
      return responseFor(url, config);
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Get form').trigger('click');
    await until(() => wrapper.find('.results-content pre').text().includes('No form saved'));

    // la lista dei form salvati puo' essere vecchia: il motivo lo dice il
    // backend, e la pagina lo riporta com'e'
    expect(wrapper.find('.results-content pre').text())
      .toContain('No form saved for template ePrescription: create it first');
    expect(wrapper.find('.form-editor').exists()).toBe(false);
  });

  it('un errore del server arriva con la sua motivazione', async () => {
    axios.post = vi.fn(async (url) => {
      if (url.includes('/form/')) {
        throw httpError(400, {
          form: { detail: 'No WebTemplate returned for template ePrescription' },
        });
      }
      return responseFor(url);
    });
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');
    await wrapper.find('.form-group select').setValue('ePrescription');

    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    expect(wrapper.find('.results-content pre').text())
      .toContain('No WebTemplate returned for template ePrescription');
    expect(wrapper.find('.form-editor').exists()).toBe(false);
  });

  it('avverte dei campi obbligatori lasciati vuoti', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await selectMethod(wrapper, 'Create Form');
    await wrapper.find('.form-group select').setValue('ePrescription');
    await buttonByText(wrapper, 'Generate form').trigger('click');
    await flush();

    expect(wrapper.find('.form-warning').text())
      .toContain('Required elements still empty');
  });
});
