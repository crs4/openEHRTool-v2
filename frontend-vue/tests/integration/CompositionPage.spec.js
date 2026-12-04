import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import CompositionPage from '@/views/CompositionPage.vue';
import { makeRouter, blankRoutes, resetStorage, flush, httpError, fileNamed, until } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
];

const EHR_ID = '56e46cce-d8c9-4db8-940b-ee3db170a646';
const COMP_ID = 'afe46cce-88c1-1bf5-9993-ee11b170a710';

function responseFor(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  if (url.includes('/template/templates')) {
    return { status: 200, data: { template: [{ template_id: 'cardio' }] } };
  }
  if (url.includes('/composition/example')) {
    return { status: 200, data: { composition: { context: {} } } };
  }
  return { status: 200, data: { tags: { ccv: '1' } } };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/composition', name: 'composition', component: CompositionPage, meta: { sidebarIndex: 4 } },
  ]);
  const wrapper = mount(CompositionPage, {
    global: { plugins: [router] },
  });
  router.push('/composition');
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

describe('CompositionPage: item tags ed example ADL2 (FerroEHR)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url) => responseFor(url));
    axios.post = vi.fn(async () => ({ status: 200, data: { composition: {} } }));
    axios.put = vi.fn(async () => ({ status: 200, data: { tags: { ccv: '2' } } }));
    axios.delete = vi.fn(async () => ({ status: 200, data: { tags: {} } }));
  });

  it('con sessione ferroehr aggiunge i metodi item tags', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    wrapper.vm.methodType = 'All';
    await flush();

    expect(buttonByText(wrapper, 'Retrieve Composition Tags')).toBeTruthy();
    expect(buttonByText(wrapper, 'Replace Composition Tags')).toBeTruthy();
    expect(buttonByText(wrapper, 'Delete Composition Tag')).toBeTruthy();
  });

  it('con sessione ehrbase i metodi item tags compaiono comunque', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    wrapper.vm.methodType = 'All';
    await flush();

    // EHRbase serve gli item tag dalla sua experimental Item Tag API
    expect(buttonByText(wrapper, 'Retrieve Composition Tags')).toBeTruthy();
    expect(buttonByText(wrapper, 'Replace Composition Tags')).toBeTruthy();
    expect(buttonByText(wrapper, 'Delete Composition Tag')).toBeTruthy();
  });

  it('Retrieve Composition Tags funziona anche con sessione ehrbase', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Composition Tags');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Composition id').setValue(COMP_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes(`/composition/${COMP_ID}/tags`));
    expect(call[0]).toBe(`http://localhost:5000/composition/${COMP_ID}/tags`);
    expect(call[1].params).toEqual({ ehrid: EHR_ID });
  });

  it('Retrieve Composition Tags chiama GET /composition/{id}/tags con ehrid', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Composition Tags');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Composition id').setValue(COMP_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes(`/composition/${COMP_ID}/tags`));
    expect(call[0]).toBe(`http://localhost:5000/composition/${COMP_ID}/tags`);
    expect(call[1].params).toEqual({ ehrid: EHR_ID });
  });

  it('Replace Composition Tags posta il JSON dei tags', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    wrapper.vm.methodType = 'All';
    await flush();

    await selectMethod(wrapper, 'Replace Composition Tags');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Composition id').setValue(COMP_ID);
    await wrapper.find('textarea').setValue('{"ccv": "2"}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put).toHaveBeenCalledWith(
      `http://localhost:5000/composition/${COMP_ID}/tags`,
      { tags: '{"ccv": "2"}' },
      expect.objectContaining({ params: { ehrid: EHR_ID } })
    );
  });

  it('Replace Composition Tags legge i tags da un file e li manda cosi come sono', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    wrapper.vm.methodType = 'All';
    await flush();

    await selectMethod(wrapper, 'Replace Composition Tags');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Composition id').setValue(COMP_ID);

    const fileInput = wrapper.find('input[type="file"]');
    expect(fileInput.exists()).toBe(true);
    expect(wrapper.text()).toContain('Choose Tags File');

    const tags = '{"ccv": [{"uid": "u1", "code": {"value": "x"}}]}';
    wrapper.vm.handleFileChosen({ target: { files: [fileNamed(tags)] } });
    expect(await until(() => wrapper.vm.bodyText === tags)).toBe(true);
    await flush();

    // The file fills the textarea: what the user sees is what gets sent.
    expect(wrapper.find('textarea').element.value).toBe(tags);

    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put).toHaveBeenCalledWith(
      `http://localhost:5000/composition/${COMP_ID}/tags`,
      { tags },
      expect.objectContaining({ params: { ehrid: EHR_ID } })
    );
  });

  it('Replace Composition Tags con un file che non e JSON si ferma prima di chiamare PUT', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    wrapper.vm.methodType = 'All';
    await flush();

    await selectMethod(wrapper, 'Replace Composition Tags');
    wrapper.vm.handleFileChosen({ target: { files: [fileNamed('{"ccv": [', 'tags.json')] } });
    expect(await until(() => wrapper.text().includes('not valid JSON'))).toBe(true);
    await flush();

    expect(wrapper.text()).toContain('The tags file is not valid JSON');
    expect(wrapper.vm.bodyText).toBe('');

    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Composition id').setValue(COMP_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put).not.toHaveBeenCalled();
  });

  it('Delete Composition Tag non offre un file: la tag key si scrive e basta', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    wrapper.vm.methodType = 'All';
    await flush();

    await selectMethod(wrapper, 'Delete Composition Tag');

    expect(wrapper.find('input[type="file"]').exists()).toBe(false);
  });

  it('Delete Composition Tag chiama DELETE con la tag key', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    wrapper.vm.methodType = 'All';
    await flush();

    await selectMethod(wrapper, 'Delete Composition Tag');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Composition id').setValue(COMP_ID);
    await paramInput(wrapper, 'Tag Key').setValue('ccv');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.delete.mock.calls.find(([url]) => url.includes('/tags/'));
    expect(call[0]).toBe(`http://localhost:5000/composition/${COMP_ID}/tags/ccv`);
  });

  it('example composition su ferroehr offre la scelta ADL e passa adl=adl2', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Example Composition');
    const adlRadio = wrapper.vm.currentRadioParams.find((r) => r.label === 'Template ADL');
    expect(adlRadio).toBeTruthy();
    adlRadio.selected = 'Adl2.0';

    await paramInput(wrapper, 'Template Name').setValue('cardio');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/composition/example'));
    expect(call[1].params).toEqual({ templateid: 'cardio', format: 'FLAT', adl: 'adl2' });
  });

  it('example composition su ehrbase non offre la scelta ADL', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Example Composition');
    expect(wrapper.vm.currentRadioParams.find((r) => r.label === 'Template ADL')).toBeFalsy();

    await paramInput(wrapper, 'Template Name').setValue('cardio');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/composition/example'));
    expect(call[1].params.adl).toBe('adl1.4');
  });

  it('Retrieve Composition su ferroehr offre il menu dei template e passa templateid', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Composition');
    // la lista dei template deve arrivare da sola, col cambio metodo
    expect(wrapper.vm.templateNames).toEqual(['cardio']);

    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Composition id/Composition versioned id').setValue(COMP_ID);
    await paramInput(wrapper, 'Template Name').setValue('cardio');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(
      ([url]) => url === `http://localhost:5000/composition/${COMP_ID}`
    );
    expect(call[1].params).toEqual({
      ehrid: EHR_ID,
      format: 'FLAT',
      templateid: 'cardio',
    });
  });

  it('Retrieve Composition su ehrbase non chiede il template', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Composition');
    expect(wrapper.vm.currentParams.some((p) => p.label === 'Template Name')).toBe(false);

    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Composition id/Composition versioned id').setValue(COMP_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(
      ([url]) => url === `http://localhost:5000/composition/${COMP_ID}`
    );
    expect(call[1].params.templateid).toBeUndefined();
  });

  it('Retrieve Composition: un 400 mostra il motivo, non una schermata vuota', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async (url) => {
      if (url.includes(`/composition/${COMP_ID}`)) {
        throw httpError(400, {
          composition: {
            status_code: 400,
            detail: 'templateid is required for flat compositions on FerroEHR',
          },
        });
      }
      return responseFor(url);
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Composition');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Composition id/Composition versioned id').setValue(COMP_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.vm.results).toContain('templateid is required for flat compositions');
    expect(wrapper.find('pre').text()).toContain('templateid is required');
  });
});
