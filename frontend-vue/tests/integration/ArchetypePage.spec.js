import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import ArchetypePage from '@/views/ArchetypePage.vue';
import { makeRouter, blankRoutes, resetStorage, flush, fileNamed, until, httpError } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
  '/archetype', '/terminology',
];

const ARCHETYPE_ID = 'openEHR-EHR-CLUSTER.x.v1.0.0';

function responseFor(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  if (url.includes('/archetype/adl2/count')) return { status: 200, data: { count: '7' } };
  // Convert Archetype to ADL2.0 answers with one root per converted archetype:
  // the ADL 2 source itself, plus the slot structure of the archetype set
  if (/\/archetype\/adl14\/openEHR[^/]+\/adl2/.test(url)) {
    return {
      status: 200,
      data: {
        archetype: {
          roots: [{
            archetype_id: ARCHETYPE_ID,
            adl2: 'archetype (adl_version=2.0.6)\n\topenEHR-EHR-CLUSTER.x.v1\n',
            log: {},
            conversion_details: {},
          }],
          structure: [{
            parent_archetype_id: ARCHETYPE_ID,
            parent_path: '/items',
            slot_node_id: 'at0001',
            child_archetype_id: 'openEHR-EHR-CLUSTER.y.v1',
          }],
        },
      },
    };
  }
  // Retrieve Archetype ADL1.4 answers with the ADL source as plain text
  if (/\/archetype\/adl14\/openEHR(?!\/adl2)/.test(url)) {
    return { status: 200, data: { archetype: 'archetype (adl_version=1.4)\n\topenEHR-EHR-CLUSTER.x.v1\n' } };
  }
  return { status: 200, data: { archetypes: [ARCHETYPE_ID], archetype: { status: 'success' } } };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/archetype', name: 'archetype', component: ArchetypePage, meta: { sidebarIndex: 11 } },
  ]);
  const wrapper = mount(ArchetypePage, {
    global: { plugins: [router] },
  });
  router.push('/archetype');
  return { wrapper, router };
}

function buttonByText(wrapper, label) {
  return wrapper.findAll('button').find((b) => b.text() === label);
}

async function selectMethod(wrapper, label) {
  await buttonByText(wrapper, label).trigger('click');
  await flush();
}

function paramInput(wrapper, label) {
  const group = wrapper.findAll('.form-group').find((g) => {
    const l = g.find('label');
    return l && l.text().startsWith(label);
  });
  return group && group.find('input, select, textarea');
}

