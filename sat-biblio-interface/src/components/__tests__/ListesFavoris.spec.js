import {beforeEach, describe, expect, it, vi} from "vitest";
import {flushPromises, JETON, monter, reponse} from "./monter";
import MesFavoris from "@/components/espace_personnel/MesFavoris.vue";
import MesListesFavoris from "@/components/espace_personnel/MesListesFavoris.vue";
import LireListeFavoris from "@/components/espace_personnel/LireListeFavoris.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");

const ENR = (id, cote, titre) => ({id, cote, titre, auteurs: "Jean Dupont", annee: "1900"});
const LISTE = {id: 1, nom: "Exposition", description: "Ponts de la Loire", date_creation: "2026-12-19T10:00:00",
  n_favoris: 1};
const F1 = {id: 11, id_enregistrement: 101, enregistrement: ENR(101, "A 1", "Le pont Wilson"), note: "à montrer",
  date_ajout: "2026-12-19T10:00:00", listes: [{id: 1, nom: "Exposition"}]};
const F2 = {id: 12, id_enregistrement: 102, enregistrement: ENR(102, "B 2", "Les ponts de Tours"), note: "",
  date_ajout: "2026-12-19T11:00:00", listes: []};

function boutonNomme(wrapper, texte) {
  return wrapper.findAll("button").find((b) => b.text() === texte);
}

beforeEach(() => {
  vi.clearAllMocks();
  api.retrieveFavoris.mockReturnValue(reponse({favoris: [F1, F2]}));
  api.retrieveListesFavoris.mockReturnValue(reponse({listes: [LISTE]}));
  api.retrieveListeFavoris.mockReturnValue(reponse({liste: LISTE, favoris: [F1]}));
});

describe("MesFavoris", () => {
  it("liste tous les favoris, sans filtre par liste", async () => {
    const {wrapper} = monter(MesFavoris);
    await flushPromises();
    expect(api.retrieveFavoris).toHaveBeenCalledWith({}, JETON);
    expect(wrapper.text()).toContain("Le pont Wilson");
    expect(wrapper.text()).toContain("Les ponts de Tours");
    expect(wrapper.text()).not.toContain("Nouvelle liste");
  });

  it("renvoie vers la page de chaque liste du favori", async () => {
    const {wrapper} = monter(MesFavoris);
    await flushPromises();
    const liens = wrapper.findAllComponents({name: "RouterLinkStub"}).map((l) => l.props("to"));
    expect(liens).toContainEqual({name: "lire-liste-de-favoris", params: {id: 1}});
    expect(liens).toContainEqual({name: "mes-listes-de-favoris"});
  });

  it("modifie la note et les listes d'un favori", async () => {
    api.updateFavori.mockReturnValue(reponse({favori: {...F2, note: "x", listes: [{id: 1, nom: "Exposition"}]}}));
    const {wrapper} = monter(MesFavoris);
    await flushPromises();
    await wrapper.findAll("button").filter((b) => b.text() === "Note et listes")[1].trigger("click");
    await wrapper.find("textarea").setValue("x");
    await wrapper.find("input[type=checkbox]").setValue(true);
    await boutonNomme(wrapper, "Enregistrer").trigger("click");
    await flushPromises();
    expect(api.updateFavori).toHaveBeenCalledWith(12, {note: "x", listes: [1]}, JETON);
  });

  it("retire un favori", async () => {
    api.deleteFavori.mockReturnValue(reponse({}));
    const {wrapper} = monter(MesFavoris);
    await flushPromises();
    await wrapper.findAll("button").filter((b) => b.text() === "Retirer des favoris")[0].trigger("click");
    await flushPromises();
    expect(api.deleteFavori).toHaveBeenCalledWith(11, JETON);
    expect(wrapper.text()).not.toContain("Le pont Wilson");
  });
});

describe("MesListesFavoris", () => {
  it("affiche une carte par liste", async () => {
    const {wrapper} = monter(MesListesFavoris);
    await flushPromises();
    expect(wrapper.text()).toContain("Exposition");
    expect(wrapper.text()).toContain("Ponts de la Loire");
    expect(wrapper.text()).toContain("1 ouvrage");
  });

  it("crée une liste et ouvre sa page", async () => {
    api.createListeFavoris.mockReturnValue(reponse({liste: {...LISTE, id: 4}}));
    const {wrapper, routeur} = monter(MesListesFavoris);
    await flushPromises();
    await wrapper.find("input[aria-label='Nom de la nouvelle liste']").setValue(" Article ");
    await wrapper.find("input[aria-label='Description de la nouvelle liste']").setValue("Pour le bulletin");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(api.createListeFavoris).toHaveBeenCalledWith("Article", JETON, "Pour le bulletin");
    expect(routeur.push).toHaveBeenCalledWith({name: "lire-liste-de-favoris", params: {id: 4}});
  });

  it("demande confirmation avant de supprimer une liste", async () => {
    api.deleteListeFavoris.mockReturnValue(reponse({}));
    const {wrapper} = monter(MesListesFavoris);
    await flushPromises();
    await boutonNomme(wrapper, "Supprimer").trigger("click");
    expect(api.deleteListeFavoris).not.toHaveBeenCalled();
    await boutonNomme(wrapper, "Supprimer la liste ?").trigger("click");
    await flushPromises();
    expect(api.deleteListeFavoris).toHaveBeenCalledWith(1, JETON);
    expect(wrapper.text()).not.toContain("Ponts de la Loire");
  });
});

