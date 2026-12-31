import {expect, it, vi} from "vitest";
import {flushPromises, monter, reponse} from "./monter";
import EnregistrementView from "@/components/enregistrement/EnregistrementView.vue";
import EnregistrementFormulaire from "@/components/enregistrement/EnregistrementFormulaire.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");
vi.mock("@/components/reference_livre/SuggestionReference.vue", () => ({default: {render: () => null}}));

it("envoie les observations et la ligne à la création d'un enregistrement", async () => {
  api.createBookRecord.mockReturnValue(new Promise(() => {}));
  const {wrapper} = monter(EnregistrementView, {droit: 3});
  const formulaire = wrapper.findComponent(EnregistrementFormulaire);
  await formulaire.findAll("input").at(-1).setValue("Reliure abîmée.");
  await formulaire.find("textarea").setValue("D 1;Les ponts de Tours");
  await flushPromises();
  wrapper.vm.saveRecord();
  expect(api.createBookRecord.mock.calls[0][0]).toMatchObject(
    {observations: "Reliure abîmée.", row: "D 1;Les ponts de Tours"});
});
