import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import RightSidebar from '@/components/RightSidebar.vue';
import { makeRouter, blankRoutes, resetStorage, flush, httpError } from '../support';
// `?raw` is Vite's suffix for importing a file's text: the four stored-definition
// icons are checked as source here, so they are read rather than rendered.
import templateAdl14Icon from '@/assets/template-adl14-icon.svg?raw';
import templateAdl2Icon from '@/assets/template-adl2-icon.svg?raw';
import archetypeAdl14Icon from '@/assets/archetype-adl14-icon.svg?raw';
import archetypeAdl2Icon from '@/assets/archetype-adl2-icon.svg?raw';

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
    localStorage.setItem('platform', 'ehrbase');
    const { wrapper } = makeWrapper();

    // the base menu now carries the ADL 2 template icon too: five icons
    expect(wrapper.findAll('.rsidebar li')).toHaveLength(5);
  });

  it("offre l'icona dei party su una sessione ferroehr", () => {
    localStorage.setItem('platform', 'ferroehr');
    const { wrapper } = makeWrapper();

    const icons = wrapper.findAll('.rsidebar li');
    expect(icons.length).toBeGreaterThanOrEqual(6);
    // l'icona dei party chiude le quattro alte piu' i template ADL2
    expect(icons[6].find('img').attributes('src')).toBeTruthy();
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

    await wrapper.findAll('li')[5].trigger('click');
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
    expect(wrapper.findAll('.rsidebar li')).toHaveLength(8);
  });

  it('mostra il motivo del rifiuto invece di un elenco vuoto', async () => {
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async () => {
      throw httpError(400, { detail: 'HTTP Error: AGENT is not a demographic root' });
    });
    const { wrapper } = makeWrapper();

    await wrapper.findAll('li')[5].trigger('click');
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

    await wrapper.findAll('li')[5].trigger('click');
    await flush();

    expect(localStorage.getItem('authToken')).toBeNull();
    expect(router.currentRoute.value.path).toBe('/login');
  });
});

describe('RightSidebar (definizioni conservate: template ADL2 e archetypes)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async () => ({ status: 200, data: {} }));
  });

  it("le liste degli archetypes compaiono solo su una sessione ferroehr", () => {
    localStorage.setItem('platform', 'ehrbase');
    const { wrapper } = makeWrapper();
    expect(wrapper.findAll('.rsidebar li')).toHaveLength(5);

    localStorage.setItem('platform', 'ferroehr');
    const ferroehr = makeWrapper();
    const icons = ferroehr.wrapper.findAll('.rsidebar li');
    expect(icons).toHaveLength(8);
    // i template ADL2 stanno sotto AQL, le due icone degli archetypes
    // e quella dei party chiudono la colonna
    [4, 6, 7].forEach((index) => {
      expect(icons[index].find('img').attributes('src')).toBeTruthy();
    });
  });

  it('il popup dei template ADL2 mostra id e concept', async () => {
    axios.get = vi.fn(async () => ({
      status: 200,
      data: {
        templates: [
          'openEHR-EHR-COMPOSITION.t_e_prescription.v1.0.0 # t_e_prescription',
          'openEHR-EHR-COMPOSITION.t_other.v1.0.0 # t_other',
        ],
      },
    }));
    const { wrapper } = makeWrapper();

    await wrapper.findAll('.rsidebar li')[4].trigger('click');
    await flush();

    expect(axios.get).toHaveBeenCalledWith(
      expect.stringContaining('/rsidebar/templates-adl2'),
      expect.objectContaining({ headers: { Authorization: 'Bearer tok-1' } })
    );
    const rows = wrapper.findAll('.modal-content li');
    expect(rows).toHaveLength(2);
    expect(rows[0].find('.entry-id').text()).toBe(
      'openEHR-EHR-COMPOSITION.t_e_prescription.v1.0.0'
    );
    expect(rows[0].find('.entry-note').text()).toBe('t_e_prescription');
  });

  it('il popup degli archetypes ADL1.4 mostra il solo id', async () => {
    axios.get = vi.fn(async () => ({
      status: 200,
      data: { archetypes: ['openEHR-EHR-CLUSTER.medication_substance.v1.0.0'] },
    }));
    const { wrapper } = makeWrapper();

    await wrapper.findAll('.rsidebar li')[6].trigger('click');
    await flush();

    expect(axios.get).toHaveBeenCalledWith(
      expect.stringContaining('/rsidebar/archetypes-adl14'),
      expect.anything()
    );
    const rows = wrapper.findAll('.modal-content li');
    expect(rows).toHaveLength(1);
    expect(rows[0].find('.entry-id').text()).toBe(
      'openEHR-EHR-CLUSTER.medication_substance.v1.0.0'
    );
    expect(rows[0].find('.entry-note').exists()).toBe(false);
  });

  it('il popup degli archetypes ADL2 legge la sua rotta', async () => {
    axios.get = vi.fn(async () => ({
      status: 200,
      data: { archetypes: ['openEHR-DEMOGRAPHIC-PERSON.healthcare_professional.v1.0.0'] },
    }));
    const { wrapper } = makeWrapper();

    await wrapper.findAll('.rsidebar li')[7].trigger('click');
    await flush();

    expect(axios.get).toHaveBeenCalledWith(
      expect.stringContaining('/rsidebar/archetypes-adl2'),
      expect.anything()
    );
    expect(wrapper.text()).toContain('openEHR-DEMOGRAPHIC-PERSON.healthcare_professional.v1.0.0');
  });

  it('un elenco vuoto dice che il server non conserva nulla', async () => {
    axios.get = vi.fn(async () => ({ status: 200, data: { archetypes: [] } }));
    const { wrapper } = makeWrapper();

    await wrapper.findAll('.rsidebar li')[6].trigger('click');
    await flush();

    expect(wrapper.find('.empty').text()).toContain('Nothing stored on this server');
    expect(wrapper.findAll('.modal-content li')).toHaveLength(0);
  });

  it('aperti insieme, i quattro popup stanno in quattro punti diversi', async () => {
    axios.get = vi.fn(async () => ({ status: 200, data: { archetypes: [], templates: [] } }));
    const { wrapper } = makeWrapper();

    // party, template ADL2, archetypes ADL1.4, archetypes ADL2
    for (const index of [5, 4, 6, 7]) {
      await wrapper.findAll('.rsidebar li')[index].trigger('click');
      await flush();
    }

    // the party popup restarts the staggered cycle at the first position and
    // the three lists take the next three: no popup lands behind another, and
    // the CSS keeps all four of them inside the window
    const positions = wrapper.findAll('.app-container .modal').map((m) => m.classes().join(' '));
    expect(positions).toEqual(['modal rmodal pos1', 'modal rmodal pos2', 'modal rmodal pos3', 'modal rmodal pos4']);
  });

  it('mostra il motivo del rifiuto invece di un elenco vuoto', async () => {
    axios.get = vi.fn(async () => {
      throw httpError(400, { detail: 'The ADL 2 archetype list is only supported on FerroEHR' });
    });
    const { wrapper } = makeWrapper();

    await wrapper.findAll('.rsidebar li')[7].trigger('click');
    await flush();

    expect(wrapper.find('.error').text()).toContain('only supported on FerroEHR');
    expect(wrapper.findAll('.modal-content li')).toHaveLength(0);
  });

  it('un 401 riporta al login', async () => {
    axios.get = vi.fn(async () => {
      throw httpError(401, { detail: 'Session expired' });
    });
    axios.post = vi.fn(async () => ({ status: 200, data: {} }));
    const { wrapper, router } = makeWrapper();

    await wrapper.findAll('.rsidebar li')[4].trigger('click');
    await flush();

    expect(localStorage.getItem('authToken')).toBeNull();
    expect(router.currentRoute.value.path).toBe('/login');
  });
});

