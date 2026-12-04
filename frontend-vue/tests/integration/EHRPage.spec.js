import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import EHRPage from '@/views/EHRPage.vue';
import { makeRouter, blankRoutes, resetStorage, flush, fileNamed, until } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
];

const EHR_ID = '56e46cce-d8c9-4db8-940b-ee3db170a646';
const STATUS_ID = '123e4567-e89b-12d3-a456-426614174000::local.ferroehr.org::1';
const DIRECTORY_VID = '56e46cce-d8c9-4db8-940b-ee3db170a646::ferroehr.local::1';

function responseFor(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  return { status: 200, data: { tags: { ccv: [] } } };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/ehr', name: 'ehr', component: EHRPage, meta: { sidebarIndex: 2 } },
  ]);
  const wrapper = mount(EHRPage, {
    global: { plugins: [router] },
  });
  router.push('/ehr');
  return { wrapper, router };
}

function buttonByText(wrapper, label) {
  return wrapper.findAll('button').find((b) => b.text() === label);
}

async function showAllMethods(wrapper) {
  await wrapper.setData({ methodType: 'All', onwhat: 'All' });
  await flush();
}

async function selectMethod(wrapper, label) {
  await showAllMethods(wrapper);
  await buttonByText(wrapper, label).trigger('click');
  await flush();
}

function paramInput(wrapper, label)
  {
  const group = wrapper.findAll('.form-group').find((g) => {
    const l = g.find('label');
    return l && l.text().startsWith(label);
  });
  return group && group.find('input, select, textarea');
}

async function fillParam(wrapper, label, value) {
  const input = paramInput(wrapper, label);
  expect(input).toBeTruthy();
  await input.setValue(value);
}

