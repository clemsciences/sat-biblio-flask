import {beforeEach, describe, expect, it, vi} from "vitest";
import {flushPromises, JETON, monter, reponse} from "./monter";
import LireDemande from "@/components/demandes/LireDemande.vue";
import MesRecherches from "@/components/espace_personnel/MesRecherches.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");

const DEMANDE = {
  id: 7, objet: "Moulins du Cher", texte_demande: "Où trouver ?", texte_reponse: "", canal: "courriel", statut: "",
  date_reception: "2026-12-01", date_reponse: null, benevole: {id: 1, nom: "Camille Test"},
  createur: "Camille Test", date_creation: "2026-12-19T10:00:00", date_derniere_modification: null,
  enregistrements: [], thematiques: [], fichiers: [], peut_supprimer: true,
};

function boutonNomme(wrapper, texte) {
  return wrapper.findAll("button").find((b) => b.text() === texte);
}

beforeEach(() => {
  vi.clearAllMocks();
  api.retrieveBenevoles.mockReturnValue(reponse({benevoles: [{id: 1, nom: "Camille Test"}, {id: 2, nom: "Dominique"}]}));
  api.retrieveThematiques.mockReturnValue(reponse({thematiques: [{id: 3, titre: "Moulins"}]}));
  api.retrieveDemandeBibliographique.mockReturnValue(reponse({demande: DEMANDE}));
});

describe("LireDemande", () => {
  it("rappelle de ne pas saisir l'identité du demandeur", async () => {
    const {wrapper} = monter(LireDemande, {route: {params: {}}});
    await flushPromises();
    expect(wrapper.text()).toContain("Ne saisissez ni le nom ni les coordonnées du demandeur");
  });

  it("crée une demande, avec l'utilisateur comme bénévole par défaut, puis l'ouvre", async () => {
    api.createDemandeBibliographique.mockReturnValue(reponse({demande: {...DEMANDE, id: 9}}));
    const {wrapper, routeur} = monter(LireDemande, {route: {params: {}}, idUtilisateur: 1});
    await flushPromises();
    await wrapper.find("#demande-objet").setValue("  Moulins du Cher ");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    const envoye = api.createDemandeBibliographique.mock.calls[0][0];
    expect(envoye.objet).toBe("Moulins du Cher");
    expect(envoye.id_benevole).toBe(1);
    expect(routeur.replace).toHaveBeenCalledWith({name: "lire-demande-bibliographique", params: {id: 9}});
  });

  it("charge et enregistre une demande existante", async () => {
    api.updateDemandeBibliographique.mockReturnValue(reponse({demande: {...DEMANDE, statut: "repondue"}}));
    const {wrapper} = monter(LireDemande, {route: {params: {id: "7"}}});
    await flushPromises();
    expect(api.retrieveDemandeBibliographique).toHaveBeenCalledWith(7, JETON);
    expect(wrapper.find("#demande-objet").element.value).toBe("Moulins du Cher");
    await wrapper.find("#demande-statut").setValue("repondue");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(api.updateDemandeBibliographique.mock.calls[0][0]).toBe(7);
    expect(api.updateDemandeBibliographique.mock.calls[0][1].statut).toBe("repondue");
    expect(wrapper.text()).toContain("Demande enregistrée.");
  });

  it("lie une thématique", async () => {
    api.addThematiqueDemande.mockReturnValue(reponse({demande: {...DEMANDE,
      thematiques: [{id: 3, titre: "Moulins", date_association: "2026-12-19T12:00:00", associe_par: "Camille Test"}]}}));
    const {wrapper} = monter(LireDemande, {route: {params: {id: "7"}}});
    await flushPromises();
    const choix = wrapper.findAll("select").find((s) => s.text().includes("Choisir une thématique"));
    await choix.setValue("3");
    await boutonNomme(wrapper, "Lier").trigger("click");
    await flushPromises();
    expect(api.addThematiqueDemande).toHaveBeenCalledWith(7, 3, JETON);
    expect(wrapper.text()).toContain("Moulins");
  });
});

describe("MesRecherches", () => {
  const RECHERCHES = [
    {id: 1, nom: "Ponts", date_creation: "2026-12-19T10:00:00",
      parametres: {title: "pont", sortBy: "cote", sortDesc: "true", page: "2", date_modif_mode: "after", date_modif: "2026-01-01"}},
    {id: 2, nom: "", date_creation: "2026-12-19T11:00:00", parametres: {author: "Dupont"}},
  ];

  beforeEach(() => {
    api.retrieveRecherchesEnregistrees.mockReturnValue(reponse({recherches: RECHERCHES}));
  });

  function liens(wrapper) {
    return wrapper.findAllComponents({name: "RouterLinkStub"}).map((l) => l.props("to")).filter((t) => t.path);
  }

  it("rouvre la recherche dans le catalogue, sans le filtre réservé aux administrateurs", async () => {
    const {wrapper} = monter(MesRecherches, {droit: 2});
    await flushPromises();
    expect(wrapper.text()).toContain("Recherche sans nom");
    const premier = liens(wrapper)[0];
    expect(premier.path).toBe("/catalogue");
    expect(premier.query).toMatchObject({title: "pont", sortBy: "cote", sortDesc: "true", page: "2"});
    expect(premier.query).not.toHaveProperty("date_modif_mode");
    expect(premier.query).not.toHaveProperty("date_modif");
  });

  it("garde le filtre réservé pour un administrateur", async () => {
    const {wrapper} = monter(MesRecherches, {droit: 5});
    await flushPromises();
    expect(liens(wrapper)[0].query).toMatchObject({date_modif_mode: "after", date_modif: "2026-01-01"});
  });

  it("supprime une recherche après confirmation", async () => {
    api.deleteRechercheEnregistree.mockReturnValue(reponse({}));
    const {wrapper} = monter(MesRecherches);
    await flushPromises();
    await wrapper.findAll("button").filter((b) => b.text() === "Supprimer")[0].trigger("click");
    expect(api.deleteRechercheEnregistree).not.toHaveBeenCalled();
    await boutonNomme(wrapper, "Confirmer").trigger("click");
    await flushPromises();
    expect(api.deleteRechercheEnregistree).toHaveBeenCalledWith(1, JETON);
  });
});
