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

describe('Login (unit)', () => {
  beforeEach(() => {
    resetStorage();
    vi.resetModules();
    axios.post = vi.fn();
  });

  it('invia username, password, url e platform a /auth/login', async () => {
    axios.post.mockResolvedValue({ status: 200, data: { token: 'tok-1' } });
    const { wrapper } = makeWrapper();
    wrapper.vm.username = 'tester';
    wrapper.vm.password = 'secret';
    wrapper.vm.url = 'http://ehrbase:8080/ehrbase/';
    await wrapper.vm.handleLogin();
    await flush();

    expect(axios.post).toHaveBeenCalledTimes(1);
    const [url, payload] = axios.post.mock.calls[0];
    expect(url).toBe('http://localhost:5000/auth/login');
    expect(payload).toEqual({
      username: 'tester',
      password: 'secret',
      url: 'http://ehrbase:8080/ehrbase/',
      platform: 'ehrbase',
    });
  });

  it('la platform selezionata viene inviata nel payload', async () => {
    axios.post.mockResolvedValue({ status: 200, data: { token: 'tok-1' } });
    const { wrapper } = makeWrapper();
    wrapper.vm.username = 'tester';
    wrapper.vm.password = 'secret';
    wrapper.vm.url = 'http://ferroehr:8080/ferroehr/';
    wrapper.vm.platform = 'ferroehr';
    await wrapper.vm.handleLogin();
    await flush();

    const [, payload] = axios.post.mock.calls[0];
    expect(payload.platform).toBe('ferroehr');
  });

  it('il dropdown platform offre ehrbase e ferroehr, con ehrbase di default', () => {
    const { wrapper } = makeWrapper();
    const select = wrapper.get('#platform');
    const options = select.findAll('option').map((o) => o.element.value);
    expect(options).toEqual(['ehrbase', 'ferroehr']);
    expect(wrapper.vm.platform).toBe('ehrbase');
  });

  it('login riuscito salva token e utente e va a /home', async () => {
    axios.post.mockResolvedValue({ status: 200, data: { token: 'tok-1' } });
    const { wrapper, router } = makeWrapper();
    wrapper.vm.username = 'tester';
    wrapper.vm.password = 'secret';
    wrapper.vm.url = 'http://ehrbase:8080/ehrbase/';
    await wrapper.vm.handleLogin();
    await flush();
    await router.isReady();

    expect(localStorage.getItem('authToken')).toBe('tok-1');
    expect(localStorage.getItem('username')).toBe('tester');
    expect(router.currentRoute.value.path).toBe('/home');
  });

  it('login fallito mostra un messaggio d’errore e non salva nulla', async () => {
    axios.post.mockRejectedValue(httpError(401, { detail: 'Invalid credentials' }));
    const { wrapper, router } = makeWrapper();
    wrapper.vm.username = 'tester';
    wrapper.vm.password = 'wrong';
    wrapper.vm.url = 'http://ehrbase:8080/ehrbase/';
    await wrapper.vm.handleLogin();
    await flush();
    await router.isReady();

    expect(wrapper.vm.errorMessage).toContain('Invalid credentials');
    expect(localStorage.getItem('authToken')).toBeNull();
    expect(router.currentRoute.value.path).not.toBe('/home');
  });

  it('un 400 con detail mostra il motivo (host errato o irraggiungibile)', async () => {
    axios.post.mockRejectedValue(httpError(400, {
      detail: "Cannot reach the EHR server at 'locahost'. Check the URL you typed.",
    }));
    const { wrapper, router } = makeWrapper();
    wrapper.vm.username = 'tester';
    wrapper.vm.password = 'secret';
    wrapper.vm.url = 'http://locahost:8080/ferroehr/';
    wrapper.vm.platform = 'ferroehr';
    await wrapper.vm.handleLogin();
    await flush();
    await router.isReady();

    expect(wrapper.vm.errorMessage).toContain('locahost');
    expect(localStorage.getItem('authToken')).toBeNull();
  });

  it('un 400 senza detail usa il messaggio generico', async () => {
    axios.post.mockRejectedValue(httpError(400, {}));
    const { wrapper } = makeWrapper();
    wrapper.vm.username = 'tester';
    wrapper.vm.password = 'secret';
    wrapper.vm.url = 'http://ehrbase:8080/ehrbase/';
    await wrapper.vm.handleLogin();
    await flush();

    expect(wrapper.vm.errorMessage).toBe('Login rejected by the server (HTTP 400).');
  });

  it('risposta 200 senza token non effettua il redirect', async () => {
    axios.post.mockResolvedValue({ status: 200, data: {} });
    const { wrapper, router } = makeWrapper();
    wrapper.vm.username = 'tester';
    wrapper.vm.password = 'secret';
    wrapper.vm.url = 'http://ehrbase:8080/ehrbase/';
    await wrapper.vm.handleLogin();
    await flush();
    await router.isReady();

    expect(localStorage.getItem('authToken')).toBeNull();
    expect(router.currentRoute.value.path).not.toBe('/home');
  });
});
