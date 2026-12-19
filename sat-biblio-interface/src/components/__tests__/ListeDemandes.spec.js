import {beforeEach, describe, expect, it, vi} from "vitest";
import {flushPromises, monter, reponse} from "./monter";
import ListeDemandes from "@/components/demandes/ListeDemandes.vue";
import * as api from "@/services/api";

vi.mock("@/services/api", () => ({
  retrieveDemandesBibliographiques: vi.fn(),
  retrieveThematiques: vi.fn(),
}));

const DEMANDES = [
  {id: 7, objet: "Moulins du Cher", date_reception: "2026-12-01", canal: "courriel", statut: "repondue",
    benevole: {id: 1, nom: "Camille Test"}, thematiques: [{id: 3, titre: "Moulins"}]},
  {id: 9, objet: "Ponts", date_reception: null, canal: "", statut: "", benevole: null, thematiques: []},
];

describe("ListeDemandes", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.retrieveDemandesBibliographiques.mockReturnValue(reponse({demandes: DEMANDES}));
    api.retrieveThematiques.mockReturnValue(reponse({thematiques: [{id: 3, titre: "Moulins"}]}));
  });

  it("affiche les demandes", async () => {
    const {wrapper} = monter(ListeDemandes);
    await flushPromises();
    const lignes = wrapper.findAll("tbody tr");
    expect(lignes).toHaveLength(2);
    expect(lignes[0].text()).toContain("Moulins du Cher");
    expect(lignes[0].text()).toContain("01/12/2026");
    expect(lignes[0].text()).toContain("Courriel");
    expect(lignes[0].text()).toContain("Camille Test");
  });

  it("ouvre la demande cliquée", async () => {
    const {wrapper, routeur} = monter(ListeDemandes);
    await flushPromises();
    await wrapper.findAll("tbody tr")[1].trigger("click");
    expect(routeur.push).toHaveBeenCalledWith({name: "lire-demande-bibliographique", params: {id: 9}});
  });

  it("filtre par la thématique passée dans l'adresse", async () => {
    monter(ListeDemandes, {route: {query: {id_thematique: "3"}}});
    await flushPromises();
    expect(api.retrieveDemandesBibliographiques).toHaveBeenCalledWith({id_thematique: 3}, "jeton-de-test");
  });
});
