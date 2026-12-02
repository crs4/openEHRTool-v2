import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import ArchetypePage from '@/views/ArchetypePage.vue';
import { makeRouter, blankRoutes, resetStorage, flush, fileNamed, until } from '../support';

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
    axios.get = vi.fn(async (url, config = {}) => responseFor(url));
    axios.post = vi.fn(async () => ({ status: 200, data: { archetype: {}, archetypeid: ARCHETYPE_ID } }));
    axios.delete = vi.fn(async () => ({ status: 200, data: { archetype: {} } }));
  });

  it('mostra i metodi archetype solo con sessione ferroehr', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'List Archetypes ADL1.4')).toBeTruthy();
    expect(buttonByText(wrapper, 'Store Archetype ADL1.4')).toBeTruthy();
    expect(buttonByText(wrapper, 'Count Archetypes ADL2')).toBeTruthy();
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

    const call = axios.get.mock.calls.find(([url]) => url.includes('/archetype/adl14/list'));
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

  it('Convert Archetype to ADL2 chiama GET /archetype/adl14/{id}/adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Convert Archetype to ADL2');
    await paramInput(wrapper, 'Archetype Id').setValue(ARCHETYPE_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/adl2'));
    expect(call[0]).toBe(`http://localhost:5000/archetype/adl14/${ARCHETYPE_ID}/adl2`);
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

  it('Count Archetypes ADL2 chiama GET /archetype/adl2/count', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Count Archetypes ADL2');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/archetype/adl2/count'));
    expect(call[0]).toBe('http://localhost:5000/archetype/adl2/count');
  });

  it('archetype id mancante blocca il submit senza chiamate http', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Archetype ADL1.4');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('Archetype Id is required');
    const archCalls = axios.get.mock.calls.filter(([url]) => url.includes('/archetype/'));
    expect(archCalls).toHaveLength(0);
  });

  it('List Artefacts ADL2 chiama GET /archetype/artefact/adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Artefacts ADL2');
    await paramInput(wrapper, 'Offset').setValue('10');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.endsWith('/archetype/artefact/adl2'));
    expect(call[0]).toBe('http://localhost:5000/archetype/artefact/adl2');
    expect(call[1].params).toEqual({ offset: '10' });
  });

  it('Count Artefacts ADL2 chiama GET /archetype/artefact/adl2/count', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Count Artefacts ADL2');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/artefact/adl2/count'));
    expect(call[0]).toBe('http://localhost:5000/archetype/artefact/adl2/count');
  });

  it('Delete Artefact ADL2 chiama DELETE sull id', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Delete Artefact ADL2');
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

    await selectMethod(wrapper, 'Delete Artefact ADL2');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('Artefact Id is required');
    const delCalls = axios.delete.mock.calls.filter(([url]) => url.includes('/archetype/'));
    expect(delCalls).toHaveLength(0);
  });
});
