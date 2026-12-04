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
    metrics: {
      ehrsCount: 6,
      ehrsInUse: 2,
      emptyEhrs: 4,
      compositionsCount: 24,
      templatesInUse: 2,
      templatesCount: 2,
      archetypesCount: 2,
      aqlsCount: 1,
    },
    barData: { 2: 1, 23: 1 },
    pieData: { vcf_report: 8.33, ePrescription: 91.67 },
    timeData: { '2025-12': 1, '2026-01': 23 },
    nameData: { Prescription: 91.67, vcf_report: 8.33 },
    topEhrs: { '01a237f2-c14f-75a3-b0ee-927a2bca995a': 23 },
    info: { version: '2.6.0' },
    serverInfo: [
      { label: 'Platform', value: 'ehrbase' },
      { label: 'Status', value: 'UP' },
      { label: 'Server version', value: '2.6.0' },
    ],
    serverDetails: [{ label: 'Encoding', value: 'UTF-8' }],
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
      stubs: { MyBarChart: true, MyPieChart: true, MyDoughnutChart: true },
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

    expect(wrapper.vm.metrics).toEqual(DASHBOARD.dashboard_data.metrics);
    expect(wrapper.vm.info).toEqual({ version: '2.6.0' });
    expect(wrapper.vm.ehrData).toEqual(['ehr-1']);
    expect(wrapper.vm.isLoadingDashboard).toBe(false);
  });

  it('popola i dati dei grafici partendo dalle mappe della dashboard', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(wrapper.vm.barChartData.labels).toEqual(['2', '23']);
    expect(wrapper.vm.barChartData.datasets[0].data).toEqual([1, 1]);
    expect(wrapper.vm.pieChartData.labels).toEqual(['vcf_report', 'ePrescription']);
    expect(wrapper.vm.timeChartData.labels).toEqual(['2025-12', '2026-01']);
    expect(wrapper.vm.timeChartData.datasets[0].data).toEqual([1, 23]);
    expect(wrapper.vm.nameChartData.labels).toEqual(['Prescription', 'vcf_report']);
    expect(wrapper.vm.activityChartData.labels).toEqual([
      'With compositions',
      'Without compositions',
    ]);
    expect(wrapper.vm.activityChartData.datasets[0].data).toEqual([2, 4]);
  });

  it('accorcia le etichette lunghe dei grafici', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(wrapper.vm.topEhrChartData.labels[0]).toBe('01a237f2-c14f…');
  });

  it('mostra le etichette del server e nasconde i dettagli finché non si apre', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    const facts = wrapper.findAll('.fact');
    expect(facts.length).toBe(3);
    expect(wrapper.text()).toContain('Server version');
    expect(wrapper.text()).not.toContain('Encoding');

    wrapper.vm.showServerDetails = true;
    await flush();
    expect(wrapper.findAll('.fact').length).toBe(4);
    expect(wrapper.text()).toContain('Encoding');
  });

  it('i tile riportano i numeri e la copertura dei template', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    const tiles = wrapper.findAllComponents({ name: 'MyStatTile' });
    const byLabel = Object.fromEntries(tiles.map((tile) => [tile.props('label'), tile]));
    expect(byLabel.EHR.props('value')).toBe(6);
    expect(byLabel.EHR.props('sub')).toBe('2 in use · 4 without compositions');
    expect(byLabel.Templates.props('ratio')).toBeCloseTo(1);
    expect(byLabel.Archetypes.props('value')).toBe(2);
  });

  it('un conteggio Unavailable non lascia il tile vuoto', async () => {
    axios.get = vi.fn(async (url) => {
      if (url.endsWith('/dashboard')) {
        return {
          status: 200,
          data: {
            dashboard_data: {
              metrics: {
                ehrsCount: 'Unavailable',
                ehrsInUse: 'Unavailable',
                emptyEhrs: 'Unavailable',
                compositionsCount: 'Unavailable',
                templatesCount: 'Unavailable',
                templatesInUse: 'Unavailable',
                archetypesCount: 'Unavailable',
                aqlsCount: 'Unavailable',
              },
              info: { status: 'Unavailable' },
              serverInfo: [{ label: 'Status', value: 'Unavailable' }],
            },
          },
        };
      }
      return responseFor(url);
    });
    const { wrapper } = makeWrapper();
    await flush();

    const tiles = wrapper.findAllComponents({ name: 'MyStatTile' });
    expect(tiles.every((tile) => tile.text().includes('—'))).toBe(true);
    expect(wrapper.find('.status-pill').text()).toBe('Unavailable');
    expect(wrapper.text()).toContain('Nothing stored on this server yet');
  });

  it('un 401 sulla dashboard esegue il logout e reindirizza a /login', async () => {
    axios.get = vi.fn(async (url) => {
      if (url.endsWith('/dashboard')) throw httpError(401, { detail: 'Unauthorized' });
      return responseFor(url);
    });
    const { router } = makeWrapper();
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
