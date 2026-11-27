// Session helpers shared by the router guard, the login view and every page.
//
// The token in localStorage is only a claim: the backend owns the session in
// Redis, so a protected page is opened only after /auth/session accepts the
// token. A stale, forged or logged-out token therefore never shows a page.
import axios from 'axios';
import { BACKEND_HOST } from '@/config';

const TOKEN_KEY = 'authToken';
const USERNAME_KEY = 'username';
const AUTH_FLAG_KEY = 'isAuthenticated';
const PLATFORM_KEY = 'platform';

// Token already accepted by the backend during this page load, so the guard
// does not call /auth/session on every navigation.
let verifiedToken = null;

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getUsername() {
  return localStorage.getItem(USERNAME_KEY);
}

// The openEHR platform of the current session ('ehrbase' | 'ferroehr').
// Pages use it to offer platform-specific methods (e.g. ADL2 on FerroEHR).
export function getPlatform() {
  return localStorage.getItem(PLATFORM_KEY) || 'ehrbase';
}

// Authorization header for the backend calls made by the pages.
export function authHeaders() {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export function clearAuth() {
  verifiedToken = null;
  localStorage.removeItem(TOKEN_KEY); // Remove stored token
  localStorage.removeItem(USERNAME_KEY); // Remove stored username
  localStorage.removeItem(AUTH_FLAG_KEY); // Remove authentication flag
  localStorage.removeItem(PLATFORM_KEY); // Remove platform of the session
}

// Called right after a successful login: the backend just created the session,
// so the token counts as verified and the guard does not re-check it.
export function saveSession(token, username, platform) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USERNAME_KEY, username);
  localStorage.setItem(AUTH_FLAG_KEY, 'true');
  localStorage.setItem(PLATFORM_KEY, platform || 'ehrbase');
  verifiedToken = token;
}

export function isSessionVerified() {
  const token = getToken();
  return Boolean(token) && verifiedToken === token;
}

// Asks the backend whether the stored token still maps to a live session.
// Returns false when the page must not be shown.
export async function verifySession() {
  const token = getToken();
  if (!token) {
    return false;
  }
  if (verifiedToken === token) {
    return true;
  }
  try {
    const response = await axios.get(`http://${BACKEND_HOST}/auth/session`, {
      headers: authHeaders(),
      timeout: 20000,
    });
    if (response.status === 200) {
      verifiedToken = token;
      // keep the local platform in sync with the backend session
      localStorage.setItem(PLATFORM_KEY, response.data.platform || 'ehrbase');
      return true;
    }
  } catch (error) {
    if (error.response && error.response.status === 401) {
      // The server rejected it (expired, logged out, signed with an old key).
      clearAuth();
      return false;
    }
    // Backend unreachable or CORS-blocked: fail closed, but keep the token so
    // the user can retry once the server is back.
    console.error('Cannot verify the session with the openEHRTool server:', error);
  }
  return false;
}
