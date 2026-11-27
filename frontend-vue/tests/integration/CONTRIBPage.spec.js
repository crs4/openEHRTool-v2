import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import CONTRIBPage from '@/views/CONTRIBPage.vue';
import { makeRouter, blankRoutes, resetStorage, flush } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
];

const EHR_ID = '56e46cce-d8c9-4db8-940b-ee3db170a646';

function responseFor(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  if (url.includes('/template/templates')) return { status: 200, data: { template: [] } };
  return { status: 200, data: { contributions: [{ contributionId: 'c-1' }] } };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/contribution', name: 'contribution', component: CONTRIBPage, meta: { sidebarIndex: 7 } },
  ]);
  const wrapper = mount(CONTRIBPage, {
    global: { plugins: [router] },
  });
  router.push('/contribution');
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

describe('CONTRIBPage: lista contribution (integrazione)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url, config = {}) => responseFor(url));
    axios.post = vi.fn(async () => ({ status: 200, data: { contribution: {} } }));
  });

  it('List Contributions compare solo con sessione ferroehr', async () => {
    const ehrbase = makeWrapper();
    await flush();
    expect(buttonByText(ehrbase.wrapper, 'List Contributions')).toBeFalsy();

    localStorage.setItem('platform', 'ferroehr');
    const ferroehr = makeWrapper();
    await flush();
    expect(buttonByText(ferroehr.wrapper, 'List Contributions')).toBeTruthy();
  });

  it('List Contributions chiama GET /contribution/list con ehrid', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Contributions');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/contribution/list'));
    expect(call[0]).toBe('http://localhost:5000/contribution/list');
    expect(call[1].params).toEqual({ ehrid: EHR_ID });
  });

  it('Offset e Fetch vengono passati solo se compilati', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Contributions');
    await paramInput(wrapper, 'EHRid').setValue(EHR_ID);
    await paramInput(wrapper, 'Offset').setValue('10');
    await paramInput(wrapper, 'Fetch').setValue('5');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/contribution/list'));
    expect(call[1].params).toEqual({ ehrid: EHR_ID, offset: '10', fetch: '5' });
  });

  it('EHRid mancante blocca il submit senza chiamate http', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Contributions');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('EHRid is required');
    const listCalls = axios.get.mock.calls.filter(([url]) => url.includes('/contribution/list'));
    expect(listCalls).toHaveLength(0);
  });
});
