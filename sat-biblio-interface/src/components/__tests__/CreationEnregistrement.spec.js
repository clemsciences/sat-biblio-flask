import {expect, it, vi} from "vitest";
import {flushPromises, monter, reponse} from "./monter";
import EnregistrementView from "@/components/enregistrement/EnregistrementView.vue";
import EnregistrementFormulaire from "@/components/enregistrement/EnregistrementFormulaire.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");
vi.mock("@/components/reference_livre/SuggestionReference.vue", () => ({default: {render: () => null}}));

it("vide le formulaire une fois l'enregistrement créé, et pas en cas d'échec", async () => {
  const {wrapper} = monter(EnregistrementView, {droit: 3});
  const formulaire = wrapper.findComponent(EnregistrementFormulaire);
  const champs = () => formulaire.findAll("input, textarea").map((e) => e.element.value);
  const vide = champs();
  formulaire.vm.$emit("update:selectedReference", {value: 3, text: "Le Lys dans la vallée"});
  await flushPromises();
  // relus à chaque fois : le rendu peut recréer les champs
  for (let i = 0; i < vide.length; i++) {
    await formulaire.findAll("input, textarea")[i].setValue("x");
    // sortir du champ, comme en cliquant sur le bouton : le mot-clef tapé rejoint alors l'enregistrement
    await formulaire.findAll("input, textarea")[i].trigger("blur");
  }
  const rempli = champs();
  expect(rempli.filter((valeur) => valeur === "x")).toHaveLength(vide.length - 1);
  expect(formulaire.props("record").aide_a_la_recherche).toBe("x");

  api.createBookRecord.mockReturnValueOnce(Promise.resolve({data: {success: false}}));
  wrapper.vm.saveRecord();
  await flushPromises();
  expect(champs()).toEqual(rempli);
  expect(formulaire.props("record").aide_a_la_recherche).toBe("x");

  api.createBookRecord.mockReturnValueOnce(reponse({id: 1}));
  wrapper.vm.saveRecord();
  await flushPromises();
  expect(champs()).toEqual(vide);
  expect(formulaire.props("record").selectedReference).toEqual({value: -1, text: ""});
  expect(formulaire.props("record").aide_a_la_recherche).toBe("");
  expect(wrapper.text()).toContain("L'enregistrement a été sauvegardé.");
});
