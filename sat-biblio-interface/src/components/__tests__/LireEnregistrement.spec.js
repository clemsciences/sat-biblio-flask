import {expect, it, vi} from "vitest";
import {flushPromises, monter, reponse} from "./monter";
import LireEnregistrement from "@/components/enregistrement/LireEnregistrement.vue";
import EnregistrementFormulaire from "@/components/enregistrement/EnregistrementFormulaire.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");
// Sous-composants sans rapport avec le formulaire, qui interrogent l'API à leur montage.
vi.mock("@/components/emprunt/BorrowingState.vue", () => ({default: {render: () => null}}));
vi.mock("@/components/emprunt/ListBorrowingsOfRecord.vue", () => ({default: {render: () => null}}));
vi.mock("@/components/entrees/ListeEntreesEnregistrement.vue", () => ({default: {render: () => null}}));

it("envoie l'année d'obtention modifiée", async () => {
  api.retrieveBookRecord.mockReturnValue(reponse({enregistrement: {
    reference: {value: 3, titre: "T", selectedAuthors: [], lieu_edition: "Tours", editeur: "Mame", annee: "1900"},
    cote: "D 1", annee_obtention: "1998", provenance: "", aide_a_la_recherche: "",
    observations: "", row: ""}}));
  api.updateBookRecord.mockReturnValue(reponse({}));
  const {wrapper} = monter(LireEnregistrement, {droit: 3, route: {params: {id: "7"}}});
  await flushPromises();
  const champ = wrapper.findComponent(EnregistrementFormulaire).findAll("input").find((e) => e.element.value === "1998");
  await champ.setValue("2012");
  wrapper.vm.updateRecord();
  expect(api.updateBookRecord.mock.calls[0][1].annee_obtention).toBe("2012");
});
