import {describe, expect, it} from "vitest";
import {mount} from "@vue/test-utils";
import {createBootstrap} from "bootstrap-vue-next/plugins/createBootstrap";
import AuteurFormulaire from "@/components/auteur/AuteurFormulaire.vue";
import {Author} from "@/services/objectManager";

function auteur(champs = {}) {
  return Object.assign(new Author(), {first_name: "Jean", family_name: "Dupont"}, champs);
}

function monter(props) {
  return mount(AuteurFormulaire, {props: {onSubmit: () => {}, ...props}, global: {plugins: [createBootstrap()]}});
}

describe("AuteurFormulaire — biographie", () => {
  it("propose la biographie à qui peut modifier et émet la saisie", async () => {
    const wrapper = monter({auteur: auteur({biography: "Archéologue."})});
    const champ = wrapper.find("textarea#auteur-biographie");
    expect(champ.element.value).toBe("Archéologue.");
    expect(champ.attributes("maxlength")).toBe("10000");
    await champ.setValue("Archéologue tourangeau.");
    expect(wrapper.emitted("update:biography").at(-1)).toEqual(["Archéologue tourangeau."]);
  });

  it("affiche la biographie en texte à qui ne peut pas modifier", () => {
    const wrapper = monter({auteur: auteur({biography: "Né à Tours.\nMort à Paris."}), disabled: true});
    expect(wrapper.find("textarea").exists()).toBe(false);
    expect(wrapper.find(".biographie").text()).toBe("Né à Tours.\nMort à Paris.");
  });

  it("n'affiche rien sans biographie en lecture seule", () => {
    const wrapper = monter({auteur: auteur(), disabled: true});
    expect(wrapper.text()).not.toContain("Biographie");
  });
});

describe("Author.cleaned", () => {
  it("envoie la biographie sans espaces autour", () => {
    expect(auteur({biography: "  Archéologue.  "}).cleaned().biography).toBe("Archéologue.");
    expect(new Author().cleaned().biography).toBe("");
  });
});
