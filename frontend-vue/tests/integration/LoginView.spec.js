import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import axios from 'axios';
import Login from '@/views/Login.vue';
import { makeRouter, blankRoutes, resetStorage, flush, httpError } from '../support';

vi.mock('axios');

function makeWrapper() {
  const router = makeRouter([
    ...blankRoutes(['/home', '/login']),
    { path: '/', redirect: '/login' },
  ]);
  const wrapper = mount(Login, { global: { plugins: [router] } });
  return { wrapper, router };
}

describe('Login (integration: flusso DOM)', () => {
  beforeEach(() => {
    resetStorage();
    axios.post = vi.fn();
  });

  it('compilazione del form e submit: salva il token e reindirizza a /home', async () => {
    axios.post.mockResolvedValue({ status: 200, data: { token: 'tok-xyz' } });
    const { wrapper, router } = makeWrapper();

    await wrapper.get('#username').setValue('tester');
    await wrapper.get('#password').setValue('secret');
    await wrapper.get('#url').setValue('http://ehrbase:8080/ehrbase/');
    await wrapper.get('form').trigger('submit');
    await flush();
    await router.isReady();

    expect(localStorage.getItem('authToken')).toBe('tok-xyz');
    expect(localStorage.getItem('username')).toBe('tester');
    expect(router.currentRoute.value.path).toBe('/home');
    expect(wrapper.find('.error-message').exists()).toBe(false);
  });

  it('credenziali errate: mostra l’errore e resta sul login', async () => {
    axios.post.mockRejectedValue(httpError(401, { detail: 'Invalid credentials' }));
    const { wrapper, router } = makeWrapper();

    await wrapper.get('#username').setValue('tester');
    await wrapper.get('#password').setValue('wrong');
    await wrapper.get('#url').setValue('http://ehrbase:8080/ehrbase/');
    await wrapper.get('form').trigger('submit');
    await flush();
    await router.isReady();

    expect(wrapper.get('.error-message').text()).toContain('Invalid credentials');
    expect(localStorage.getItem('authToken')).toBeNull();
    expect(router.currentRoute.value.path).not.toBe('/home');
  });

  it('URL con host irraggiungibile: mostra il dettaglio del backend', async () => {
    axios.post.mockRejectedValue(httpError(400, {
      detail: "Cannot reach the EHR server at 'locahost'. Check the URL you typed.",
    }));
    const { wrapper, router } = makeWrapper();

    await wrapper.get('#username').setValue('tester');
    await wrapper.get('#password').setValue('secret');
    await wrapper.get('#url').setValue('http://locahost:8080/ferroehr/');
    await wrapper.get('#platform').setValue('ferroehr');
    await wrapper.get('form').trigger('submit');
    await flush();
    await router.isReady();

    expect(wrapper.get('.error-message').text()).toContain("Cannot reach the EHR server at 'locahost'");
    expect(localStorage.getItem('authToken')).toBeNull();
    expect(router.currentRoute.value.path).not.toBe('/home');
  });
});
