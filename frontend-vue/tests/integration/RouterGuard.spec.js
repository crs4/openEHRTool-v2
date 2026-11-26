import { describe, it, expect, vi, beforeEach } from 'vitest';
import axios from 'axios';
import router from '@/router';
import { clearAuth } from '@/auth';
import { resetStorage, httpError } from '../support';

vi.mock('axios');

// router.push rejects when a guard redirects; we only care about the outcome.
async function goTo(path) {
  try {
    await router.push(path);
  } catch (error) {
    /* redirected by the guard */
  }
  return router.currentRoute.value.path;
}

describe('guard del router: le pagine richiedono una sessione valida', () => {
  beforeEach(async () => {
    resetStorage();
    clearAuth();
    axios.get = vi.fn();
    axios.post = vi.fn();
    await goTo('/login');
  });

  it('senza token /home reindirizza a /login e non chiama il backend', async () => {
    expect(await goTo('/home')).toBe('/login');
    expect(axios.get).not.toHaveBeenCalled();
  });

  it('token avanzato nel browser ma rifiutato dal backend: resta sul login', async () => {
    localStorage.setItem('authToken', 'tok-stale');
    axios.get.mockRejectedValue(httpError(401, { detail: 'Unauthorized' }));

    expect(await goTo('/home')).toBe('/login');
    expect(localStorage.getItem('authToken')).toBeNull();
  });

  it('token accettato dal backend: /home viene aperto', async () => {
    localStorage.setItem('authToken', 'tok-1');
    axios.get.mockResolvedValue({ status: 200, data: { username: 'tester' } });

    expect(await goTo('/home')).toBe('/home');
    expect(axios.get).toHaveBeenCalledTimes(1);
  });

  it('sessione già verificata: le navigazioni successive non ri-verificano', async () => {
    localStorage.setItem('authToken', 'tok-1');
    axios.get.mockResolvedValue({ status: 200, data: { username: 'tester' } });

    expect(await goTo('/home')).toBe('/home');
    expect(await goTo('/admin')).toBe('/admin');
    expect(axios.get).toHaveBeenCalledTimes(1);
  });

  it('backend irraggiungibile: nessuna pagina protetta viene aperta', async () => {
    localStorage.setItem('authToken', 'tok-1');
    axios.get.mockRejectedValue(new Error('Network Error'));

    expect(await goTo('/admin')).toBe('/login');
  });

  it('chi ha già una sessione valida non resta sulla pagina di login', async () => {
    localStorage.setItem('authToken', 'tok-1');
    axios.get.mockResolvedValue({ status: 200, data: { username: 'tester' } });

    expect(await goTo('/home')).toBe('/home');
    // un utente già in sessione non deve poter restare su /login
    expect(await goTo('/login')).toBe('/home');
  });
});
