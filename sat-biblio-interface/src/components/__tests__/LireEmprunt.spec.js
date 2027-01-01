import {beforeEach, expect, it, vi} from "vitest";
import {echec, flushPromises, monter, reponse} from "./monter";
import LireEmprunt from "@/components/emprunt/LireEmprunt.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");
vi.mock("@/components/emprunt/EmpruntFormulaire.vue", () => ({
  default: {props: ["message"], template: "<p>{{ message }}</p>"}
}));

beforeEach(() => {
  api.retrieveBorrowing.mockReturnValue(reponse({success: false}));
});

it("revient à la liste des emprunts après une suppression", async () => {
  api.deleteBorrowing.mockReturnValue(Promise.resolve({status: 204}));
  const {wrapper, routeur} = monter(LireEmprunt, {droit: 4, route: {params: {id: "7"}}});
  wrapper.vm.deleteBorrowing();
  await flushPromises();
  expect(routeur.replace).toHaveBeenCalledWith("/emprunt/liste");
});

it("affiche le motif quand la mise à jour est refusée", async () => {
  api.updateBorrowing.mockReturnValue(echec(409, "L'ouvrage a été emprunté à nouveau depuis."));
  const {wrapper} = monter(LireEmprunt, {droit: 4, route: {params: {id: "7"}}});
  wrapper.vm.updateBorrowing();
  await flushPromises();
  expect(wrapper.text()).toContain("L'ouvrage a été emprunté à nouveau depuis.");
});
