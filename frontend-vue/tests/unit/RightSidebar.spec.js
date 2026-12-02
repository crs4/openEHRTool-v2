import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import RightSidebar from '@/components/RightSidebar.vue';
import { makeRouter, blankRoutes, resetStorage, flush, httpError } from '../support';

vi.mock('axios');

const SIDEBAR_PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic',
];

function makeWrapper() {
  const router = makeRouter(blankRoutes(SIDEBAR_PATHS));
  const wrapper = mount(RightSidebar, { global: { plugins: [router] } });
  return { wrapper, router };
}

describe('RightSidebar (lista dei party)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    axios.get = vi.fn(async () => ({ status: 200, data: { parties: [] } }));
  });

  it("non offre l'icona dei party su una sessione ehrbase", () => {
    const { wrapper } = makeWrapper();

    expect(wrapper.findAll('.rsidebar li')).toHaveLength(4);
  });

  it("offre l'icona dei party su una sessione ferroehr", () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();

    const icons = wrapper.findAll('.rsidebar li');
    expect(icons).toHaveLength(5);
    // l'icona nuova è l'ultima: non sposta quelle già presenti
    expect(icons[4].find('img').attributes('src')).toBeTruthy();
  });

  it('un click legge i party e ne mostra id e tipo', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async () => ({
      status: 200,
      data: {
        parties: [
          '01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1 # person',
          '01a232f2-3040-713e-9fcb-0a81afca8795::ferroehr.local::1 # role',
        ],
      },
    }));
    const { wrapper } = makeWrapper();

    await wrapper.findAll('li')[4].trigger('click');
    await flush();

    expect(axios.get).toHaveBeenCalledWith(
      expect.stringContaining('/rsidebar/parties'),
      expect.objectContaining({ headers: { Authorization: 'Bearer tok-1' } })
    );
    const rows = wrapper.findAll('.modal-content li');
    expect(rows).toHaveLength(2);
    expect(rows[0].find('.party-id').text()).toBe(
      '01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1'
    );
    expect(rows[0].find('.party-type').text()).toBe('person');
    expect(rows[1].find('.party-type').text()).toBe('role');
    // le icone della sidebar restano al loro posto sotto l'elenco
    expect(wrapper.findAll('.rsidebar li')).toHaveLength(5);
  });

  it('mostra il motivo del rifiuto invece di un elenco vuoto', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async () => {
      throw httpError(400, { detail: 'HTTP Error: AGENT is not a demographic root' });
    });
    const { wrapper } = makeWrapper();

    await wrapper.findAll('li')[4].trigger('click');
    await flush();

    expect(wrapper.find('.error').text()).toContain('not a demographic root');
    expect(wrapper.findAll('.modal-content li')).toHaveLength(0);
  });

  it('un 401 riporta al login', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async () => {
      throw httpError(401, { detail: 'Session expired' });
    });
    axios.post = vi.fn(async () => ({ status: 200, data: {} }));
    const { wrapper, router } = makeWrapper();

    await wrapper.findAll('li')[4].trigger('click');
    await flush();

    expect(localStorage.getItem('authToken')).toBeNull();
    expect(router.currentRoute.value.path).toBe('/login');
  });
});
