import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import HomePage from '@/views/HomePage.vue';
import { makeRouter, blankRoutes, resetStorage, flush, httpError } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log',
];

const DASHBOARD = {
  dashboard_data: {
    metrics: { ehrs: 3, templates: 2 },
    barData: { GET: 5, POST: 2 },
    pieData: { Success: 6, Failure: 1 },
    info: { version: '2.6.0' },
  },
};

function responseFor(url) {
  if (url.endsWith('/dashboard')) return { status: 200, data: DASHBOARD };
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
    { path: '/home', name: 'home', component: HomePage, meta: { sidebarIndex: 1 } },
  ]);
  const wrapper = mount(HomePage, {
    global: {
      plugins: [router],
      // chart.js richiede canvas reale: non è rilevante per questi test
      stubs: { MyBarChart: true, MyPieChart: true },
    },
  });
  router.push('/home');
  return { wrapper, router };
}

describe('HomePage (integration)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url) => responseFor(url));
  });

  it('al mount carica dashboard e dati sidebar', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(wrapper.vm.metrics).toEqual({ ehrs: 3, templates: 2 });
    expect(wrapper.vm.info).toEqual({ version: '2.6.0' });
    expect(wrapper.vm.ehrData).toEqual(['ehr-1']);
    expect(wrapper.vm.isLoadingDashboard).toBe(false);
  });

  it('popola i dati dei grafici partendo da barData e pieData', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(wrapper.vm.barChartData.labels).toEqual(['GET', 'POST']);
    expect(wrapper.vm.barChartData.datasets[0].data).toEqual([5, 2]);
    expect(wrapper.vm.pieChartData.labels).toEqual(['Success', 'Failure']);
  });

  it('un 401 sulla dashboard esegue il logout e reindirizza a /login', async () => {
    axios.get = vi.fn(async (url) => {
      if (url.endsWith('/dashboard')) throw httpError(401, { detail: 'Unauthorized' });
      return responseFor(url);
    });
    const { wrapper, router } = makeWrapper();
    await flush();
    await router.isReady();

    expect(localStorage.getItem('authToken')).toBeNull();
    expect(router.currentRoute.value.path).toBe('/login');
  });

  it('logout svuota storage e token e va a /login', async () => {
    const { wrapper, router } = makeWrapper();
    await flush();

    wrapper.vm.logout();
    await flush();

    expect(localStorage.getItem('authToken')).toBeNull();
    expect(localStorage.getItem('username')).toBeNull();
    expect(router.currentRoute.value.path).toBe('/login');
  });

  it('openEHRInfo apre il modal e carica gli EHR', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await wrapper.vm.openEHRInfo();
    await flush();

    expect(wrapper.vm.isEHRInfoVisible).toBe(true);
    expect(wrapper.vm.ehrData).toEqual(['ehr-1']);
  });
});
