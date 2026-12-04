import { describe, it, expect } from 'vitest';
import { mount } from '@vue/test-utils';
import EHRInfoModal from '@/components/EHRInfoModal.vue';
import TemplateInfoModal from '@/components/TemplateInfoModal.vue';
import CompositionInfoModal from '@/components/CompositionInfoModal.vue';
import AQLInfoModal from '@/components/AQLInfoModal.vue';
import PartyInfoModal from '@/components/PartyInfoModal.vue';
import DefinitionListModal from '@/components/DefinitionListModal.vue';

describe('EHRInfoModal', () => {
  it('nascosto se isVisible è false', () => {
    const wrapper = mount(EHRInfoModal, {
      props: { isVisible: false, isLoading: false, ehrData: [] },
    });
    expect(wrapper.find('.modal').exists()).toBe(false);
  });

  it('mostra lo spinner durante il caricamento', () => {
    const wrapper = mount(EHRInfoModal, {
      props: { isVisible: true, isLoading: true, ehrData: [] },
    });
    expect(wrapper.find('.ehrspinner').exists()).toBe(true);
  });

  it('elenca gli EHR ricevuti', () => {
    const wrapper = mount(EHRInfoModal, {
      props: { isVisible: true, isLoading: false, ehrData: ['ehr-1', 'ehr-2'] },
    });
    const items = wrapper.findAll('li');
    expect(items).toHaveLength(2);
    expect(items[0].text()).toBe('ehr-1');
  });
});

describe('TemplateInfoModal', () => {
  it('elenca i template con id e timestamp', () => {
    const wrapper = mount(TemplateInfoModal, {
      props: {
        isVisible: true,
        isLoading: false,
        templateData: [
          { template_id: 'tpl1', created_timestamp: '2025-01-01T00:00:00Z' },
        ],
      },
    });
    expect(wrapper.findAll('li')).toHaveLength(1);
    expect(wrapper.get('li').text()).toContain('tpl1');
    expect(wrapper.get('li').text()).toContain('2025-01-01T00:00:00Z');
  });

  it("il titolo dice quale versione ADL elenca, come l'icona della sidebar", () => {
    const wrapper = mount(TemplateInfoModal, {
      props: { isVisible: true, isLoading: false, templateData: [] },
    });

    expect(wrapper.get('h2').text()).toContain('ADL 1.4');
  });
});

describe('CompositionInfoModal', () => {
  it('elenca le composition ricevute', () => {
    const wrapper = mount(CompositionInfoModal, {
      props: {
        isVisible: true,
        isLoading: false,
        compositionData: ['vid1 # ehr1'],
      },
    });
    expect(wrapper.get('li').text()).toBe('vid1 # ehr1');
  });
});

describe('AQLInfoModal', () => {
  it('elenca le query con nome, versione e data di salvataggio', () => {
    const wrapper = mount(AQLInfoModal, {
      props: {
        isVisible: true,
        isLoading: false,
        aqlData: [{ name: 'q1', version: '1', saved: '2025-01-01T00:00:00Z' }],
      },
    });
    const text = wrapper.get('li').text();
    expect(text).toContain('q1');
    expect(text).toContain('2025-01-01T00:00:00Z');
  });
});

describe('PartyInfoModal', () => {
  it('elenca i party con id e tipo', () => {
    const wrapper = mount(PartyInfoModal, {
      props: {
        isVisible: true,
        isLoading: false,
        partyData: [
          '01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1 # person',
          '01a232f2-3040-713e-9fcb-0a81afca8795::ferroehr.local::1 # role',
        ],
      },
    });
    const rows = wrapper.findAll('li');
    expect(rows).toHaveLength(2);
    expect(rows[0].find('.party-id').text()).toBe(
      '01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1'
    );
    expect(rows[0].find('.party-type').text()).toBe('person');
    expect(rows[1].find('.party-type').text()).toBe('role');
  });

  it('mostra lo spinner durante il caricamento', () => {
    const wrapper = mount(PartyInfoModal, {
      props: { isVisible: true, isLoading: true, partyData: [] },
    });
    expect(wrapper.find('.spinner').exists()).toBe(true);
    expect(wrapper.find('.modal-content').findAll('li')).toHaveLength(0);
  });

  it('mostra il motivo di un elenco non disponibile', () => {
    const wrapper = mount(PartyInfoModal, {
      props: {
        isVisible: true,
        isLoading: false,
        partyData: [],
        error: 'HTTP Error: AGENT is not a demographic root',
      },
    });
    expect(wrapper.find('.error').text()).toContain('not a demographic root');
  });
});

describe('DefinitionListModal', () => {
  it('elenca le definizioni conservate separando id e nota', () => {
    const wrapper = mount(DefinitionListModal, {
      props: {
        isVisible: true,
        isLoading: false,
        title: 'Stored ADL 1.4 archetypes:',
        items: ['openEHR-EHR-CLUSTER.x.v1 # prescription', 'openEHR-EHR-CLUSTER.y.v1'],
      },
    });
    const rows = wrapper.findAll('li');
    expect(rows[0].find('.entry-id').text()).toBe('openEHR-EHR-CLUSTER.x.v1');
    expect(rows[0].find('.entry-note').text()).toBe('prescription');
    expect(rows[1].find('.entry-note').exists()).toBe(false);
  });

  it('dice che il server non conserva nulla, invece di restare vuoto', () => {
    const wrapper = mount(DefinitionListModal, {
      props: { isVisible: true, isLoading: false, title: 'Stored ADL 2 templates:', items: [] },
    });
    expect(wrapper.find('.empty').text()).toContain('Nothing stored');
  });

  it('prende la posizione sullo schermo che gli viene data', () => {
    // the three definition popups share this component: the sidebar says which
    // of the four staggered positions each one takes, and the CSS places them
    const classes = [1, 2, 3, 4].map((position) =>
      mount(DefinitionListModal, {
        props: { isVisible: true, isLoading: false, title: 'x:', items: [], position },
      }).get('.modal').classes().join(' ')
    );
    expect(classes).toEqual(['modal rmodal pos1', 'modal rmodal pos2', 'modal rmodal pos3', 'modal rmodal pos4']);
  });
});

describe('layout condiviso dei popup della sidebar di destra', () => {
  it('tutti e sei i popup agganciano il foglio di stile condiviso', () => {
    // modal-layout.css gives every popup a definite box, so its results can
    // always scroll inside it instead of growing past the window: the rmodal
    // class is what ties the component to that sheet
    const popups = [
      mount(EHRInfoModal, { props: { isVisible: true, isLoading: false, ehrData: [] } }),
      mount(TemplateInfoModal, { props: { isVisible: true, isLoading: false, templateData: [] } }),
      mount(CompositionInfoModal, { props: { isVisible: true, isLoading: false, compositionData: [] } }),
      mount(AQLInfoModal, { props: { isVisible: true, isLoading: false, aqlData: [] } }),
      mount(PartyInfoModal, { props: { isVisible: true, isLoading: false, partyData: [] } }),
      mount(DefinitionListModal, { props: { isVisible: true, isLoading: false, title: 'x:', items: [] } }),
    ];
    for (const popup of popups) {
      expect(popup.get('.modal').classes()).toContain('rmodal');
    }
  });
});
