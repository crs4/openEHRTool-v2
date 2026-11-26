import { describe, it, expect, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import UserInfoModal from '@/components/UserInfoModal.vue';
import { resetStorage } from '../support';

function makeWrapper(isVisible = true) {
  return mount(UserInfoModal, {
    props: { isVisible, user: { name: 'tester' } },
  });
}

describe('UserInfoModal', () => {
  beforeEach(() => resetStorage());

  it('non renderizza nulla quando isVisible è false', () => {
    const wrapper = makeWrapper(false);
    expect(wrapper.find('.modal').exists()).toBe(false);
  });

  it('mostra il nome utente quando isVisible è true', () => {
    const wrapper = makeWrapper(true);
    expect(wrapper.text()).toContain('tester');
  });

  function buttonByText(wrapper, label) {
    return wrapper.findAll('button').find((b) => b.text() === label);
  }

  it('emette close-modal al click su Close', async () => {
    const wrapper = makeWrapper(true);
    await buttonByText(wrapper, 'Close').trigger('click');
    expect(wrapper.emitted('close-modal')).toHaveLength(1);
  });

  it('emette logout al click su Logout', async () => {
    const wrapper = makeWrapper(true);
    await buttonByText(wrapper, 'Logout').trigger('click');
    expect(wrapper.emitted('logout')).toHaveLength(1);
  });
});
