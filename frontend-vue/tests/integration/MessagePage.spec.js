import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import MessagePage from '@/views/MessagePage.vue';
import { makeRouter, blankRoutes, resetStorage, flush } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
  '/archetype', '/terminology',
];

const EHR_ID = '123e4567-e89b-12d3-a456-426614174000';

function responseFor(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  return { status: 200, data: { message: { message: { exported: true } } } };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/message', name: 'message', component: MessagePage, meta: { sidebarIndex: 13 } },
  ]);
  const wrapper = mount(MessagePage, {
    global: { plugins: [router] },
  });
  router.push('/message');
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

async function setBody(wrapper, text) {
  await wrapper.find('textarea').setValue(text);
}

describe('MessagePage (integrazione)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('platform', 'ferroehr');
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url) => responseFor(url));
    axios.post = vi.fn(async (url) => responseFor(url));
  });

  it('mostra i metodi message solo con sessione ferroehr', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'Export Message')).toBeTruthy();
    expect(buttonByText(wrapper, 'Retrieve EHR Export')).toBeTruthy();
    expect(buttonByText(wrapper, 'Import Message')).toBeTruthy();
    expect(buttonByText(wrapper, 'Import Message into EHR')).toBeTruthy();
  });

  it('con sessione ehrbase spiega che il dominio è FerroEHR-only', async () => {
    localStorage.setItem('platform', 'ehrbase');
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'Export Message')).toBeFalsy();
    expect(wrapper.text()).toContain('only supported on FerroEHR');
  });

  it('Export Message chiama POST /message/export con il body', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Export Message');
    await setBody(wrapper, '{"message": {}}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.post.mock.calls.find(([url]) => url.endsWith('/message/export'));
    expect(call[0]).toBe('http://localhost:5000/message/export');
    expect(call[1]).toEqual({ message: '{"message": {}}' });
    expect(wrapper.text()).toContain('exported');
  });

  it('Retrieve EHR Export chiama GET /message/export/{id}', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve EHR Export');
    await paramInput(wrapper, 'EHR Id').setValue(EHR_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/message/export/'));
    expect(call[0]).toBe(`http://localhost:5000/message/export/${EHR_ID}`);
  });

  it('Import Message senza EHR Id non invia ehr_id', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Import Message');
    await setBody(wrapper, '{"message": {}}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.post.mock.calls.find(([url]) => url.endsWith('/message/import'));
    expect(call[0]).toBe('http://localhost:5000/message/import');
    expect(call[2].params).toEqual({});
  });

  it('Import Message con EHR Id lo passa come query param', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Import Message');
    await paramInput(wrapper, 'EHR Id (optional)').setValue(EHR_ID);
    await setBody(wrapper, '{"message": {}}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.post.mock.calls.find(([url]) => url.endsWith('/message/import'));
    expect(call[2].params).toEqual({ ehr_id: EHR_ID });
  });

  it('Import Message into EHR chiama POST /message/import/{id}', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Import Message into EHR');
    await paramInput(wrapper, 'EHR Id').setValue(EHR_ID);
    await setBody(wrapper, '{"message": {}}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.post.mock.calls.find(([url]) => url.includes('/message/import/'));
    expect(call[0]).toBe(`http://localhost:5000/message/import/${EHR_ID}`);
    expect(call[1]).toEqual({ message: '{"message": {}}' });
  });

  it('EHR Id mancante blocca il submit senza chiamate http', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve EHR Export');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('EHR Id is required');
    const msgCalls = axios.get.mock.calls.filter(([url]) => url.includes('/message/'));
    expect(msgCalls).toHaveLength(0);
  });

  it('Message JSON mancante blocca il submit senza chiamate http', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Export Message');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('Message JSON is required');
    const msgCalls = axios.post.mock.calls.filter(([url]) => url.includes('/message/'));
    expect(msgCalls).toHaveLength(0);
  });

  it('un 404 del server mostra il motivo reale, non il messaggio axios', async () => {
    axios.get = vi.fn(async (url) => {
      if (url.includes('/message/export/')) {
        const err = new Error('Request failed with status code 404');
        err.response = {
          status: 404,
          data: { message: { status_code: 404, detail: 'no EHR with id ' + EHR_ID } },
        };
        throw err;
      }
      return responseFor(url);
    });
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve EHR Export');
    await paramInput(wrapper, 'EHR Id').setValue(EHR_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('no EHR with id ' + EHR_ID);
    expect(wrapper.text()).not.toContain('Request failed with status code');
  });
});
