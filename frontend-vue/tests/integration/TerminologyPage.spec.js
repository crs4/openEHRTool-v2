import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import TerminologyPage from '@/views/TerminologyPage.vue';
import { makeRouter, blankRoutes, resetStorage, flush } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
  '/archetype', '/terminology',
];

function responseFor(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  return { status: 200, data: { terminologies: ['openehr'], terminology: { id: 'openehr' } } };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/terminology', name: 'terminology', component: TerminologyPage, meta: { sidebarIndex: 12 } },
  ]);
  const wrapper = mount(TerminologyPage, {
    global: { plugins: [router] },
  });
  router.push('/terminology');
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

describe('TerminologyPage (integrazione)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('platform', 'ferroehr');
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url, config = {}) => responseFor(url));
  });

  it('mostra i metodi terminology solo con sessione ferroehr', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'List Terminologies')).toBeTruthy();
    expect(buttonByText(wrapper, 'Subsumption Test')).toBeTruthy();
    expect(buttonByText(wrapper, 'Validate Value Set Code')).toBeTruthy();
  });

  it('con sessione ehrbase mostra l avviso e nessun metodo', async () => {
    localStorage.removeItem('platform');
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'List Terminologies')).toBeFalsy();
    expect(wrapper.text()).toContain('only supported on FerroEHR');
  });

  it('List Terminologies chiama GET /terminology/list', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Terminologies');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/terminology/list'));
    expect(call[0]).toBe('http://localhost:5000/terminology/list');
  });

  it('Retrieve Term passa at_date solo se compilato', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Term');
    await paramInput(wrapper, 'Terminology Id').setValue('openehr');
    await paramInput(wrapper, 'Code').setValue('at0001');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/term/'));
    expect(call[0]).toBe('http://localhost:5000/terminology/openehr/term/at0001');
    expect(call[1].params).toEqual({});
  });

  it('Subsumption Test passa ref_code e candidate', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Subsumption Test');
    await paramInput(wrapper, 'Terminology Id').setValue('openehr');
    await paramInput(wrapper, 'Ref Code').setValue('at0002');
    await paramInput(wrapper, 'Candidate Code').setValue('at0003');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/subsumes'));
    expect(call[0]).toBe('http://localhost:5000/terminology/openehr/subsumes');
    expect(call[1].params).toEqual({ ref_code: 'at0002', candidate: 'at0003' });
  });

  it('Validate Value Set Code chiama la rotta validate con candidate_code', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Validate Value Set Code');
    await paramInput(wrapper, 'Terminology Id').setValue('openehr');
    await paramInput(wrapper, 'Value Set Id').setValue('vs0001');
    await paramInput(wrapper, 'Candidate Code').setValue('at0001');
    await paramInput(wrapper, 'At Date').setValue('2024-01-01');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/validate'));
    expect(call[0]).toBe('http://localhost:5000/terminology/openehr/value_set/vs0001/validate');
    expect(call[1].params).toEqual({ candidate_code: 'at0001', at_date: '2024-01-01' });
  });

  it('terminology id mancante blocca il submit senza chiamate http', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Terminology');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('Terminology Id is required');
    const termCalls = axios.get.mock.calls.filter(([url]) => url.includes('/terminology/'));
    expect(termCalls).toHaveLength(0);
  });
});
