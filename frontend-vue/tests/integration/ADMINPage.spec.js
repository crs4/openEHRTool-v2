import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import ADMINPage from '@/views/ADMINPage.vue';
import { makeRouter, blankRoutes, resetStorage, flush } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
  '/archetype', '/terminology', '/message',
];

const EHR_ID = '56e46cce-d8c9-4db8-940b-ee3db170a646';
const PARTY_ID = '0c6a65d6-a5b1-4a7a-9d1c-3f2b1a6e7d10';

function responseFor(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  if (url.includes('/template/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/query/query')) return { status: 200, data: { queries: [] } };
  if (url.includes('/query/')) return { status: 200, data: { query: '' } };
  if (url.includes('/admin/status')) return { status: 200, data: { status: 'ok' } };
  if (url.includes('/count')) return { status: 200, data: { count: '42' } };
  if (url.includes('/report/')) return { status: 200, data: { report: { contributions: [] } } };
  if (url.includes('/admin/')) return { status: 200, data: { mark: { delay: 'P30D' } } };
  return { status: 200, data: {} };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/admin', name: 'admin', component: ADMINPage, meta: { sidebarIndex: 8 } },
  ]);
  const wrapper = mount(ADMINPage, {
    global: { plugins: [router] },
  });
  router.push('/admin');
  return { wrapper, router };
}

function buttonByText(wrapper, label) {
  return wrapper.findAll('button').find((b) => b.text() === label);
}

async function selectMethod(wrapper, label) {
  await buttonByText(wrapper, label).trigger('click');
  await flush();
}

async function setFilters(wrapper, { methodType = 'All', onwhat = 'All' }) {
  await wrapper.setData({ methodType, onwhat });
  await flush();
}

function paramInput(wrapper, label) {
  const group = wrapper.findAll('.form-group').find((g) => {
    const l = g.find('label');
    return l && l.text().startsWith(label);
  });
  return group && group.find('input, select, textarea');
}

describe('ADMINPage admin extensions (integration)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url) => responseFor(url));
    axios.post = vi.fn(async () => ({ status: 200, data: { mark: { action: 'Restriction set' } } }));
    axios.put = vi.fn(async () => ({ status: 200, data: { mark: { action: 'Retention policy set' } } }));
    axios.delete = vi.fn(async () => ({ status: 200, data: { party: { party: 'ok' } } }));
  });

  it('con sessione ferroehr mostra i metodi admin extensions', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'All' });

    expect(buttonByText(wrapper, 'Delete Party')).toBeTruthy();
    expect(buttonByText(wrapper, 'Retrieve Composition Version Count')).toBeTruthy();
    expect(buttonByText(wrapper, 'Set Restriction')).toBeTruthy();
    expect(buttonByText(wrapper, 'Dump EHRs')).toBeTruthy();
  });

  it('con sessione ehrbase non mostra i metodi admin extensions', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'All' });

    expect(buttonByText(wrapper, 'Delete Party')).toBeFalsy();
    expect(buttonByText(wrapper, 'Dump EHRs')).toBeFalsy();
    // i metodi classici restano visibili
    expect(buttonByText(wrapper, 'Delete EHR')).toBeTruthy();
  });

  it('i metodi merge non sono più proposti su nessuna piattaforma', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'All' });

    expect(buttonByText(wrapper, 'Merge source EHR into target EHR')).toBeFalsy();
    expect(buttonByText(wrapper, 'Retrieve target EHR')).toBeFalsy();
    expect(buttonByText(wrapper, 'Retrieve merging status of source EHR/target EHR')).toBeFalsy();
    expect(buttonByText(wrapper, 'Retrieve merging details')).toBeFalsy();
  });

  it('Update EHR chiama PUT /admin/ehr/{id}', async () => {
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'Put', onwhat: 'ehr' });

    await selectMethod(wrapper, 'Update EHR');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.put.mock.calls.find(([url]) => url.includes('/admin/ehr/'));
    expect(call[0]).toBe(`http://localhost:5000/admin/ehr/${EHR_ID}`);
  });

  it('il filtro onwhat report mostra solo i metodi report', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'report' });

    expect(buttonByText(wrapper, 'Retrieve Contribution Report')).toBeTruthy();
    expect(buttonByText(wrapper, 'Set Restriction')).toBeFalsy();
  });

  it('Delete Party chiama DELETE /admin/party/{id}', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'Del', onwhat: 'party' });

    await selectMethod(wrapper, 'Delete Party');
    await paramInput(wrapper, 'Party id').setValue(PARTY_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.delete.mock.calls.find(([url]) => url.includes('/admin/party/'));
    expect(call[0]).toBe(`http://localhost:5000/admin/party/${PARTY_ID}`);
  });

  it('Retrieve Composition Version Count passa i filtri opzionali', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'report' });

    await selectMethod(wrapper, 'Retrieve Composition Version Count');
    await paramInput(wrapper, 'Service').setValue('openEHR Tool');
    await paramInput(wrapper, 'Time interval').setValue('2024-01-01/2024-02-01');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/admin/report/'));
    expect(call[0]).toBe('http://localhost:5000/admin/report/composition_version/count');
    expect(call[1].params).toEqual({
      a_service: 'openEHR Tool',
      time_interval: '2024-01-01/2024-02-01',
    });
  });

  it('Retrieve Access Delay passa ehr_id come query param', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'marks' });

    await selectMethod(wrapper, 'Retrieve Access Delay');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/admin/access-delay'));
    expect(call[0]).toBe('http://localhost:5000/admin/access-delay');
    expect(call[1].params).toEqual({ ehr_id: EHR_ID });
  });

  it('Set Restriction posta il body JSON', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'marks' });

    await selectMethod(wrapper, 'Set Restriction');
    await wrapper.find('textarea').setValue('{"ehr_id": "x"}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledWith(
      'http://localhost:5000/admin/restriction',
      { body: '{"ehr_id": "x"}' },
      expect.anything()
    );
  });

  it('Set Restriction senza body non chiama il backend', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'marks' });

    await selectMethod(wrapper, 'Set Restriction');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const called = axios.post.mock.calls.some(([url]) => url.includes('/admin/restriction'));
    expect(called).toBe(false);
    expect(wrapper.text()).toContain('JSON body');
  });

  it('Set Retention Policy usa PUT /admin/retention/policy', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'marks' });

    await selectMethod(wrapper, 'Set Retention Policy');
    await wrapper.find('textarea').setValue('{"policy": "10y"}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put).toHaveBeenCalledWith(
      'http://localhost:5000/admin/retention/policy',
      { body: '{"policy": "10y"}' },
      expect.anything()
    );
  });

  it('Dump EHRs posta il body di selezione', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();
    await setFilters(wrapper, { methodType: 'All', onwhat: 'dump' });

    await selectMethod(wrapper, 'Dump EHRs');
    await wrapper.find('textarea').setValue('{"ehrs": []}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledWith(
      'http://localhost:5000/admin/dump',
      { body: '{"ehrs": []}' },
      expect.anything()
    );
  });
});
