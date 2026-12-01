import { describe, it, expect, beforeEach } from 'vitest';
import { mount } from '@vue/test-utils';
import LeftSidebar from '@/components/LeftSidebar.vue';
import { makeRouter, blankRoutes, resetStorage, flush } from '../support';

const PATHS = [
  '/home', '/ehr', '/template', '/composition', '/query',
  '/form', '/contribution', '/admin', '/log', '/demographic', '/archetype', '/terminology',
];

function makeWrapper(path = '/home') {
  const router = makeRouter([...blankRoutes(PATHS), { path: '/', redirect: '/home' }]);
  const wrapper = mount(LeftSidebar, {
    global: { plugins: [router] },
    props: {},
  });
  const ready = router.push(path);
  return { wrapper, router, ready };
}

describe('LeftSidebar', () => {
  beforeEach(() => resetStorage());

  it('selectIcon(0) apre il modal utente invece di navigare', async () => {
    const { wrapper, router, ready } = makeWrapper('/home');
    await ready;
    wrapper.vm.selectIcon(0);
    expect(wrapper.emitted('open-user-info')).toHaveLength(1);
    expect(router.currentRoute.value.path).toBe('/home');
  });

  const navigation = [
    [1, '/home'],
    [2, '/ehr'],
    [3, '/template'],
    [4, '/composition'],
    [5, '/query'],
    [6, '/form'],
    [7, '/contribution'],
    [8, '/admin'],
    [9, '/demographic'],
    [10, '/archetype'],
    [11, '/terminology'],
    [12, '/message'],
    [13, '/log'],
  ];

  it.each(navigation)('selectIcon(%i) naviga a %s', async (index, path) => {
    const { wrapper, router, ready } = makeWrapper('/home');
    await ready;
    wrapper.vm.selectIcon(index);
    await flush();
    expect(router.currentRoute.value.path).toBe(path);
  });

  it('selectIcon con indice sconosciuto non fa nulla', async () => {
    const { wrapper, router, ready } = makeWrapper('/home');
    await ready;
    wrapper.vm.selectIcon(99);
    expect(wrapper.emitted('open-user-info')).toBeUndefined();
    expect(router.currentRoute.value.path).toBe('/home');
  });

  it('activeIndex usa meta.sidebarIndex della rotta corrente', async () => {
    const router = makeRouter([
      ...blankRoutes(PATHS.filter((p) => p !== '/log')),
      { path: '/log', name: 'log', component: { render: () => null }, meta: { sidebarIndex: 13 } },
    ]);
    const wrapper = mount(LeftSidebar, { global: { plugins: [router] } });
    await router.push('/log');
    expect(wrapper.vm.activeIndex).toBe(13);
  });

  it('activeIndex vale 1 quando la rotta non ha sidebarIndex', async () => {
    const { wrapper, router } = makeWrapper('/home');
    await router.isReady();
    expect(wrapper.vm.activeIndex).toBe(1);
  });
});
