import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import TemplatePage from '@/views/TemplatePage.vue';
import { makeRouter, blankRoutes, resetStorage, flush, httpError } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log',
];

const TEMPLATES = { template: [{ template_id: 'tpl1' }] };
const TEMPLATES_ADL2 = { template: [{ template_id: 'tpl-adl2' }] };

function responseFor(url, params = {}) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  if (url.includes('/template/templates')) {
    return { status: 200, data: params.adl === 'adl2' ? TEMPLATES_ADL2 : TEMPLATES };
  }
  if (/\/template\/adl14\/[^/]+\/adl2/.test(url)) {
    // Convert Template to ADL2.0 answers with one root per converted archetype,
    // holding the ADL 2 source, plus the slot structure of the set
    return {
      status: 200,
      data: {
        template: {
          roots: [{
            archetype_id: 'openEHR-EHR-COMPOSITION.prescription.v1.0.0',
            adl2: 'archetype (adl_version=2.0.6)\n\topenEHR-EHR-COMPOSITION.prescription.v1\n',
            log: {},
            conversion_details: {},
          }],
          structure: [{
            parent_archetype_id: 'openEHR-EHR-COMPOSITION.prescription.v1.0.0',
            parent_path: '/content',
            slot_node_id: 'at0000',
            child_archetype_id: 'openEHR-EHR-SECTION.adhoc.v1',
          }],
        },
      },
    };
  }
  if (url.includes('/template/')) {
    return { status: 200, data: { template: 'template tpl-adl2\n' } };
  }
  return { status: 200, data: {} };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/template', name: 'template', component: TemplatePage, meta: { sidebarIndex: 2 } },
  ]);
  const wrapper = mount(TemplatePage, {
    global: { plugins: [router] },
  });
  router.push('/template');
  return { wrapper, router };
}

function buttonByText(wrapper, label) {
  return wrapper.findAll('button').find((b) => b.text() === label);
}

async function selectMethod(wrapper, label) {
  await buttonByText(wrapper, label).trigger('click');
  await flush();
}