describe('EHRPage: tag EHR ed ehr_status (integrazione)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url) => responseFor(url));
    axios.put = vi.fn(async () => ({ status: 200, data: { tags: { ccv: [] } } }));
    axios.delete = vi.fn(async () => ({ status: 200, data: { tags: {} } }));
  });

  it('i metodi tags: ehr_status su entrambe le piattaforme, EHR solo ferroehr', async () => {
    const ehrbase = makeWrapper();
    await flush();
    await showAllMethods(ehrbase.wrapper);
    expect(buttonByText(ehrbase.wrapper, 'Retrieve EHR Tags')).toBeFalsy();
    expect(buttonByText(ehrbase.wrapper, 'Retrieve EHRStatus Tags')).toBeTruthy();
    expect(buttonByText(ehrbase.wrapper, 'Replace EHRStatus Tags')).toBeTruthy();
    expect(buttonByText(ehrbase.wrapper, 'Delete EHRStatus Tag')).toBeTruthy();

    localStorage.setItem('platform', 'ferroehr');
    const ferroehr = makeWrapper();
    await flush();
    await showAllMethods(ferroehr.wrapper);
    expect(buttonByText(ferroehr.wrapper, 'Retrieve EHR Tags')).toBeTruthy();
    expect(buttonByText(ferroehr.wrapper, 'Retrieve EHRStatus Tags')).toBeTruthy();
    expect(buttonByText(ferroehr.wrapper, 'Replace EHRStatus Tags')).toBeTruthy();
    expect(buttonByText(ferroehr.wrapper, 'Delete EHRStatus Tag')).toBeTruthy();
  });

  it('Retrieve EHRStatus Tags funziona anche con sessione ehrbase', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await showAllMethods(wrapper);

    await selectMethod(wrapper, 'Retrieve EHRStatus Tags');
    await fillParam(wrapper, 'EHRid', EHR_ID);
    await fillParam(wrapper, 'EHRStatus Id', STATUS_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const url = axios.get.mock.calls.map((c) => c[0]).find((u) => u.includes('/ehrstatus/tags'));
    expect(url).toBeTruthy();
    expect(url).toContain(`/ehr/${EHR_ID}/ehrstatus/tags`);
    expect(url).toContain(`statusid=${encodeURIComponent(STATUS_ID)}`);
  });

  it('Retrieve EHR Tags chiama GET /ehr/{id}/tags con i filtri compilati', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve EHR Tags');
    await fillParam(wrapper, 'EHRid', EHR_ID);
    await fillParam(wrapper, 'Tag Key (optional)', 'ccv');
    await fillParam(wrapper, 'Tag Target Path (optional)', '/context');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const url = axios.get.mock.calls.map((c) => c[0]).find((u) => u.includes(`/ehr/${EHR_ID}/tags`));
    expect(url).toBeTruthy();
    expect(url).toContain('tag_key=ccv');
    expect(url).toContain('tag_target_path=%2Fcontext');
    expect(url).not.toContain('tag_value');
  });

  it('Retrieve EHRStatus Tags chiama GET /ehr/{id}/ehrstatus/tags?statusid', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve EHRStatus Tags');
    await fillParam(wrapper, 'EHRid', EHR_ID);
    await fillParam(wrapper, 'EHRStatus Id', STATUS_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const url = axios.get.mock.calls.map((c) => c[0]).find((u) => u.includes('/ehrstatus/tags'));
    expect(url).toBeTruthy();
    expect(url).toContain(`statusid=${encodeURIComponent(STATUS_ID)}`);
  });

  it('Replace EHRStatus Tags chiama PUT con il body tags', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Replace EHRStatus Tags');
    await fillParam(wrapper, 'EHRid', EHR_ID);
    await fillParam(wrapper, 'EHRStatus Id', STATUS_ID);
    await fillParam(wrapper, 'Tags JSON', '{"ccv": []}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put).toHaveBeenCalledTimes(1);
    const [url, body] = axios.put.mock.calls[0];
    expect(url).toContain(`/ehr/${EHR_ID}/ehrstatus/tags`);
    expect(body).toEqual({ tags: '{"ccv": []}' });
  });

  it('Replace EHRStatus Tags senza body mostra un errore e non chiama PUT', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Replace EHRStatus Tags');
    await fillParam(wrapper, 'EHRid', EHR_ID);
    await fillParam(wrapper, 'EHRStatus Id', STATUS_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain('Tags JSON is required');
  });

  it('Replace EHRStatus Tags legge i tags da un file e li manda cosi come sono', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Replace EHRStatus Tags');
    await fillParam(wrapper, 'EHRid', EHR_ID);
    await fillParam(wrapper, 'EHRStatus Id', STATUS_ID);

    const fileInput = wrapper.find('input[type="file"]');
    expect(fileInput.exists()).toBe(true);
    expect(wrapper.text()).toContain('Choose Tags File');

    const tags = '{"ccv": [{"uid": "u1", "code": {"value": "x"}}]}';
    wrapper.vm.handleFileChosen({ target: { files: [fileNamed(tags)] } });
    expect(await until(() => wrapper.vm.bodyText === tags)).toBe(true);
    await flush();

    // The file fills the textarea: what the user sees is what gets sent.
    expect(paramInput(wrapper, 'Tags JSON').element.value).toBe(tags);

    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put).toHaveBeenCalledTimes(1);
    const [url, body] = axios.put.mock.calls[0];
    expect(url).toContain(`/ehr/${EHR_ID}/ehrstatus/tags`);
    expect(body).toEqual({ tags });
  });

  it('Replace EHRStatus Tags con un file che non e JSON si ferma prima di chiamare PUT', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Replace EHRStatus Tags');
    wrapper.vm.handleFileChosen({ target: { files: [fileNamed('{"ccv": [', 'tags.json')] } });
    expect(await until(() => wrapper.text().includes('not valid JSON'))).toBe(true);
    await flush();

    expect(wrapper.text()).toContain('The tags file is not valid JSON');
    expect(wrapper.vm.bodyText).toBe('');

    await fillParam(wrapper, 'EHRid', EHR_ID);
    await fillParam(wrapper, 'EHRStatus Id', STATUS_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put).not.toHaveBeenCalled();
  });

  it('Retrieve EHRStatus Tags non offre un file: i tags si leggono e basta', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve EHRStatus Tags');

    expect(wrapper.find('input[type="file"]').exists()).toBe(false);
    expect(wrapper.find('textarea').exists()).toBe(false);
  });

  it('Delete EHRStatus Tag chiama DELETE /ehr/{id}/ehrstatus/tags/{key}', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Delete EHRStatus Tag');
    await fillParam(wrapper, 'EHRid', EHR_ID);
    await fillParam(wrapper, 'EHRStatus Id', STATUS_ID);
    await fillParam(wrapper, 'Tag Key', 'ccv');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.delete).toHaveBeenCalledTimes(1);
    const url = axios.delete.mock.calls[0][0];
    expect(url).toContain(`/ehr/${EHR_ID}/ehrstatus/tags/ccv`);
    expect(url).toContain(`statusid=${encodeURIComponent(STATUS_ID)}`);
  });

  it('Delete Directory/Folder invia directoryversionedId come query param', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Delete Directory/Folder');
    await fillParam(wrapper, 'EHRid', EHR_ID);
    await fillParam(wrapper, 'Directory folder versioned id', DIRECTORY_VID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.delete).toHaveBeenCalledTimes(1);
    const [url, config] = axios.delete.mock.calls[0];
    expect(url).toContain(`/ehr/${EHR_ID}/directory`);
    expect(config.params).toEqual({ directoryversionedId: DIRECTORY_VID });
  });

  it("l'icona del popup degli EHR resta verde finché il popup è aperto", async () => {
    const { wrapper } = makeWrapper();
    await flush();

    const icon = () => wrapper.findAll('.rsidebar li')[0];
    expect(icon().classes()).not.toContain('active');

    await icon().trigger('click');
    await flush();

    expect(icon().classes()).toContain('active');
    expect(wrapper.find('.modal h2').text()).toBe('Stored EHRs:');

    // il popup non ha pulsante: lo richiude lo stesso click che lo apre
    await icon().trigger('click');
    await flush();

    expect(icon().classes()).not.toContain('active');
  });
});
