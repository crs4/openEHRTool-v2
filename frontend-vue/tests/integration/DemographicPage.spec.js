import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import DemographicPage from '@/views/DemographicPage.vue';
import { makeRouter, blankRoutes, resetStorage, flush } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
];

const PARTY_ID = '0c6a65d6-a5b1-4a7a-9d1c-3f2b1a6e7d10';

function responseFor(url) {
  if (url.includes('/rsidebar/ehrs')) return { status: 200, data: { ehrs: ['ehr-1'] } };
  if (url.includes('/rsidebar/templates')) return { status: 200, data: { templates: [] } };
  if (url.includes('/rsidebar/compositions')) return { status: 200, data: { compositions: [] } };
  if (url.includes('/rsidebar/queries')) return { status: 200, data: { queries: [] } };
  return { status: 200, data: { party: { name: [{ given_name: 'Mario' }] } } };
}

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(SIDEBAR_PATHS),
    { path: '/login', name: 'login', component: { render: () => null } },
    { path: '/demographic', name: 'demographic', component: DemographicPage, meta: { sidebarIndex: 10 } },
  ]);
  const wrapper = mount(DemographicPage, {
    global: { plugins: [router] },
  });
  router.push('/demographic');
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

describe('DemographicPage (integration)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('username', 'tester');
    axios.get = vi.fn(async (url, config = {}) => responseFor(url));
    axios.post = vi.fn(async () => ({ status: 200, data: { party: {}, partyid: PARTY_ID } }));
    axios.put = vi.fn(async () => ({ status: 200, data: { party: {} } }));
    axios.delete = vi.fn(async () => ({ status: 200, data: { party: {} } }));
  });

  it('mostra i metodi demographic solo con sessione ferroehr', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'Retrieve Party')).toBeTruthy();
    expect(buttonByText(wrapper, 'Create Party')).toBeTruthy();
    expect(buttonByText(wrapper, 'Retrieve Versioned Party')).toBeTruthy();
  });

  it('con sessione ehrbase mostra l avviso e nessun metodo', async () => {
    const { wrapper } = makeWrapper();
    await flush();

    expect(buttonByText(wrapper, 'Retrieve Party')).toBeFalsy();
    expect(wrapper.text()).toContain('only supported on FerroEHR');
  });

  it('Retrieve Party chiama GET /demographic/{type}/{id}', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Party');
    await paramInput(wrapper, 'Party Type').setValue('person');
    await paramInput(wrapper, 'Party Id').setValue(PARTY_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/demographic/'));
    expect(call[0]).toBe(`http://localhost:5000/demographic/person/${PARTY_ID}`);
  });

  it('Create Party posta il JSON del party', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Create Party');
    await paramInput(wrapper, 'Party Type').setValue('organisation');
    await wrapper.find('textarea').setValue('{"name": [{"name": "ACME"}]}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledWith(
      expect.stringContaining('/demographic/organisation'),
      { party: '{"name": [{"name": "ACME"}]}' },
      expect.anything()
    );
  });

  it('Update Party invia la versione come query param If-Match', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Update Party');
    await paramInput(wrapper, 'Party Type').setValue('role');
    await paramInput(wrapper, 'Party Id').setValue(PARTY_ID);
    await paramInput(wrapper, 'Version Id').setValue(`${PARTY_ID}:::1`);
    await wrapper.find('textarea').setValue('{}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.put.mock.calls.find(([url]) => url.includes('/demographic/role/'));
    expect(call[2].params).toEqual({ version: `${PARTY_ID}:::1` });
  });

  it('Delete Party Tag chiama DELETE con la tag key', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Delete Party Tag');
    await paramInput(wrapper, 'Party Type').setValue('person');
    await paramInput(wrapper, 'Party Id').setValue(PARTY_ID);
    await paramInput(wrapper, 'Tag Key').setValue('ccv');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.delete.mock.calls.find(([url]) => url.includes('/demographic/'));
    expect(call[0]).toBe(`http://localhost:5000/demographic/person/${PARTY_ID}/tags/ccv`);
  });

  it('Retrieve Versioned Party passa data come query param', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Versioned Party');
    await paramInput(wrapper, 'Party Id').setValue(PARTY_ID);
    await paramInput(wrapper, 'Data').setValue('versionedhistory');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/demographic/versioned_party/'));
    expect(call[0]).toBe(`http://localhost:5000/demographic/versioned_party/${PARTY_ID}`);
    expect(call[1].params).toEqual({ data: 'versionedhistory' });
  });

  it('party type mancante blocca il submit senza chiamate http', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Party');
    await paramInput(wrapper, 'Party Id').setValue(PARTY_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('Party Type is required');
    const demographicCalls = axios.get.mock.calls.filter(([url]) => url.includes('/demographic/'));
    expect(demographicCalls).toHaveLength(0);
  });

  it('Create Demographic Contribution posta il JSON del contribution', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Create Demographic Contribution');
    await wrapper.find('textarea').setValue('{"contribution": {"uid": "c-1"}}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledWith(
      'http://localhost:5000/demographic/contribution',
      { contribution: '{"contribution": {"uid": "c-1"}}' },
      expect.anything()
    );
  });

  it('Retrieve Demographic Contribution chiama GET /demographic/contribution/{id}', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Demographic Contribution');
    await paramInput(wrapper, 'Contribution Id').setValue(PARTY_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/demographic/contribution/'));
    expect(call[0]).toBe(`http://localhost:5000/demographic/contribution/${PARTY_ID}`);
  });

  it('Create Party Relationship posta il JSON della relationship', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Create Party Relationship');
    await wrapper.find('textarea').setValue('{"relationship": {"id": "r-1"}}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(axios.post).toHaveBeenCalledWith(
      'http://localhost:5000/demographic/party_relationship',
      { relationship: '{"relationship": {"id": "r-1"}}' },
      expect.anything()
    );
  });

  it('Retrieve Party Relationship passa version_at_time come query param', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Party Relationship');
    await paramInput(wrapper, 'Relationship Id').setValue(PARTY_ID);
    await paramInput(wrapper, 'Version At Time').setValue('2026-01-01T00:00:00Z');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/demographic/party_relationship/'));
    expect(call[0]).toBe(`http://localhost:5000/demographic/party_relationship/${PARTY_ID}`);
    expect(call[1].params).toEqual({ version_at_time: '2026-01-01T00:00:00Z' });
  });

  it('Update Party Relationship invia la versione come query param If-Match', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Update Party Relationship');
    await paramInput(wrapper, 'Relationship Id').setValue(PARTY_ID);
    await paramInput(wrapper, 'Version Id').setValue(`${PARTY_ID}:::1`);
    await wrapper.find('textarea').setValue('{}');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.put.mock.calls.find(([url]) => url.includes('/demographic/party_relationship/'));
    expect(call[0]).toBe(`http://localhost:5000/demographic/party_relationship/${PARTY_ID}`);
    expect(call[2].params).toEqual({ version: `${PARTY_ID}:::1` });
  });

  it('Delete Party Relationship chiama DELETE con la versione', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Delete Party Relationship');
    await paramInput(wrapper, 'Relationship Id').setValue(PARTY_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.delete.mock.calls.find(([url]) => url.includes('/demographic/party_relationship/'));
    expect(call[0]).toBe(`http://localhost:5000/demographic/party_relationship/${PARTY_ID}`);
  });

  it('Retrieve Reverse Relationships chiama GET /demographic/party/{id}/reverse_relationships', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Reverse Relationships');
    await paramInput(wrapper, 'Party Id').setValue(PARTY_ID);
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/reverse_relationships'));
    expect(call[0]).toBe(`http://localhost:5000/demographic/party/${PARTY_ID}/reverse_relationships`);
  });

  it('Retrieve Versioned Party Relationship passa data come query param', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Versioned Party Relationship');
    await paramInput(wrapper, 'Versioned Relationship Id').setValue(PARTY_ID);
    await paramInput(wrapper, 'Data').setValue('versionedhistory');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    const call = axios.get.mock.calls.find(([url]) => url.includes('/versioned_party_relationship/'));
    expect(call[0]).toBe(`http://localhost:5000/demographic/versioned_party_relationship/${PARTY_ID}`);
    expect(call[1].params).toEqual({ data: 'versionedhistory' });
  });

  it('relationship id mancante blocca il submit senza chiamate http', async () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();
    await flush();

    await selectMethod(wrapper, 'Retrieve Party Relationship');
    await buttonByText(wrapper, 'Submit').trigger('click');
    await flush();

    expect(wrapper.text()).toContain('Relationship Id is required');
    const relCalls = axios.get.mock.calls.filter(([url]) => url.includes('/party_relationship/'));
    expect(relCalls).toHaveLength(0);
  });
});
