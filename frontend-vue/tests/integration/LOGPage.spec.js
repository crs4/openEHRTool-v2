import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import LOGPage from '@/views/LOGPage.vue';
import { makeRouter, blankRoutes, resetStorage, flush, httpError } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log',
];

function sidebarResponse(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [{ template_id: 'tpl1', created_timestamp: 't' }] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: ['c1'] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [{ name: 'q1', version: '1', saved: 's' }] } };
  return { status: 200, data: {} };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/log', name: 'log', component: LOGPage, meta: { sidebarIndex: 9 } },
  ]);
  const wrapper = mount(LOGPage, { global: { plugins: [router] } });
  router.push('/log');
  return { wrapper, router };
}

function mockAxiosDefault() {
  axios.get = vi.fn(async (url) => sidebarResponse(url));
  axios.delete = vi.fn(async () => ({ status: 200, data: { log: [] } }));
}

describe('LOGPage (integration)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    mockAxiosDefault();
  });

  it('al mount carica i dati sidebar e il log con i filtri di default', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    const logCall = axios.get.mock.calls.find(([url]) => url.endsWith('/log'));
    expect(logCall).toBeDefined();
    expect(logCall[1].params).toEqual({
      methodType: 'All',
      onwhat: 'All',
      outcome: 'All',
      order: 'oldest',
      customsearch: '',
    });
    expect(wrapper.vm.resultsOK).toBe(true);
    expect(wrapper.vm.isLoading).toBe(false);
  });

  it('le chiamate sidebar passano il timeout nella config (regressione: 3o arg ignorato)', async () => {
    makeWrapper();
    await flush();

    for (const [url, config] of axios.get.mock.calls) {
      if (url.includes('/rsidebar/')) {
        expect(config, `timeout mancante su ${url}`).toBeDefined();
        expect(config.timeout).toBe(2000000);
      }
    }
  });

  it('fetchlog con filtri personalizzati li inoltra alla richiesta', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    wrapper.vm.methodType = 'GET';
    wrapper.vm.outcome = 'Failure';
    wrapper.vm.order = 'newest';
    wrapper.vm.customsearch = 'ehr';
    await wrapper.vm.fetchlog();
    await flush();

    const last = axios.get.mock.calls.filter(([url]) => url.endsWith('/log')).pop();
    expect(last[1].params).toEqual({
      methodType: 'GET',
      onwhat: 'All',
      outcome: 'Failure',
      order: 'newest',
      customsearch: 'ehr',
    });
  });

  it('ResetFilter riporta i filtri ai valori di default', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    wrapper.vm.methodType = 'POST';
    wrapper.vm.customsearch = 'x';
    wrapper.vm.ResetFilter();
    expect(wrapper.vm.methodType).toBe('All');
    expect(wrapper.vm.customsearch).toBe('');
    expect(wrapper.vm.order).toBe('oldest');
  });

  it('DeleteLog chiama DELETE /log e aggiorna i risultati', async () => {
    axios.delete = vi.fn(async () => ({ status: 200, data: { log: ['rimosso'] } }));
    const { wrapper } = makeWrapper();
    await flush();

    await wrapper.vm.DeleteLog();
    await flush();

    expect(axios.delete).toHaveBeenCalledTimes(1);
    const [url, config] = axios.delete.mock.calls[0];
    expect(url).toBe('http://localhost:5000/log');
    expect(config.headers.Authorization).toBe('Bearer tok-1');
    expect(wrapper.vm.results).toEqual(['rimosso']);
  });

  it('un 401 sul log esegue il logout e reindirizza a /login', async () => {
    axios.get = vi.fn(async (url) => {
      if (url.endsWith('/log')) throw httpError(401, { detail: 'Unauthorized' });
      return sidebarResponse(url);
    });
    const { wrapper, router } = makeWrapper();
    await flush();
    await router.isReady();

    expect(localStorage.getItem('authToken')).toBeNull();
    expect(router.currentRoute.value.path).toBe('/login');
  });

  it('un 400 sul log non finisce nel ramo 402-500 (regressione confronto a catena)', async () => {
    axios.get = vi.fn(async (url) => {
      if (url.endsWith('/log')) throw httpError(400, { detail: 'Bad request' });
      return sidebarResponse(url);
    });
    const { wrapper } = makeWrapper();
    await flush();

    // Status fuori dall'intervallo 402-500 deve cadere nel ramo di fallback,
    // non assegnare direttamente error.response.data a results.
    expect(wrapper.vm.results).toEqual({
      status: 500,
      message: 'An unexpected error occurred 400',
    });
  });

  it('un 500 sul log mostra il payload d’errore', async () => {
    axios.get = vi.fn(async (url) => {
      if (url.endsWith('/log')) throw httpError(500, { detail: 'Server error during log' });
      return sidebarResponse(url);
    });
    const { wrapper } = makeWrapper();
    await flush();

    expect(wrapper.vm.results).toEqual({ detail: 'Server error during log' });
  });

  it('selectMethod(1) azzera i filtri e rilancia il fetch', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    wrapper.vm.methodType = 'PUT';
    wrapper.vm.selectMethod(1);
    await flush();

    expect(wrapper.vm.methodType).toBe('All');
    const logCalls = axios.get.mock.calls.filter(([url]) => url.endsWith('/log'));
    expect(logCalls.length).toBeGreaterThan(1);
  });
});
