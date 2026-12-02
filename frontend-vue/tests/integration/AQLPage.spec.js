import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import AQLPage from '@/views/AQLPage.vue';
import { makeRouter, blankRoutes, resetStorage, flush, httpError } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
];

const QUERY_NAME = 'org.example.local::myquery';

function responseFor(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  if (url.includes('/query/query')) {
    return {
      status: 200,
      data: {
        query: {
          queriesinfo: [],
          queries: [QUERY_NAME],
          nametoversions: { [QUERY_NAME]: ['1.0.0'] },
        },
      },
    };
  }
  return { status: 200, data: { query: { result: [[1]] } } };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/query', name: 'query', component: AQLPage, meta: { sidebarIndex: 5 } },
  ]);
  const wrapper = mount(AQLPage, {
    global: { plugins: [router] },
  });
  router.push('/query');
  return { wrapper, router };
}

function buttonByText(wrapper, label) {
  return wrapper.findAll('button').find((b) => b.text() === label);
}

async function selectMethod(wrapper, label) {
  await wrapper.setData({ methodType: 'All', onwhat: 'All' });
  await flush();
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

async function fillParam(wrapper, label, value) {
  const input = paramInput(wrapper, label);
  expect(input).toBeTruthy();
  await input.setValue(value);
  await flush();
}

describe('AQLPage: query memorizzate (integrazione)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url) => responseFor(url));
    axios.put = vi.fn(async () => ({ status: 200, data: { query: { status: 'success' } } }));
    axios.post = vi.fn(async () => ({ status: 200, data: { query: { result: [[1]] } } }));
  });

  it('List Queries chiama GET /query/query', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'List Queries');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const urls = axios.get.mock.calls.map((c) => c[0]);
    expect(urls).toContain(`http://localhost:5000/query/query`);
  });

  it('Insert Query chiama PUT /query/ con q, queryname e qtype', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Insert Query');
    await fillParam(wrapper, 'Qualified Query Name', QUERY_NAME);
    await wrapper.setData({ aql: 'SELECT e FROM EHR e' });
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put).toHaveBeenCalledTimes(1);
    const [url, , config] = axios.put.mock.calls[0];
    expect(url).toBe('http://localhost:5000/query/');
    expect(config.params.queryname).toBe(QUERY_NAME);
    expect(config.params.qtype).toBe('AQL');
    expect(config.params.q).toBe('SELECT e FROM EHR e');
  });

  it('Insert Query propone i nomi già memorizzati in un menu a tendina', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Insert Query');
    await flush();

    const input = paramInput(wrapper, 'Qualified Query Name');
    expect(input).toBeTruthy();
    const listId = input.attributes('list');
    expect(listId).toBeTruthy();

    const datalist = wrapper.find(`datalist#${listId}`);
    expect(datalist.exists()).toBe(true);
    const options = datalist.findAll('option').map((o) => o.attributes('value'));
    expect(options).toContain(QUERY_NAME);
  });

  it('Insert Query: il campo nome resta liberamente scrivibile', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Insert Query');
    await fillParam(wrapper, 'Qualified Query Name', 'query2');
    await wrapper.setData({ aql: 'SELECT e FROM EHR e' });
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.put.mock.calls[0][2].params.queryname).toBe('query2');
  });

  it('Insert Query su ferroehr: nome esistente propone la versione successiva', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Insert Query');
    await fillParam(wrapper, 'Qualified Query Name', QUERY_NAME);
    await flush();

    expect(wrapper.vm.storedQueryVersions).toEqual(['1.0.0']);
    const version = paramInput(wrapper, 'Version (Optional)');
    expect(version.element.value).toBe('1.0.1');
  });

  it('nextQueryVersion calcola la versione da memorizzare', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(wrapper.vm.nextQueryVersion(['1.0.0'])).toBe('1.0.1');
    expect(wrapper.vm.nextQueryVersion(['1.0.0', '1.10.0', '1.2.0'])).toBe('1.10.1');
    expect(wrapper.vm.nextQueryVersion([])).toBe('');
  });

  it('Run Stored Query (Get) chiama GET /query/runstored con nome e versione', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Stored Query');
    await fillParam(wrapper, 'Qualified Query Name', QUERY_NAME);
    await fillParam(wrapper, 'Version', '1.0.0');
    await wrapper.setData({ aql: 'SELECT e FROM EHR e' });
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/query/runstored'));
    expect(call).toBeTruthy();
    expect(call[1].params.queryname).toBe(QUERY_NAME);
    expect(call[1].params.version).toBe('1.0.0');
  });

  it('Run Stored Query (Post) chiama POST /query/runstored', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Stored Query');
    await fillParam(wrapper, 'Qualified Query Name', QUERY_NAME);
    await fillParam(wrapper, 'Version', '1.0.0');
    await wrapper.setData({ aql: 'SELECT e FROM EHR e' });
    const postRadio = wrapper.findAll('input[type="radio"]').find(
      (r) => (r.attributes('id') || '').startsWith('param-') && r.element.value === 'Post'
    );
    expect(postRadio).toBeTruthy();
    await postRadio.setValue(true);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledTimes(1);
    const [url, , config] = axios.post.mock.calls[0];
    expect(url).toBe('http://localhost:5000/query/runstored');
    expect(config.params.queryname).toBe(QUERY_NAME);
  });

  it('Run Stored Query senza versione mostra un errore e non chiama il backend', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Stored Query');
    await fillParam(wrapper, 'Qualified Query Name', QUERY_NAME);
    await wrapper.setData({ aql: 'SELECT e FROM EHR e' });
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const called = axios.get.mock.calls.some(([url]) => url.includes('/query/runstored'));
    expect(called).toBe(false);
    expect(wrapper.text()).toContain('A Version is required');
  });

  it('Run Cohort Query compare solo con sessione ferroehr', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'Run Cohort Query')).toBeFalsy();

    localStorage.setItem('platform', 'ferroehr');
    await wrapper.setData({ currentMethods: wrapper.vm.getMethodsForQuery() });
    await flush();
    await selectMethod(wrapper, 'Run Cohort Query');
    expect(buttonByText(wrapper, 'Run Cohort Query')).toBeTruthy();
  });

  it('Run Cohort Query chiama POST /query/cohort con il body', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Cohort Query');
    await wrapper.setData({ cohortbody: '{"q": "SELECT c FROM EHR e"}' });
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledTimes(1);
    const [url, data] = axios.post.mock.calls[0];
    expect(url).toBe('http://localhost:5000/query/cohort');
    expect(data).toEqual({ cohort: '{"q": "SELECT c FROM EHR e"}' });
  });

  it('Run Cohort Query precompila il body con il cohort, non solo la AQL', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Cohort Query');
    await flush();

    // A plain AQL body is what the "Run Query" method is for: the cohort
    // request only makes sense with the cohort it is scoped to. The stacks
    // here run an IHE identity source, where a predicate is refused, so the
    // cohort is prefilled the way those servers read it: subjects by id.
    const body = JSON.parse(wrapper.get('#cohort').element.value);
    expect(body.q).toContain('SELECT');
    expect(body.subjects).toEqual([
      { id: '1793131381', namespace: 'urn:oid:2.999.7.1' },
    ]);
  });

  it('Run Cohort Query senza body mostra un errore e non chiama il backend', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Cohort Query');
    await wrapper.setData({ cohortbody: '' });
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const called = axios.post.mock.calls.some(([url]) => url.includes('/query/cohort'));
    expect(called).toBe(false);
    expect(wrapper.text()).toContain('A Cohort Query JSON is required');
  });

  it('Run Cohort Query con JSON malformato lo dice senza chiamare il backend', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Cohort Query');
    await wrapper.setData({ cohortbody: '{"q": "SELECT c FROM EHR e"' });
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const called = axios.post.mock.calls.some(([url]) => url.includes('/query/cohort'));
    expect(called).toBe(false);
    expect(wrapper.text()).toContain('is not valid JSON');
  });

  it('Run Cohort Query: il 404 di FerroEHR arriva nel pannello dei risultati', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.post = vi.fn(async () => {
      throw httpError(404, {
        query: {
          status_code: 404,
          detail: 'HTTP Error: cohort queries are not configured on this server',
        },
      });
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Cohort Query');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('cohort queries are not configured on this server');
    expect(wrapper.text()).not.toContain('Request failed with status code');
  });

  it('Run Query: il motivo del 400 di FerroEHR arriva nel pannello dei risultati', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async (url) => {
      if (url.includes('/query/run')) {
        throw httpError(400, {
          query: { status_code: 400, detail: 'HTTP Error: unknown containment: COMPOSITION' },
        });
      }
      return responseFor(url);
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Run Query');
    await wrapper.setData({ aql: 'SELECT c FROM EHR e CONTAINS COMPOSITION c' });
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('unknown containment: COMPOSITION');
    expect(wrapper.text()).not.toContain('Request failed with status code');
  });
});
