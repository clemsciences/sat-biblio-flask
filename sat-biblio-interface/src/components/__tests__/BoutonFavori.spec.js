import {beforeEach, describe, expect, it, vi} from "vitest";
import {flushPromises, JETON, monter, reponse} from "./monter";
import BoutonFavori from "@/components/espace_personnel/BoutonFavori.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");

const FAVORI = {id: 5, id_enregistrement: 12, note: "", date_ajout: "2026-12-19T10:00:00", listes: []};
const LISTES = [{id: 1, nom: "Exposition"}, {id: 2, nom: "Article"}];

function bouton(wrapper) {
  return wrapper.find("button[aria-pressed]");
}

describe("BoutonFavori", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.retrieveFavoriEnregistrement.mockReturnValue(reponse({favori: null}));
    api.retrieveListesFavoris.mockReturnValue(reponse({listes: LISTES}));
  });

  it("ajoute l'ouvrage aux favoris", async () => {
    api.addFavori.mockReturnValue(reponse({favori: FAVORI}));
    const {wrapper} = monter(BoutonFavori, {props: {idEnregistrement: 12}});
    await flushPromises();
    expect(bouton(wrapper).text()).toContain("Ajouter à mes favoris");
    await bouton(wrapper).trigger("click");
    await flushPromises();
    expect(api.addFavori).toHaveBeenCalledWith({id_enregistrement: 12}, JETON);
    expect(bouton(wrapper).text()).toContain("Dans mes favoris");
    expect(bouton(wrapper).attributes("aria-pressed")).toBe("true");
  });

  it("retire un favori", async () => {
    api.retrieveFavoriEnregistrement.mockReturnValue(reponse({favori: FAVORI}));
    api.deleteFavori.mockReturnValue(reponse({}));
    const {wrapper} = monter(BoutonFavori, {props: {idEnregistrement: 12}});
    await flushPromises();
    await bouton(wrapper).trigger("click");
    await flushPromises();
    expect(api.deleteFavori).toHaveBeenCalledWith(5, JETON);
    expect(bouton(wrapper).text()).toContain("Ajouter à mes favoris");
  });

  it("enregistre une liste dès qu'elle est cochée", async () => {
    api.retrieveFavoriEnregistrement.mockReturnValue(reponse({favori: FAVORI}));
    api.updateFavori.mockReturnValue(reponse({favori: {...FAVORI, listes: [LISTES[1]]}}));
    const {wrapper} = monter(BoutonFavori, {props: {idEnregistrement: 12}});
    await flushPromises();
    await wrapper.findAll("button").find((b) => b.text() === "Note et listes").trigger("click");
    const cases = wrapper.findAll("input[type=checkbox]");
    expect(cases).toHaveLength(2);
    await cases[1].setValue(true);
    await flushPromises();
    expect(api.updateFavori).toHaveBeenCalledWith(5, {note: "", listes: [2]}, JETON);
  });

  it("enregistre tout de suite une liste créée depuis la fiche", async () => {
    api.retrieveFavoriEnregistrement.mockReturnValue(reponse({favori: FAVORI}));
    api.createListeFavoris.mockReturnValue(reponse({liste: {id: 3, nom: "Projet"}}));
    api.updateFavori.mockReturnValue(reponse({favori: {...FAVORI, listes: [{id: 3, nom: "Projet"}]}}));
    const {wrapper} = monter(BoutonFavori, {props: {idEnregistrement: 12}});
    await flushPromises();
    await wrapper.findAll("button").find((b) => b.text() === "Note et listes").trigger("click");
    await wrapper.find("input[aria-label='Nom de la nouvelle liste']").setValue(" Projet ");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(api.createListeFavoris).toHaveBeenCalledWith("Projet", JETON);
    expect(api.updateFavori).toHaveBeenCalledWith(5, {note: "", listes: [3]}, JETON);
  });
});