describe('ArchetypePage (integrazione)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url) => responseFor(url));
    axios.post = vi.fn(async () => ({ status: 200, data: { archetype: {}, archetypeid: ARCHETYPE_ID } }));
    axios.delete = vi.fn(async () => ({ status: 200, data: { archetype: {} } }));
  });

  it('mostra i metodi archetype solo con sessione ferroehr', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'List Archetypes ADL1.4')).toBeTruthy();
    expect(buttonByText(wrapper, 'Store Archetype ADL1.4')).toBeTruthy();
    expect(buttonByText(wrapper, 'Count Archetypes ADL2.0')).toBeTruthy();
  });

  it('con sessione ehrbase mostra l avviso e nessun metodo', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'List Archetypes ADL1.4')).toBeFalsy();
    expect(wrapper.text()).toContain('only supported on FerroEHR');
  });

  it('List Archetypes ADL1.4 chiama GET /archetype/adl14/list con paging', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Archetypes ADL1.4');
    await paramInput(wrapper, 'Offset').setValue('0');
    await paramInput(wrapper, 'Fetch').setValue('20');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    // the page also reads the stored ids when it opens, to fill the Archetype
    // Id dropdowns: the paging call is the one that carries the paging params
    const call = axios.get.mock.calls
      .find(([url, config]) => url.includes('/archetype/adl14/list') && config?.params);
    expect(call[0]).toBe('http://localhost:5000/archetype/adl14/list');
    expect(call[1].params).toEqual({ offset: '0', fetch: '20' });
  });

  it('Store Archetype ADL1.4 posta il sorgente ADL nel body', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Store Archetype ADL1.4');
    await wrapper.find('textarea').setValue('archetype openEHR-EHR-CLUSTER.x.v1.0.0');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledWith(
      'http://localhost:5000/archetype/adl14',
      { archetype: 'archetype openEHR-EHR-CLUSTER.x.v1.0.0' },
      expect.anything()
    );
  });

  it('un errore del server arriva con la sua motivazione, non con un errore generico', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.post = vi.fn(async (url) => {
      if (url.includes('/archetype/adl14')) {
        throw httpError(406, {
          archetype: { detail: 'this response is available as application/json only' },
        });
      }
      return responseFor(url);
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Store Archetype ADL1.4');
    await wrapper.find('textarea').setValue('archetype openEHR-EHR-CLUSTER.x.v1.0.0');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const results = wrapper.find('.results-content pre').text();
    expect(results).toContain('this response is available as application/json only');
    expect(results).not.toContain('Request failed with status code');
  });

  it('Store Archetype ADL1.4 legge il sorgente ADL da un file', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Store Archetype ADL1.4');
    const fileInput = wrapper.find('input[type="file"]');
    expect(fileInput.exists()).toBe(true);
    expect(wrapper.text()).toContain('Choose ADL 1.4 File');

    const adl = 'archetype (adl_original_aql)\n(openEHR-EHR-CLUSTER.x.v1.0.0)';
    wrapper.vm.handleAdlFileUpload({
      target: { files: [fileNamed(adl, 'openEHR-EHR-CLUSTER.x.v1.0.0.adl', 'text/plain')] },
    });
    expect(await until(() => wrapper.vm.bodyText === adl)).toBe(true);
    await flush();

    // The file fills the textarea: what the user sees is what gets stored.
    expect(wrapper.find('textarea').element.value).toBe(adl);

    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledWith(
      'http://localhost:5000/archetype/adl14',
      { archetype: adl },
      expect.anything()
    );
  });

  it('Store Archetype ADL1.4 con un file vuoto lo dice e non chiama il backend', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Store Archetype ADL1.4');
    wrapper.vm.handleAdlFileUpload({ target: { files: [fileNamed('   ', 'empty.adl', 'text/plain')] } });
    expect(await until(() => wrapper.text().includes('is empty'))).toBe(true);
    await flush();

    expect(wrapper.text()).toContain('The file empty.adl is empty');
    expect(wrapper.vm.bodyText).toBe('');

    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).not.toHaveBeenCalled();
  });

  it('List Archetypes ADL1.4 non offre un file', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Archetypes ADL1.4');

    expect(wrapper.find('input[type="file"]').exists()).toBe(false);
  });

  it('Convert Archetype to ADL2.0 chiama GET /archetype/adl14/{id}/adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Convert Archetype to ADL2.0');
    await paramInput(wrapper, 'Archetype Id').setValue(ARCHETYPE_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/adl2'));
    expect(call[0]).toBe(`http://localhost:5000/archetype/adl14/${ARCHETYPE_ID}/adl2`);

    // the answer carries ADL source: it is laid out as one readable block per
    // root, with real line breaks, not as one escaped JSON line
    const results = wrapper.find('.results-content pre').text();
    expect(results).toContain(`=== ${ARCHETYPE_ID} ===`);
    expect(results).toContain('archetype (adl_version=2.0.6)\n\topenEHR-EHR-CLUSTER.x.v1');
    expect(results).toContain('=== structure ===');
    expect(results).not.toContain('\\n');
  });

  it('Delete Archetype ADL1.4 chiama DELETE sull id', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Delete Archetype ADL1.4');
    await paramInput(wrapper, 'Archetype Id').setValue(ARCHETYPE_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.delete.mock.calls.find(([url]) => url.includes('/archetype/'));
    expect(call[0]).toBe(`http://localhost:5000/archetype/adl14/${ARCHETYPE_ID}`);
  });

  it('Count Archetypes ADL2.0 chiama GET /archetype/adl2/count', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Count Archetypes ADL2.0');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/archetype/adl2/count'));
    expect(call[0]).toBe('http://localhost:5000/archetype/adl2/count');
  });

  it('archetype id mancante blocca il submit senza chiamate http', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    // the page reads the stored ids as it opens, to fill the dropdowns: only
    // what the submit itself does is of interest here
    axios.get.mockClear();
    await selectMethod(wrapper, 'Retrieve Archetype ADL1.4');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('Archetype Id is required');
    const archCalls = axios.get.mock.calls.filter(([url]) => url.includes('/archetype/'));
    expect(archCalls).toHaveLength(0);
  });

  it("Retrieve Archetype ADL1.4 offre gli id gia' conservati in una tendina", async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    // the list the server holds arrives as the page opens
    expect(axios.get.mock.calls.some(([url]) => url.includes('/archetype/adl14/list'))).toBe(true);
    await flush();

    await selectMethod(wrapper, 'Retrieve Archetype ADL1.4');
    await flush();

    const select = wrapper.find('.parameter-form select');
    expect(select.exists()).toBe(true);
    expect(select.findAll('option').map((o) => o.text())).toContain(ARCHETYPE_ID);

    await select.setValue(ARCHETYPE_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes(`/archetype/adl14/${ARCHETYPE_ID}`));
    expect(call).toBeTruthy();
    // the ADL source is shown as it came, not as escaped JSON
    expect(wrapper.find('.results-content pre').text()).toContain('archetype (adl_version=1.4)');
  });

  it('List Artefacts ADL2.0 chiama GET /archetype/artefact/adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Artefacts ADL2.0');
    await paramInput(wrapper, 'Offset').setValue('10');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.endsWith('/archetype/artefact/adl2'));
    expect(call[0]).toBe('http://localhost:5000/archetype/artefact/adl2');
    expect(call[1].params).toEqual({ offset: '10' });
  });

  it('Count Artefacts ADL2.0 chiama GET /archetype/artefact/adl2/count', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Count Artefacts ADL2.0');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/artefact/adl2/count'));
    expect(call[0]).toBe('http://localhost:5000/archetype/artefact/adl2/count');
  });

  it('Delete Artefact ADL2.0 chiama DELETE sull id', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Delete Artefact ADL2.0');
    await paramInput(wrapper, 'Artefact Id').setValue(ARCHETYPE_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.delete.mock.calls.find(([url]) => url.includes('/artefact/'));
    expect(call[0]).toBe(`http://localhost:5000/archetype/artefact/adl2/${ARCHETYPE_ID}`);
  });

  it('artefact id mancante blocca il submit senza chiamate http', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Delete Artefact ADL2.0');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('Artefact Id is required');
    const delCalls = axios.delete.mock.calls.filter(([url]) => url.includes('/archetype/'));
    expect(delCalls).toHaveLength(0);
  });

  it('Store Archetype ADL2.0 e Store Artefact ADL2.0 offrono file e sorgente', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    for (const label of ['Store Archetype ADL2.0', 'Store Artefact ADL2.0']) {
      await selectMethod(wrapper, label);

      expect(wrapper.find('input[type="file"]').exists()).toBe(true);
      expect(wrapper.text()).toContain('Choose ADL2.0 File');
      expect(wrapper.find('textarea').exists()).toBe(true);
    }
  });

  it('Store Archetype ADL2.0 posta il sorgente sull endpoint del template ADL2.0', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.post = vi.fn(async () => ({
      status: 200,
      data: { template: { template_id: ARCHETYPE_ID, status: 'success' } },
    }));
    const { wrapper } = makeWrapper();
    await flush();

    const source = 'archetype (adl_version=2.0.6)\n\topenEHR-EHR-CLUSTER.x.v1.0.0\n';
    await selectMethod(wrapper, 'Store Archetype ADL2.0');
    await wrapper.find('textarea').setValue(source);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    // the ADL 2.0 stores are the template ADL 2.0 insert: FerroEHR takes any
    // AOM2 artefact on that endpoint, the id comes from the artefact header
    expect(axios.post).toHaveBeenCalledWith(
      'http://localhost:5000/template/',
      { template: source },
      expect.objectContaining({ params: { adl: 'adl2' } })
    );
    expect(wrapper.text()).toContain(ARCHETYPE_ID);
  });

  it('Store Artefact ADL2.0 passa dallo stesso endpoint con adl=adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.post = vi.fn(async () => ({
      status: 200,
      data: { template: { template_id: ARCHETYPE_ID, status: 'success' } },
    }));
    const { wrapper } = makeWrapper();
    await flush();

    const source = 'archetype (adl_version=2.0.6)\n\topenEHR-EHR-COMPOSITION.report.v1.0.0\n';
    await selectMethod(wrapper, 'Store Artefact ADL2.0');
    await wrapper.find('textarea').setValue(source);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.post.mock.calls.find(([url]) => url.includes('/template/'));
    expect(call[1]).toEqual({ template: source });
    expect(call[2].params).toEqual({ adl: 'adl2' });
  });

  it('sorgente ADL2.0 mancante blocca i due store senza chiamate http', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    for (const label of ['Store Archetype ADL2.0', 'Store Artefact ADL2.0']) {
      await selectMethod(wrapper, label);
      await buttonByText(wrapper, 'Submit').trigger('click');
      await flush();

      expect(wrapper.text()).toContain('ADL2.0 Source is required');
    }
    expect(axios.post.mock.calls.filter(([url]) => url.includes('/template/'))).toHaveLength(0);
  });
});
