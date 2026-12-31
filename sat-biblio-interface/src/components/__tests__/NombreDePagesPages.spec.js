import {beforeEach, describe, expect, it, vi} from "vitest";
import {flushPromises, monter, reponse} from "./monter";
import LireEnregistrementComplet from "@/components/enregistrement_complet/LireEnregistrementComplet.vue";
import LireReferenceLivre from "@/components/reference_livre/LireReferenceLivre.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");
// Sous-composants sans rapport avec le formulaire, qui interrogent l'API à leur montage.
vi.mock("@/components/espace_personnel/BoutonFavori.vue", () => ({default: {render: () => null}}));
vi.mock("@/components/thematiques/LiensOuvrage.vue", () => ({default: {render: () => null}}));
vi.mock("@/components/entrees/ListeEntreesReference.vue", () => ({default: {render: () => null}}));

const REFERENCE = {
  id: 3, titre: "Le Lys dans la vallée", authors: [], selectedAuthors: [], authors_form: "", lieu_edition: "Paris",
  editeur: "Werdet", editeur_normalise: "Werdet", annee: "1836", description: "", ark_name: "",
};

// Une fiche existante dont le nombre de pages est inconnu (-1), de la lecture à l'envoi.
describe("nombre de pages d'une fiche déjà remplie", () => {
  beforeEach(() => vi.clearAllMocks());

  async function saisirPages(composant) {
    const {wrapper} = monter(composant, {droit: 3, route: {params: {id: "7"}}});
    await flushPromises();
    for (const valeur of ["3", "35", "350"]) await wrapper.find("input[placeholder=Inconnu]").setValue(valeur);
    return wrapper;
  }

  it("est enregistré depuis la fiche du catalogue", async () => {
    api.retrieveBookRecordWithReference.mockReturnValue(reponse({
      reference: {...REFERENCE, nb_page: "-1"},
      record_with_reference: {...REFERENCE, publication_annee: "1836", nb_page: "-1", cote: "D 12", annee_entree: "",
                              provenance: "", aide_a_la_recherche: "", observations: "", reference_description: ""}}));
    api.updateBookRecordWithReference.mockReturnValue(reponse({}));
    (await saisirPages(LireEnregistrementComplet)).vm.update();
    expect(api.updateBookRecordWithReference.mock.calls[0][1].nb_page).toBe("350");
  });

  it("est enregistré depuis la fiche de la référence", async () => {
    api.retrieveBookReference.mockReturnValue(reponse({reference: {...REFERENCE, nb_page: "-1"}}));
    api.updateBookReference.mockReturnValue(reponse({}));
    (await saisirPages(LireReferenceLivre)).vm.updateReference();
    expect(api.updateBookReference.mock.calls[0][1].nb_page).toBe("350");
  });
});
