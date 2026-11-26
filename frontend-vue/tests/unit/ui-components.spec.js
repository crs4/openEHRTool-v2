import { describe, it, expect } from 'vitest';
import { mount } from '@vue/test-utils';
import MyCardComponent from '@/components/ui/MyCardComponent.vue';
import CardContent from '@/components/ui/CardContent.vue';
import RotateSquare2 from '@/components/ui/RotateSquare2.vue';
import Circle4Spinner from '@/components/ui/Circle4Spinner.vue';

describe('MyCardComponent', () => {
  it('renderizza lo slot passato', () => {
    const wrapper = mount(MyCardComponent, { slots: { default: 'contenuto' } });
    expect(wrapper.get('.card').text()).toBe('contenuto');
  });
});

describe('CardContent', () => {
  it('renderizza lo slot passato', () => {
    const wrapper = mount(CardContent, { slots: { default: 'dettaglio' } });
    expect(wrapper.get('.card-content').text()).toBe('dettaglio');
  });
});

describe('RotateSquare2', () => {
  it('renderizza l’elemento spinner', () => {
    const wrapper = mount(RotateSquare2, {
      props: { size: '40px', background: '#ff5733' },
    });
    expect(wrapper.find('.spinner').exists() || wrapper.html().includes('spinner')).toBe(true);
  });
});

describe('Circle4Spinner', () => {
  it('renderizza senza errori', () => {
    const wrapper = mount(Circle4Spinner);
    expect(wrapper.html().length).toBeGreaterThan(0);
  });
});