describe('RightSidebar (le due icone dei template)', () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async () => ({ status: 200, data: {} }));
  });

  it('i due popup dei template hanno due icone diverse', () => {
    const { wrapper } = makeWrapper();
    const icons = wrapper.findAll('.rsidebar li');

    const adl14 = icons[1].find('img').attributes('src');
    const adl2 = icons[5].find('img').attributes('src');
    expect(adl14).toBeTruthy();
    expect(adl2).toBeTruthy();
    expect(adl14).not.toBe(adl2);
  });

  it("l'etichetta della versione ADL sta dentro l'icona", () => {
    // A 25 pixel un glifo diverso da un altro non si riconosce: è la scritta
    // sotto il disegno a dire quale versione elenca quel popup.
    expect(templateAdl14Icon).toContain('>1.4<');
    expect(templateAdl2Icon).toContain('>2.0<');
    expect(archetypeAdl14Icon).toContain('>1.4<');
    expect(archetypeAdl2Icon).toContain('>2.0<');
    // Le due icone dei template nascono dallo stesso glifo - gli stessi sei
    // rettangoli - e non da un disegno fatto per l'occasione.
    for (const svg of [templateAdl14Icon, templateAdl2Icon]) {
      expect(svg.match(/<rect /g)).toHaveLength(6);
    }
  });
});

describe("RightSidebar (lo sfondo verde sull'icona del popup aperto)", () => {
  beforeEach(() => {
    resetStorage();
    localStorage.setItem('authToken', 'tok-1');
    localStorage.setItem('platform', 'ferroehr');
    axios.get = vi.fn(async () => ({
      status: 200,
      data: { parties: [], templates: [], archetypes: [] },
    }));
  });

  function makeSidebar(props = {}) {
    const router = makeRouter(blankRoutes(SIDEBAR_PATHS));
    return mount(RightSidebar, { global: { plugins: [router] }, props });
  }

  it("il click che apre il popup accende l'icona, il click che lo richiude la spegne", async () => {
    const wrapper = makeSidebar();
    const icons = () => wrapper.findAll('.rsidebar li');

    expect(icons()[4].classes()).not.toContain('active');

    await icons()[4].trigger('click');
    await flush();

    expect(icons()[4].classes()).toContain('active');
    expect(wrapper.find('.modal h2').text()).toBe('Stored ADL2.0 templates:');

    await icons()[4].trigger('click');
    await flush();

    expect(icons()[4].classes()).not.toContain('active');
    expect(wrapper.find('.modal').exists()).toBe(false);
  });

  it("l'icona dei party si accende insieme al suo popup", async () => {
    const wrapper = makeSidebar();

    await wrapper.findAll('.rsidebar li')[5].trigger('click');
    await flush();

    expect(wrapper.findAll('.rsidebar li')[5].classes()).toContain('active');
  });

  it("solo l'icona del popup aperto porta lo sfondo", async () => {
    const wrapper = makeSidebar();

    await wrapper.findAll('.rsidebar li')[7].trigger('click');
    await flush();

    const lit = wrapper.findAll('.rsidebar li').filter((li) => li.classes().includes('active'));
    expect(lit).toHaveLength(1);
  });

  it('le quattro icone alte seguono lo stato che arriva dalla pagina', () => {
    const wrapper = makeSidebar({ ehrOpen: true, compositionOpen: true });
    const icons = wrapper.findAll('.rsidebar li');

    expect(icons[0].classes()).toContain('active');
    expect(icons[2].classes()).toContain('active');
    expect(icons[1].classes()).not.toContain('active');
    expect(icons[3].classes()).not.toContain('active');
  });
});