describe("LireListeFavoris", () => {
  const route = {params: {id: "1"}};

  it("affiche la liste, sa description et ses ouvrages", async () => {
    const {wrapper} = monter(LireListeFavoris, {route});
    await flushPromises();
    expect(api.retrieveListeFavoris).toHaveBeenCalledWith(1, "cote", JETON);
    expect(wrapper.find("h1").text()).toBe("Exposition");
    expect(wrapper.text()).toContain("Ponts de la Loire");
    expect(wrapper.text()).toContain("Le pont Wilson");
  });

  it("ne propose que les favoris absents de la liste", async () => {
    const {wrapper} = monter(LireListeFavoris, {route});
    await flushPromises();
    const options = wrapper.findAll("select option").map((o) => o.text());
    expect(options).toEqual(["Choisir un favori à ajouter", "B 2 — Les ponts de Tours"]);
  });

  it("ajoute un favori à la liste", async () => {
    api.addFavoriAListe.mockReturnValue(reponse({}));
    const {wrapper} = monter(LireListeFavoris, {route});
    await flushPromises();
    await wrapper.find("select").setValue("12");
    await wrapper.find("select").element.closest("form").dispatchEvent(new Event("submit"));
    await flushPromises();
    expect(api.addFavoriAListe).toHaveBeenCalledWith(1, 12, JETON);
  });

  it("retire un ouvrage de la liste", async () => {
    api.removeFavoriDeListe.mockReturnValue(reponse({liste: {...LISTE, n_favoris: 0}}));
    const {wrapper} = monter(LireListeFavoris, {route});
    await flushPromises();
    await boutonNomme(wrapper, "Retirer de la liste").trigger("click");
    await flushPromises();
    expect(api.removeFavoriDeListe).toHaveBeenCalledWith(1, 11, JETON);
    expect(wrapper.findAll("ul li")).toHaveLength(0);
    expect(wrapper.text()).toContain("Cette liste est vide.");
  });

  it("trie par date d'ajout", async () => {
    const {wrapper} = monter(LireListeFavoris, {route});
    await flushPromises();
    await wrapper.find("input[type=radio][value=date]").setValue(true);
    await flushPromises();
    expect(api.retrieveListeFavoris).toHaveBeenLastCalledWith(1, "date", JETON);
  });

  it("modifie le nom et la description", async () => {
    api.updateListeFavoris.mockReturnValue(reponse({liste: {...LISTE, nom: "Expo 2027", description: ""}}));
    const {wrapper} = monter(LireListeFavoris, {route});
    await flushPromises();
    await boutonNomme(wrapper, "Modifier").trigger("click");
    await wrapper.find("input[aria-label='Nom de la liste']").setValue("Expo 2027 ");
    await wrapper.find("textarea[aria-label='Description de la liste']").setValue("");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(api.updateListeFavoris).toHaveBeenCalledWith(1, {nom: "Expo 2027", description: ""}, JETON);
    expect(wrapper.find("h1").text()).toBe("Expo 2027");
  });

  it.each([
    ["Exporter en PDF", "pdf", true, "1"],
    ["Exporter en PDF", "pdf", false, "0"],
    ["Exporter en Excel", "xlsx", false, "0"],
  ])("%s (notes : %s)", async (texte, format, avecNotes, notes) => {
    api.exportListeFavoris.mockReturnValue(reponse({}).then(() => ({data: new Blob(["x"])})));
    URL.createObjectURL = vi.fn(() => "blob:x");
    URL.revokeObjectURL = vi.fn();
    const clic = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    const {wrapper} = monter(LireListeFavoris, {route});
    await flushPromises();
    if (avecNotes) await wrapper.find("input[type=checkbox]").setValue(true);
    await boutonNomme(wrapper, texte).trigger("click");
    await flushPromises();
    expect(api.exportListeFavoris).toHaveBeenCalledWith(1, {format, notes, tri: "cote"}, JETON);
    expect(clic).toHaveBeenCalled();
    clic.mockRestore();
  });

  it("supprime la liste après confirmation et revient aux listes", async () => {
    api.deleteListeFavoris.mockReturnValue(reponse({}));
    const {wrapper, routeur} = monter(LireListeFavoris, {route});
    await flushPromises();
    await boutonNomme(wrapper, "Supprimer la liste").trigger("click");
    expect(api.deleteListeFavoris).not.toHaveBeenCalled();
    await boutonNomme(wrapper, "Supprimer").trigger("click");
    await flushPromises();
    expect(api.deleteListeFavoris).toHaveBeenCalledWith(1, JETON);
    expect(routeur.push).toHaveBeenCalledWith({name: "mes-listes-de-favoris"});
  });
});