describe('TemplatePage (integration)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url, config = {}) => responseFor(url, config.params || {}));
    axios.post = vi.fn(async () => ({ status: 200, data: { template: { status: 'success' } } }));
  });

  it('mostra i metodi ADL2 solo con sessione ferroehr', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'List Templates ADL2.0')).toBeTruthy();
    expect(buttonByText(wrapper, 'Retrieve Template by Name ADL2.0')).toBeTruthy();
    expect(buttonByText(wrapper, 'Insert Template ADL2.0')).toBeTruthy();
    expect(buttonByText(wrapper, 'Convert Template to ADL2.0')).toBeTruthy();
  });

  it('con sessione ehrbase mostra i metodi ADL2 salvo la conversione', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    // EHRbase dichiara gli endpoint ADL2: i metodi ci sono, la conversione no
    expect(buttonByText(wrapper, 'List Templates ADL2.0')).toBeTruthy();
    expect(buttonByText(wrapper, 'Retrieve Template by Name ADL2.0')).toBeTruthy();
    expect(buttonByText(wrapper, 'Insert Template ADL2.0')).toBeTruthy();
    expect(buttonByText(wrapper, 'Convert Template to ADL2.0')).toBeFalsy();
  });

  it('il rifiuto del server sui template ADL2 arriva nei risultati', async () => {
    axios.get = vi.fn(async (url, config = {}) => {
      if (url.includes('/template/templates') && config.params?.adl === 'adl2') {
        throw httpError(400, {
          template: {
            status_code: 400,
            detail:
              'EHRbase does not implement the ADL2.0 template API: the server answers 501 Not Implemented',
          },
        });
      }
      return responseFor(url, config.params || {});
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Templates ADL2.0');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('501 Not Implemented');
  });

  it('List Templates ADL2.0 chiama /template/templates con adl=adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Templates ADL2.0');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const listCall = axios.get.mock.calls.find(([url]) => url.includes('/template/templates'));
    expect(listCall[1].params).toEqual({ adl: 'adl2' });
  });

  it('Retrieve Template by Name ADL2.0 invia formato adl2source e adl=adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Template by Name ADL2.0');
    // il selettore ADL2 si popola dalla lista dedicata
    const select = wrapper.find('select.form-select');
    expect(select.findAll('option').map((o) => o.text())).toContain('tpl-adl2');
    await select.setValue('tpl-adl2');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const getCall = axios.get.mock.calls.find(([url]) => url.endsWith('/template/'));
    expect(getCall[1].params).toEqual({
      templateid: 'tpl-adl2',
      format: 'adl2source',
      adl: 'adl2',
    });
  });

  it('Insert Template ADL2.0 posta la sorgente testuale con adl=adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Insert Template ADL2.0');
    expect(wrapper.find('input[type="file"]').exists()).toBe(true);

    // FileReader di jsdom è asincrono: lo si rende sincrono per l'assert
    vi.stubGlobal('FileReader', class {
      readAsText() {
        this.result = 'template openEHR-EHR-TEMPLATE.t_x.v1\n';
        this.onload();
      }
    });
    wrapper.vm.selectedFile = { name: 'x.adl2' };
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledWith(
      expect.stringContaining('/template/'),
      { template: 'template openEHR-EHR-TEMPLATE.t_x.v1\n' },
      expect.objectContaining({ params: { adl: 'adl2' } })
    );
    vi.unstubAllGlobals();
  });

  it('Insert Template ADL2.0 rifiutato mostra il motivo del server', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    axios.post = vi.fn(async () => {
      throw {
        status: 400,
        response: {
          status: 400,
          data: {
            detail:
              'Unable to read artefact id: an ADL 2 source must start with a `template`, `archetype` or `operational_template` header line',
          },
        },
      };
    });
    await selectMethod(wrapper, 'Insert Template ADL2.0');
    vi.stubGlobal('FileReader', class {
      readAsText() {
        this.result = '{"roots": [{"archetype_id": "x"}]}';
        this.onload();
      }
    });
    wrapper.vm.selectedFile = { name: 'conversion.json' };
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    // il 400 non deve diventare un generico "unexpected error"
    expect(wrapper.vm.results).toContain('Unable to read artefact id');
    expect(wrapper.vm.resultsOK).toBe(false);
    vi.unstubAllGlobals();
  });

  it('Insert Template ADL2.0 mostra i codici di regola del server', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    axios.post = vi.fn(async () => {
      throw {
        status: 400,
        response: {
          status: 400,
          data: {
            template: {
              status_code: 400,
              detail:
                "HTTP Error: {'errors': [{'path': 'RESOURCE_DESCRIPTION.Original_author_valid', 'detail': \"the description's original_author is empty\"}]}",
            },
          },
        },
      };
    });
    await selectMethod(wrapper, 'Insert Template ADL2.0');
    vi.stubGlobal('FileReader', class {
      readAsText() {
        this.result = 'archetype (adl_version=2.0.6)\n\topenEHR-EHR-CLUSTER.x.v1.0.0\n';
        this.onload();
      }
    });
    wrapper.vm.selectedFile = { name: 'x.adls' };
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.vm.results).toContain('Original_author_valid');
    expect(wrapper.vm.resultsOK).toBe(false);
    vi.unstubAllGlobals();
  });

  it('Convert Template to ADL2.0 chiama GET /template/adl14/{id}/adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Convert Template to ADL2.0');
    const group = wrapper.findAll('.form-group').find((g) => {
      const l = g.find('label');
      return l && l.text().startsWith('Template Id');
    });
    // il Template Id si sceglie dal menu degli ADL1.4 caricati
    expect(group.find('select')).toBeTruthy();
    await group.find('select').setValue('tpl1');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/template/adl14/'));
    expect(call[0]).toBe('http://localhost:5000/template/adl14/tpl1/adl2');

    // the answer carries ADL 2 source: one readable block per root, plus the
    // slot structure, instead of one line of escaped JSON
    const results = wrapper.find('.results-content pre').text();
    expect(results).toContain('=== openEHR-EHR-COMPOSITION.prescription.v1.0.0 ===');
    expect(results).toContain('archetype (adl_version=2.0.6)\n\topenEHR-EHR-COMPOSITION.prescription.v1');
    expect(results).toContain('=== structure ===');
    expect(results).not.toContain('\\n');
  });

  it('Convert Template to ADL2.0 senza id blocca il submit', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Convert Template to ADL2.0');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('Template Id is required');
    const convCalls = axios.get.mock.calls.filter(([url]) => url.includes('/template/adl14/'));
    expect(convCalls).toHaveLength(0);
  });

  it('Retrieve Template by Name (ADL1.4) continua a usare opt e adl1.4', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Template by Name');
    const select = wrapper.find('select.form-select');
    await select.setValue('tpl1');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const getCall = axios.get.mock.calls.find(([url]) => url.endsWith('/template/'));
    expect(getCall[1].params).toEqual({
      templateid: 'tpl1',
      format: 'opt',
      adl: 'adl1.4',
    });
  });
});
