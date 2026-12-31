// Montage des composants pour les tests : BootstrapVueNext, un store, une route et un routeur factices.
import {flushPromises, mount, RouterLinkStub} from "@vue/test-utils";
import {createBootstrap} from "bootstrap-vue-next/plugins/createBootstrap";
import {vi} from "vitest";

export const JETON = "jeton-de-test";

export function monter(composant, {route = {}, droit = 2, idUtilisateur = 1, props = {}} = {}) {
  const routeur = {push: vi.fn(() => Promise.resolve()), replace: vi.fn(() => Promise.resolve())};
  const store = {
    state: {connected: true, connectionInfo: {token: JETON, id: idUtilisateur, right: droit}},
    getters: {
      getUserRight: droit,
      canContribute: droit >= 2,
      canEdit: droit >= 3,
      canManage: droit >= 4,
      isAdmin: droit >= 5,
    },
  };
  const wrapper = mount(composant, {
    props,
    global: {
      plugins: [createBootstrap()],
      directives: {bTooltip: {}, bToggle: {}},
      stubs: {RouterLink: RouterLinkStub, "router-link": RouterLinkStub},
      mocks: {
        $store: store,
        $route: {params: {}, query: {}, ...route},
        $router: routeur,
      },
    },
  });
  return {wrapper, routeur, store};
}

export function reponse(data) {
  return Promise.resolve({data: {success: true, ...data}});
}

export function echec(status, message) {
  const erreur = new Error(message);
  erreur.response = {status, data: {success: false, message}};
  return Promise.reject(erreur);
}

export {flushPromises};
