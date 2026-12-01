import { createRouter, createWebHistory } from 'vue-router';
import Login from '@/views/Login.vue';
import HomePage from '@/views/HomePage.vue';
import EHRPage from '@/views/EHRPage.vue';
import TemplatePage from '@/views/TemplatePage.vue';
import CompositionPage from '@/views/CompositionPage.vue';
import AQLPage from '@/views/AQLPage.vue';
import LOGPage from '@/views/LOGPage.vue';
import ADMINPage from '@/views/ADMINPage.vue';
import FORMPage from '@/views/FORMPage.vue';
import CONTRIBPage from '@/views/CONTRIBPage.vue';
import DemographicPage from '@/views/DemographicPage.vue';
import ArchetypePage from '@/views/ArchetypePage.vue';
import TerminologyPage from '@/views/TerminologyPage.vue';
import MessagePage from '@/views/MessagePage.vue';
import { getToken, verifySession } from '@/auth';

const routes = [
  {
    path: '/',
    redirect: '/login',
  },
  {
    path: '/login',
    name: 'login',
    component: Login,
  },
  {
    path: '/home',
    name: 'home',
    component: HomePage,
    meta: { sidebarIndex: 1 }, // Home icon is index 1
  },
  {
    path: '/ehr',
    name: 'ehr',
    component: EHRPage,
    meta: { sidebarIndex: 2 }, // EHR icon is index 2
  },
  {
    path: '/template',
    name: 'template',
    component: TemplatePage,
    meta: { sidebarIndex: 3 }, // Template icon is index 3
  },
  {
    path: '/composition',
    name: 'composition',
    component: CompositionPage,
    meta: { sidebarIndex: 4 }, // Composition icon is index 4
  },
  {
    path: '/query',
    name: 'query',
    component: AQLPage,
    meta: { sidebarIndex: 5 }, // Query icon is index 5
  },
  {
    path: '/form',
    name: 'form',
    component: FORMPage,
    meta: { sidebarIndex: 6 } // Form icon is index 6
  },
  {
    path: '/contribution',
    name: 'contribution',
    component: CONTRIBPage,
    meta: { sidebarIndex: 7 } // Contribution icon is index 7
  },
  {
    path: '/admin',
    name: 'admin',
    component: ADMINPage,
    meta: { sidebarIndex: 8 } // Admin icon is index 8
  },
  {
    path: '/demographic',
    name: 'demographic',
    component: DemographicPage,
    meta: { sidebarIndex: 9 } // Demographic icon is index 9
  },
  {
    path: '/archetype',
    name: 'archetype',
    component: ArchetypePage,
    meta: { sidebarIndex: 10 } // Archetype icon is index 10
  },
  {
    path: '/terminology',
    name: 'terminology',
    component: TerminologyPage,
    meta: { sidebarIndex: 11 } // Terminology icon is index 11
  },
  {
    path: '/message',
    name: 'message',
    component: MessagePage,
    meta: { sidebarIndex: 12 } // Message icon is index 12
  },
  {
    path: '/log',
    name: 'log',
    component: LOGPage,
    meta: { sidebarIndex: 13 } // Log icon is always the last (index 13)
  },

];

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
});

// Global guard: protected pages require a session the backend still accepts.
// Checking localStorage alone is not enough: a leftover or hand-made token
// would open the pages, so the token is verified against /auth/session the
// first time a page is opened (see src/auth.js).
router.beforeEach(async (to) => {
  const onLogin = to.name === 'login';
  if (!getToken()) {
    return onLogin ? true : { name: 'login' };
  }
  if (await verifySession()) {
    // Already signed in: the login page is not needed.
    return onLogin ? { name: 'home' } : true;
  }
  return onLogin ? true : { name: 'login' };
});

export default router;

