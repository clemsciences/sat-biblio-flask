import {expect, it, vi} from "vitest";
import {createStore} from "vuex";
import {mount} from "@vue/test-utils";
import {createBootstrap} from "bootstrap-vue-next/plugins/createBootstrap";
import AccueilView from "@/components/AccueilView.vue";

vi.mock("@/services/api");

function texteDesActions(connected) {
  const store = createStore({state: {connected, connectionInfo: {
    first_name: "Camille", family_name: "Test", email: "camille@test.local", right: 1}}});
  const wrapper = mount(AccueilView, {global: {
    plugins: [createBootstrap(), store],
    stubs: {HorairesOuverture: true, IBiBook: true, IBiFilePlay: true, RouterLink: {template: "<a><slot/></a>"}}}});
  return {actions: wrapper.find(".actions").text(), page: wrapper.text()};
}

it("propose l'inscription et la connexion aux visiteurs", () => {
  const {actions, page} = texteDesActions(false);
  for (const texte of ["S'inscrire", "Se connecter", "Voir le calendrier"]) expect(actions).toContain(texte);
  expect(page).not.toContain("Connecté en tant que");
});

it("les remplace par le nom du compte une fois connecté", () => {
  const {actions, page} = texteDesActions(true);
  expect(actions).toBe("Voir le calendrier");
  expect(page).toContain("Connecté en tant que Camille Test");
});
