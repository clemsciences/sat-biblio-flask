import {beforeEach, describe, expect, it, vi} from "vitest";
import {flushPromises, monter, reponse} from "./monter";
import CreationReferenceLivre from "@/components/reference_livre/CreationReferenceLivre.vue";
import LireReferenceLivre from "@/components/reference_livre/LireReferenceLivre.vue";
import CreationEnregistrementComplet from "@/components/enregistrement_complet/CreationEnregistrementComplet.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");

const STUBS = {SuggestionAuteur: true, ChampEditeurNormalise: true, ListeEntreesReference: true, ArkInput: true};
const AUTEUR = {value: 1, text: "Jean Dupont", first_name: "Jean", family_name: "Dupont"};

async function saisirMention(wrapper, texte) {
  const groupe = wrapper.findAll("[role=group], .mb-3, div")
    .filter((e) => e.text().startsWith("Auteurs tels qu'ils sont mentionnés") && e.findAll("input").length === 1);
  const champ = groupe.at(-1).find("input");
  const avant = champ.element.value;
  await champ.setValue(texte);
  return avant;
}

describe("Auteurs tels qu'ils sont mentionnés dans le livre", () => {
  beforeEach(() => vi.clearAllMocks());

  it("sont envoyés à la création d'une référence", async () => {
    api.createBookReference.mockReturnValue(reponse({id: 1}));
    const {wrapper} = monter(CreationReferenceLivre, {droit: 3, stubs: STUBS});
    await flushPromises();
    await saisirMention(wrapper, "J. D.");
    wrapper.vm.saveReference();
    expect(api.createBookReference.mock.calls[0][0].authors_form).toBe("J. D.");
  });

  it("sont affichés puis envoyés à la modification d'une référence", async () => {
    api.retrieveBookReference.mockReturnValue(reponse({reference: {
      authors: [AUTEUR], authors_form: "Jean Dupont", titre: "T", lieu_edition: "Tours", editeur: "Mame",
      annee: "1900", nb_page: "12", description: "", ark_name: ""}}));
    api.updateBookReference.mockReturnValue(reponse({}));
    const {wrapper} = monter(LireReferenceLivre, {droit: 3, route: {params: {id: "1"}}, stubs: STUBS});
    await flushPromises();
    expect(await saisirMention(wrapper, "J. D.")).toBe("Jean Dupont");
    wrapper.vm.updateReference();
    expect(api.updateBookReference.mock.calls[0][1].authors_form).toBe("J. D.");
  });

  it("sont envoyés à la création d'une entrée du catalogue", async () => {
    api.createBookRecordWithReference.mockReturnValue(reponse({id: 1}));
    const {wrapper} = monter(CreationEnregistrementComplet, {droit: 3, stubs: STUBS});
    await flushPromises();
    await saisirMention(wrapper, "J. D.");
    wrapper.vm.save();
    expect(api.createBookRecordWithReference.mock.calls[0][0].authors_form).toBe("J. D.");
  });
});
