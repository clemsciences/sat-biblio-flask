import {beforeEach, describe, expect, it, vi} from "vitest";
import {flushPromises, monter, reponse} from "./monter";
import FiltreMotsClefs from "@/components/mots_clefs/FiltreMotsClefs.vue";
import SaisieMotsClefs from "@/components/mots_clefs/SaisieMotsClefs.vue";
import ListeMotsClefs from "@/components/enregistrement/ListeMotsClefs.vue";
import ListeEnregistrementComplet from "@/components/enregistrement_complet/ListeEnregistrementComplet.vue";
import {cle, decouper, joindre} from "@/services/motsClefs";
import * as api from "@/services/api";

vi.mock("@/services/api");

const MOTS = [{text: "médecine", count: 41}, {text: "Touraine", count: 1877}, {text: "Tours", count: 460},
              {text: "histoire", count: 897}, {text: "histoire de l'Art", count: 37}, {text: "Medicis", count: 2}];

beforeEach(() => {
  vi.clearAllMocks();
  api.getBookRecordsKeywords.mockReturnValue(reponse({keywords: MOTS}));
});

async function saisir(wrapper, texte) {
  const champ = wrapper.find("input");
  await champ.trigger("focus");
  await flushPromises();
  await champ.setValue(texte);
  await wrapper.vm.$nextTick();
  return champ;
}
const propositions = (wrapper) => wrapper.findAll("[role=option] span").map((e) => e.text());
const dernier = (wrapper) => wrapper.emitted("update:modelValue").at(-1)[0];

describe("règles des mots-clefs", () => {
  it("découpe comme le serveur", () => {
    expect(decouper(" Touraine ;Amboise,  touraine  vie rurale,")).toEqual(["Touraine", "Amboise", "touraine", "vie rurale"]);
    expect(decouper(null)).toEqual([]);
    expect(decouper(" Touraine vie-quotidienne ")).toEqual(["Touraine", "vie-quotidienne"]);
    expect(joindre(["Touraine", "vie-quotidienne"])).toBe("Touraine vie-quotidienne");
    expect(joindre(["Touraine", "vie rurale"])).toBe("Touraine  vie rurale");
    expect(cle("Œuvre de l’Art, Joué-lès-Tours")).toBe("oeuvre de l art joue les tours");
  });
});

describe("FiltreMotsClefs", () => {
  it("propose sans tenir compte des accents, du plus fréquent au plus rare", async () => {
    const {wrapper} = monter(FiltreMotsClefs, {props: {modelValue: "med"}});
    await saisir(wrapper, "med");
    expect(propositions(wrapper)).toEqual(["médecine", "Medicis"]);
  });

  it("complète le dernier terme avec le mot-clef choisi", async () => {
    const {wrapper} = monter(FiltreMotsClefs, {props: {modelValue: '"histoire" tou'}});
    const champ = await saisir(wrapper, '"histoire" tour');
    await wrapper.setProps({modelValue: '"histoire" tour'});
    expect(propositions(wrapper)).toEqual(["Touraine", "Tours"]);
    await champ.trigger("keydown", {key: "ArrowDown"});
    await champ.trigger("keydown", {key: "ArrowDown"});
    await champ.trigger("keydown", {key: "Enter"});
    expect(dernier(wrapper)).toBe('"histoire" "Tours"');
    await champ.trigger("keydown", {key: "ArrowUp"});
    await champ.trigger("keydown", {key: "Enter"});
    expect(dernier(wrapper)).toBe('"histoire" "Tours"');
  });

  it("complète le mot en cours après une espace", async () => {
    const {wrapper} = monter(FiltreMotsClefs, {props: {modelValue: "histoire medi"}});
    await saisir(wrapper, "histoire medic");
    await wrapper.setProps({modelValue: "histoire medic"});
    await wrapper.find("[role=option]").trigger("mousedown");
    expect(dernier(wrapper)).toBe('histoire "Medicis"');
  });

  it("remplace un guillemet resté ouvert", async () => {
    const {wrapper} = monter(FiltreMotsClefs, {props: {modelValue: '"hist'}});
    await saisir(wrapper, '"histo');
    await wrapper.find("[role=option]").trigger("mousedown");
    expect(dernier(wrapper)).toBe('"histoire"');
  });
});

