import {describe, expect, it, vi} from "vitest";
import {monter} from "./monter";
import ReferenceLivreFormulaire from "@/components/reference_livre/ReferenceLivreFormulaire.vue";
import EnregistrementCompletFormulaire from "@/components/enregistrement_complet/EnregistrementCompletFormulaire.vue";
import {BookRecordWithReference, BookReference} from "@/services/objectManager";

vi.mock("@/services/api");

const STUBS = {SuggestionAuteur: true, ChampEditeurNormalise: true};

describe.each([
  ["référence", ReferenceLivreFormulaire, "reference", BookReference],
  ["entrée du catalogue", EnregistrementCompletFormulaire, "recordWithReference", BookRecordWithReference],
])("nombre de pages, formulaire %s", (_, composant, prop, Modele) => {
  const formulaire = (nb_page, disabled = false) => monter(composant, {
    props: {[prop]: Object.assign(new Modele(), {nb_page}), disabled}, stubs: STUBS,
  }).wrapper;
  const champ = (wrapper) => wrapper.find("input[placeholder=Inconnu]");

  it.each(["-1", -1, "", null])("peut être saisi quand il est inconnu (%j)", async (inconnu) => {
    const wrapper = formulaire(inconnu);
    expect(champ(wrapper).element.value).toBe("");
    await champ(wrapper).setValue("350");
    expect(wrapper.emitted("update:nb_page").at(-1)).toEqual(["350"]);
  });

  it("est affiché quand il est connu, et reste intact sans saisie", () => {
    const wrapper = formulaire("126", true);
    expect(champ(wrapper).element.value).toBe("126");
    expect(champ(wrapper).element.disabled).toBe(true);
    expect(formulaire("-1").emitted("update:nb_page")).toBeUndefined();
  });
});
