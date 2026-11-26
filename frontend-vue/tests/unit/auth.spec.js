import { describe, it, expect, vi, beforeEach } from 'vitest';
import axios from 'axios';
import {
  authHeaders,
  clearAuth,
  getToken,
  isSessionVerified,
  saveSession,
  verifySession,
} from '@/auth';
import { resetStorage, httpError } from '../support';

vi.mock('axios');

describe('auth: helpers di sessione', () => {
  beforeEach(() => {
    resetStorage();
    clearAuth(); // azzera anche il token già verificato
    axios.get = vi.fn();
  });

  it('saveSession salva token e utente e li marca come verificati', () => {
    saveSession('tok-1', 'tester');

    expect(getToken()).toBe('tok-1');
    expect(localStorage.getItem('username')).toBe('tester');
    expect(localStorage.getItem('isAuthenticated')).toBe('true');
    expect(isSessionVerified()).toBe(true);
    expect(authHeaders()).toEqual({ Authorization: 'Bearer tok-1' });
  });

  it('clearAuth rimuove tutto e azzera la verifica', () => {
    saveSession('tok-1', 'tester');
    clearAuth();

    expect(getToken()).toBeNull();
    expect(localStorage.getItem('username')).toBeNull();
    expect(isSessionVerified()).toBe(false);
    expect(authHeaders()).toEqual({});
  });

  it('senza token non chiama il backend e nega l’accesso', async () => {
    expect(await verifySession()).toBe(false);
    expect(axios.get).not.toHaveBeenCalled();
  });

  it('token accettato dal backend: accesso concesso e verifica messa in cache', async () => {
    saveSession('tok-1', 'tester');
    clearAuth();
    localStorage.setItem('authToken', 'tok-1');
    axios.get.mockResolvedValue({ status: 200, data: { username: 'tester' } });

    expect(await verifySession()).toBe(true);
    expect(await verifySession()).toBe(true);

    expect(axios.get).toHaveBeenCalledTimes(1);
    const [url, config] = axios.get.mock.calls[0];
    expect(url).toBe('http://localhost:5000/auth/session');
    expect(config.headers).toEqual({ Authorization: 'Bearer tok-1' });
  });

  it('token rifiutato (401): accesso negato e token rimosso', async () => {
    localStorage.setItem('authToken', 'tok-stale');
    axios.get.mockRejectedValue(httpError(401, { detail: 'Unauthorized' }));

    expect(await verifySession()).toBe(false);
    expect(getToken()).toBeNull();
  });

  it('backend irraggiungibile: accesso negato ma token conservato', async () => {
    localStorage.setItem('authToken', 'tok-1');
    axios.get.mockRejectedValue(new Error('Network Error'));

    expect(await verifySession()).toBe(false);
    expect(getToken()).toBe('tok-1');
  });
});