describe("SaisieMotsClefs", () => {
  it("garde la forme saisie et signale un nouveau mot-clef", async () => {
    const {wrapper} = monter(SaisieMotsClefs, {props: {modelValue: "Touraine"}});
    const champ = await saisir(wrapper, "HISTOIRE");
    await champ.trigger("keydown", {key: "Enter"});
    expect(dernier(wrapper)).toBe("Touraine HISTOIRE");
    await wrapper.setProps({modelValue: "Touraine HISTOIRE"});
    await saisir(wrapper, "Loches");
    await champ.trigger("blur");
    expect(dernier(wrapper)).toBe("Touraine HISTOIRE Loches");
    await wrapper.setProps({modelValue: "Touraine HISTOIRE Loches"});
    expect(wrapper.findAll(".text-bg-warning").map((e) => e.text())).toEqual([expect.stringContaining("HISTOIRE"), expect.stringContaining("Loches")]);
    await wrapper.find("[aria-label='Retirer Touraine']").trigger("click");
    expect(dernier(wrapper)).toBe("HISTOIRE Loches");
  });

  it("n'ajoute pas deux fois le même, et une virgule ou une espace termine un mot-clef", async () => {
    const {wrapper} = monter(SaisieMotsClefs, {props: {modelValue: "Touraine"}});
    await saisir(wrapper, "Touraine,");
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    await saisir(wrapper, "Tours,");
    expect(dernier(wrapper)).toBe("Touraine Tours");
    await saisir(wrapper, "vie-quotidienne ");
    expect(dernier(wrapper)).toBe("Touraine vie-quotidienne");
  });

  it("garde entiers les composés des notices pas encore converties", async () => {
    const {wrapper} = monter(SaisieMotsClefs, {props: {modelValue: "Touraine  vie rurale"}});
    await saisir(wrapper, "Tours ");
    expect(dernier(wrapper)).toBe("Touraine  vie rurale  Tours");
    await wrapper.setProps({modelValue: "Touraine Tours"});
    await saisir(wrapper, "art");
    await wrapper.findAll("[role=option]").find((o) => o.text().includes("histoire de l'Art")).trigger("mousedown");
    expect(dernier(wrapper)).toBe("Touraine  Tours  histoire de l'Art");
  });

  it("laisse saisir si les mots-clefs ne se chargent pas", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    api.getBookRecordsKeywords.mockRejectedValue(new Error("panne"));
    const {wrapper} = monter(SaisieMotsClefs, {props: {modelValue: null}});
    const champ = await saisir(wrapper, "Loches");
    await champ.trigger("keydown", {key: "Enter"});
    expect(dernier(wrapper)).toBe("Loches");
  });

  it("en lecture seule, montre des badges qui mènent au catalogue", async () => {
    const {wrapper, routeur} = monter(SaisieMotsClefs, {props: {modelValue: "Touraine  vie & mort", disabled: true}});
    expect(wrapper.find("input").exists()).toBe(false);
    const badges = wrapper.findAll("button.badge");
    expect(badges.map((b) => b.text())).toEqual(["Touraine", "vie & mort"]);
    await badges[1].trigger("click");
    expect(routeur.push).toHaveBeenCalledWith({name: "catalogue", query: {keywords: "%22vie%20%26%20mort%22"}});
  });
});

it("la liste des mots-clefs ouvre le catalogue filtré", async () => {
  const {wrapper, routeur} = monter(ListeMotsClefs);
  await flushPromises();
  await wrapper.findAll("button").find((b) => b.text() === "Tours").trigger("click");
  expect(routeur.push).toHaveBeenCalledWith({name: "catalogue", query: {keywords: "%22Tours%22"}});
});

it("dans le catalogue, un badge filtre sans ouvrir la notice", async () => {
  window.matchMedia = vi.fn(() => ({matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn(),
                                    addListener: vi.fn(), removeListener: vi.fn()}));
  api.getBookRecordsCount.mockReturnValue(reponse({total: 1}));
  api.retrieveBookRecordsWithReference.mockReturnValue(reponse({
    enregistrements: [{id: 1, cote: "A 1", aide_a_la_recherche: "Touraine  vie & mort"}], filtered_total: 1, total: 1}));
  const {wrapper, routeur} = monter(ListeEnregistrementComplet);
  await flushPromises();
  await wrapper.findAll("td button.badge")[1].trigger("click");
  await flushPromises();
  expect(routeur.push).not.toHaveBeenCalled();
  expect(api.retrieveBookRecordsWithReference.mock.calls.at(-1)[0]).toContain("mot_clef=%22vie%20%26%20mort%22");
});
