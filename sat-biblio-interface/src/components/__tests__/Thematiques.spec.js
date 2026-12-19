import {beforeEach, describe, expect, it, vi} from "vitest";
import {flushPromises, JETON, monter, reponse} from "./monter";
import ChoixEnregistrement from "@/components/thematiques/ChoixEnregistrement.vue";
import LireThematique from "@/components/thematiques/LireThematique.vue";
import LiensOuvrage from "@/components/thematiques/LiensOuvrage.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");

const THEMATIQUE = {
  id: 3, titre: "Ponts de la Loire", description: "Les ponts", date_creation: "2026-12-19T10:00:00",
  date_derniere_modification: null, benevoles: [{id: 1, nom: "Camille Test"}],
  enregistrements: [{id: 101, cote: "A 1", titre: "Le pont Wilson", auteurs: "", annee: "", date_ajout: null,
    ajoute_par: ""}],
  demandes: [], n_notes: 0, peut_modifier: true, peut_supprimer: false,
};

function boutonNomme(wrapper, texte) {
  return wrapper.findAll("button").find((b) => b.text() === texte);
}

beforeEach(() => {
  vi.clearAllMocks();
  api.retrieveThematique.mockReturnValue(reponse({thematique: THEMATIQUE}));
  api.retrieveNotesThematique.mockReturnValue(reponse({notes: []}));
  api.retrieveBenevoles.mockReturnValue(reponse({benevoles: [{id: 1, nom: "Camille Test"}]}));
});

describe("ChoixEnregistrement", () => {
  beforeEach(() => {
    api.retrieveBookRecordsWithReference.mockReturnValue(reponse({enregistrements: []}));
  });

  it.each([
    ["a  12", "cote=A+12"],
    ["BBH 250", "cote=BBH+250"],
    ["pont Wilson", "titre=pont+Wilson"],
    ["A12", "titre=A12"],
  ])("« %s » cherche par %s", async (texte, attendu) => {
    const {wrapper} = monter(ChoixEnregistrement);
    await wrapper.find("input").setValue(texte);
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(api.retrieveBookRecordsWithReference.mock.calls[0][0]).toContain(attendu);
  });

  it("émet l'ouvrage choisi et grise ceux déjà présents", async () => {
    api.retrieveBookRecordsWithReference.mockReturnValue(reponse({enregistrements: [
      {id: 101, cote: "A 1", titre: "Le pont Wilson"}, {id: 102, cote: "B 2", titre: "Les ponts de Tours"}]}));
    const {wrapper} = monter(ChoixEnregistrement, {props: {exclus: [101]}});
    await wrapper.find("input").setValue("pont");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    const boutons = wrapper.findAll("li button");
    expect(boutons).toHaveLength(1);
    await boutons[0].trigger("click");
    expect(wrapper.emitted("choisir")[0]).toEqual([102]);
  });
});

describe("LireThematique", () => {
  const route = {params: {id: "3"}};

  it("affiche la thématique et ses ouvrages", async () => {
    const {wrapper} = monter(LireThematique, {route});
    await flushPromises();
    expect(api.retrieveThematique).toHaveBeenCalledWith(3, JETON);
    expect(wrapper.text()).toContain("Ponts de la Loire");
    expect(wrapper.text()).toContain("Le pont Wilson");
    expect(boutonNomme(wrapper, "Modifier")).toBeTruthy();
    expect(boutonNomme(wrapper, "Supprimer")).toBeUndefined();
  });

  it("n'offre aucune modification à qui n'est pas bénévole de la thématique", async () => {
    api.retrieveThematique.mockReturnValue(reponse({thematique: {...THEMATIQUE, peut_modifier: false}}));
    const {wrapper} = monter(LireThematique, {route});
    await flushPromises();
    expect(boutonNomme(wrapper, "Modifier")).toBeUndefined();
    expect(boutonNomme(wrapper, "Retirer")).toBeUndefined();
  });

  it("retire un ouvrage", async () => {
    api.removeEnregistrementThematique.mockReturnValue(reponse({thematique: {...THEMATIQUE, enregistrements: []}}));
    const {wrapper} = monter(LireThematique, {route});
    await flushPromises();
    await boutonNomme(wrapper, "Retirer").trigger("click");
    await flushPromises();
    expect(api.removeEnregistrementThematique).toHaveBeenCalledWith(3, 101, JETON);
    expect(wrapper.text()).toContain("Aucun ouvrage pour le moment.");
  });

  it("supprime la thématique après confirmation (gestionnaire)", async () => {
    api.retrieveThematique.mockReturnValue(reponse({thematique: {...THEMATIQUE, peut_supprimer: true}}));
    api.deleteThematique.mockReturnValue(reponse({}));
    const {wrapper, routeur} = monter(LireThematique, {route, droit: 4});
    await flushPromises();
    await boutonNomme(wrapper, "Supprimer").trigger("click");
    expect(api.deleteThematique).not.toHaveBeenCalled();
    await boutonNomme(wrapper, "Confirmer la suppression").trigger("click");
    await flushPromises();
    expect(api.deleteThematique).toHaveBeenCalledWith(3, JETON);
    expect(routeur.push).toHaveBeenCalledWith({name: "liste-thematiques"});
  });
});

describe("LiensOuvrage", () => {
  it("montre les thématiques et les demandes de l'ouvrage, et ajoute à une thématique", async () => {
    api.retrieveThematiquesEtDemandesEnregistrement.mockReturnValue(reponse({
      thematiques: [{id: 3, titre: "Ponts de la Loire", peut_modifier: true}],
      demandes: [{id: 7, objet: "Moulins du Cher"}],
    }));
    api.retrieveThematiques.mockReturnValue(reponse({thematiques: [
      {id: 3, titre: "Ponts de la Loire", peut_modifier: true}, {id: 4, titre: "Moulins", peut_modifier: true},
      {id: 5, titre: "Autre", peut_modifier: false}]}));
    api.addEnregistrementThematique.mockReturnValue(reponse({}));
    const {wrapper} = monter(LiensOuvrage, {props: {idEnregistrement: 101}});
    await flushPromises();
    expect(wrapper.text()).toContain("Ponts de la Loire");
    expect(wrapper.text()).toContain("Moulins du Cher");
    const options = wrapper.findAll("select option").map((o) => o.text());
    expect(options).toContain("Moulins");
    expect(options).not.toContain("Autre");             // non modifiable
    expect(options).not.toContain("Ponts de la Loire"); // déjà liée
    await wrapper.find("select").setValue("4");
    await boutonNomme(wrapper, "Ajouter à la thématique").trigger("click");
    await flushPromises();
    expect(api.addEnregistrementThematique).toHaveBeenCalledWith(4, 101, JETON);
  });
});
