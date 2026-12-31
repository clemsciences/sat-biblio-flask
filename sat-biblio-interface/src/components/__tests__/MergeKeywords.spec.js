import {beforeEach, describe, expect, it, vi} from "vitest";
import {echec, flushPromises, JETON, monter, reponse} from "./monter";
import MergeKeywords from "@/components/admin/MergeKeywords.vue";
import {cle, groupesSemblables} from "@/services/motsClefs";
import * as api from "@/services/api";

vi.mock("@/services/api");

const MOTS = [{text: "histoire", count: 608}, {text: "Histoire", count: 265}, {text: "HISTOIRE", count: 24},
              {text: "paysan", count: 7}, {text: "paysans", count: 12}, {text: "Loches", count: 3},
              {text: "histoire Art", count: 62}];

beforeEach(() => {
  vi.clearAllMocks();
  api.getBookRecordsKeywords.mockReturnValue(reponse({keywords: MOTS}));
  api.mergeKeywords.mockReturnValue(reponse({message: "289 enregistrement(s) mis à jour."}));
});

async function ouvrir() {
  const {wrapper} = monter(MergeKeywords, {droit: 4});
  await flushPromises();
  return wrapper;
}
const cocher = async (wrapper, texte, etat = true) => {
  const ligne = wrapper.findAll(".groupe .d-flex, .card .d-flex").find((l) => l.text().startsWith(`${texte} (`)
    || l.find("label").text() === texte);
  await ligne.find("input[type=checkbox]").setValue(etat);
};
const bouton = (wrapper, texte) => wrapper.findAll(".fusion button").find((b) => b.text() === texte);

it("rapproche les graphies, puis les pluriels, sans rien d'autre", () => {
  const groupes = groupesSemblables(MOTS.map((mot) => ({...mot, cle: cle(mot.text)})));
  expect(groupes.map((g) => [g.raison, g.mots.map((m) => m.text)])).toEqual([
    ["graphie", ["histoire", "Histoire", "HISTOIRE"]], ["pluriel", ["paysan", "paysans"]]]);
  expect(groupesSemblables(null)).toEqual([]);
});

describe("MergeKeywords", () => {
  it("fusionne seulement les formes cochées, après confirmation", async () => {
    const wrapper = await ouvrir();
    expect(wrapper.find(".fusion").text()).toContain("Sélectionnez");
    await cocher(wrapper, "histoire");
    await cocher(wrapper, "Histoire");
    expect(wrapper.find(".fusion").text()).toContain("265 emploi(s) deviendront « histoire »");
    await bouton(wrapper, "Fusionner").trigger("click");
    expect(api.mergeKeywords).not.toHaveBeenCalled();
    wrapper.findComponent({name: "BModal"}).vm.$emit("ok");
    await flushPromises();
    expect(api.mergeKeywords).toHaveBeenCalledWith("histoire", ["Histoire"], JETON);
    expect(wrapper.text()).toContain("289 enregistrement(s) mis à jour.");
    expect(wrapper.find(".fusion").text()).toContain("Sélectionnez");
    expect(api.getBookRecordsKeywords).toHaveBeenCalledTimes(2);
  });

  it("modifie un mot-clef trouvé par la recherche, et refuse un séparateur", async () => {
    const wrapper = await ouvrir();
    await wrapper.find("[aria-label='Rechercher un mot-clef']").setValue("loch");
    await cocher(wrapper, "Loches");
    const nouveau = wrapper.find("[aria-label='Nouvelle forme du mot-clef']");
    expect(nouveau.element.value).toBe("Loches");
    expect(bouton(wrapper, "Modifier").attributes("disabled")).toBeDefined();
    await nouveau.setValue("ville de Loches");
    expect(bouton(wrapper, "Modifier").attributes("disabled")).toBeDefined();
    await nouveau.setValue("paysan");
    expect(wrapper.find(".fusion").text()).toContain("« paysan » existe déjà (7)");
    await nouveau.setValue("ville-de-Loches");
    expect(wrapper.find(".fusion").text()).not.toContain("existe déjà");
    expect(bouton(wrapper, "Modifier").attributes("disabled")).toBeUndefined();
    wrapper.findComponent({name: "BModal"}).vm.$emit("ok");
    await flushPromises();
    expect(api.mergeKeywords).toHaveBeenCalledWith("ville-de-Loches", ["Loches"], JETON);
  });

  it("fusionne vers une autre forme que celles cochées", async () => {
    const wrapper = await ouvrir();
    await cocher(wrapper, "paysan");
    await cocher(wrapper, "paysans");
    await wrapper.findAll(".fusion input[type=radio]").at(-1).setValue(true);
    await wrapper.find("[aria-label='Autre mot-clef à garder']").setValue("paysannerie");
    wrapper.findComponent({name: "BModal"}).vm.$emit("ok");
    await flushPromises();
    expect(api.mergeKeywords).toHaveBeenCalledWith("paysannerie", ["paysan", "paysans"], JETON);
  });

  it("garde la sélection si la fusion échoue", async () => {
    const wrapper = await ouvrir();
    await cocher(wrapper, "paysan");
    await cocher(wrapper, "paysans");
    api.mergeKeywords.mockReturnValue(echec(403, "Accès interdit."));
    wrapper.findComponent({name: "BModal"}).vm.$emit("ok");
    await flushPromises();
    expect(wrapper.text()).toContain("Accès interdit.");
    expect(wrapper.find(".fusion").text()).toContain("paysans");
  });
});
