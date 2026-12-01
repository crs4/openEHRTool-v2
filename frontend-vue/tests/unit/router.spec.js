import { describe, it, expect } from 'vitest';
import router from '@/router';

describe('router: tabella rotte', () => {
  it('/ reindirizza a /login', () => {
    const root = router.getRoutes().find((r) => r.path === '/');
    expect(root.redirect).toBe('/login');
  });

  const expectedIndex = [
    ['/home', 1],
    ['/ehr', 2],
    ['/template', 3],
    ['/composition', 4],
    ['/query', 5],
    ['/form', 6],
    ['/contribution', 7],
    ['/admin', 8],
    ['/demographic', 9],
    ['/archetype', 10],
    ['/terminology', 11],
    ['/message', 12],
    ['/log', 13],
  ];

  it.each(expectedIndex)('%s dichiara sidebarIndex %i', (path, index) => {
    const route = router.getRoutes().find((r) => r.path === path);
    expect(route).toBeDefined();
    expect(route.meta.sidebarIndex).toBe(index);
  });

  it('tutte le rotte dei menu puntano a un componente', () => {
    for (const [path] of expectedIndex) {
      const route = router.getRoutes().find((r) => r.path === path);
      expect(route.components.default).toBeDefined();
    }
  });
});
