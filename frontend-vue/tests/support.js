// Shared helpers for frontend tests (unit + integration).
import { createRouter, createMemoryHistory } from 'vue-router';
import { h } from 'vue';

// Minimal catch-all component used when a test router only needs to know
// that a path exists, without loading the real (heavy) view.
export const Blank = { name: 'Blank', render: () => h('div') };

export function resetStorage() {
  localStorage.clear();
  sessionStorage.clear();
}

// Router with in-memory history for component tests.
export function makeRouter(routes) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes,
  });
  return router;
}

// Build a router whose every path resolves to Blank, useful for sidebar/login
// navigation assertions (we only care about the resulting path).
// Route names mirror the real app ('/home' -> 'home') so push({ name }) works.
export function blankRoutes(paths) {
  return paths.map((path) => ({
    path,
    name: path.replace(/^\//, ''),
    component: Blank,
  }));
}

// Wait for pending promises/microtasks (and router navigation) to settle.
export async function flush() {
  await new Promise((resolve) => setTimeout(resolve, 0));
  for (let i = 0; i < 20; i++) {
    await Promise.resolve();
  }
}

// Build an axios-like rejection error with a response payload.
export function httpError(status, data = {}) {
  const error = new Error(`Request failed with status code ${status}`);
  error.response = { status, data };
  return error;
}
