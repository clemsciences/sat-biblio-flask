import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {echec, flushPromises, JETON, monter, reponse} from "./monter";
import HorairesOuverture from "@/components/HorairesOuverture.vue";
import {aujourdHui, calendrierDuMois, periodeLisible} from "@/services/horaires";
import * as api from "@/services/api";

vi.mock("@/services/api");

const INVENTAIRE = {id: 1, date_debut: "2027-01-19", date_fin: "2027-01-20", motif: "Inventaire"};
const LOINTAINE = {id: 2, date_debut: "2027-08-01", date_fin: "2027-08-31", motif: "Été"};

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({now: new Date("2027-01-15T12:00:00Z"), toFake: ["Date"]});
  api.retrieveClosures.mockImplementation(() => reponse({fermetures: [INVENTAIRE, LOINTAINE]}));
  api.createClosure.mockImplementation(() => reponse({message: "La fermeture est annoncée."}));
  api.deleteClosure.mockImplementation(() => reponse({message: "La fermeture est retirée."}));
});
afterEach(() => vi.useRealTimers());

async function ouvrir(droit = 1) {
  const {wrapper} = monter(HorairesOuverture, {droit});
  await flushPromises();
  return wrapper;
}
const bouton = (wrapper, texte) => wrapper.findAll("button").find((b) => b.text() === texte);
const jour = (wrapper, mois, numero) =>
  wrapper.findAll("table")[mois].findAll("td").find((td) => td.text().split(" ")[0] === String(numero));

describe("calendrier", () => {
  it("range les jours du lundi au dimanche et passe à l'année suivante", () => {
    const decembre = calendrierDuMois("2026-12-31", 0);
    const janvier = calendrierDuMois("2026-12-31", 1);
    expect([decembre.titre, janvier.titre]).toEqual(["décembre 2026", "janvier 2027"]);
    expect(janvier.semaines[0].map((c) => c?.numero ?? null)).toEqual([null, null, null, null, 1, 2, 3]);
    expect(janvier.semaines.flat().filter(Boolean)).toHaveLength(31);
    expect(janvier.semaines[1].map((c) => c.horaire)).toEqual(
      [null, "18h-21h", "10h-13h", null, null, "10h-13h", null]);
  });

  it("suit l'heure de Tours et écrit les périodes en français", () => {
    expect(aujourdHui(new Date("2026-12-31T23:30:00Z"))).toBe("2027-01-01");
    expect(periodeLisible(INVENTAIRE)).toBe("du mardi 19 janvier 2027 au mercredi 20 janvier 2027");
  });
});

describe("HorairesOuverture", () => {
  it("affiche deux mois, avec les fermetures", async () => {
    const wrapper = await ouvrir();
    expect(wrapper.findAll("caption").map((c) => c.text())).toEqual(["janvier 2027", "février 2027"]);
    expect(jour(wrapper, 0, 16).text()).toContain("10h-13h");
    expect(jour(wrapper, 0, 19).text()).toContain("Fermé");
    expect(jour(wrapper, 0, 23).text()).toContain("10h-13h");
    expect(wrapper.find(".fermetures").text()).toContain("Inventaire");
    expect(wrapper.find(".fermetures").text()).not.toContain("Été");
    expect(wrapper.findAll("button")).toHaveLength(0);
  });

  it("prévient quand les fermetures ne sont pas chargées", async () => {
    api.retrieveClosures.mockImplementation(() => echec(500, "Panne"));
    expect((await ouvrir()).text()).toContain("seuls les horaires habituels");
  });

  it.each([4, 5])("laisse le gestionnaire et l'administrateur annoncer une fermeture (droit %i)", async (droit) => {
    const wrapper = await ouvrir(droit);
    await bouton(wrapper, "Noter une fermeture exceptionnelle").trigger("click");
    await wrapper.find("#fermeture-debut").setValue("2027-02-02");
    await wrapper.find("#fermeture-motif").setValue("Travaux");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(api.createClosure).toHaveBeenCalledWith(
      {date_debut: "2027-02-02", date_fin: "2027-02-02", motif: "Travaux"}, JETON);
    expect(wrapper.text()).toContain("La fermeture est annoncée.");
    expect(api.retrieveClosures).toHaveBeenCalledTimes(2);
  });

  it("garde la saisie quand le serveur refuse", async () => {
    api.createClosure.mockImplementation(() => echec(400, "Cette fermeture est déjà passée."));
    const wrapper = await ouvrir(4);
    await bouton(wrapper, "Noter une fermeture exceptionnelle").trigger("click");
    await wrapper.find("#fermeture-debut").setValue("2027-01-02");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.text()).toContain("déjà passée");
    expect(wrapper.find("#fermeture-debut").element.value).toBe("2027-01-02");
  });

  it("retire une fermeture après confirmation", async () => {
    const wrapper = await ouvrir(4);
    expect(wrapper.find(".fermetures").text()).toContain("Été");
    await bouton(wrapper, "Retirer").trigger("click");
    expect(api.deleteClosure).not.toHaveBeenCalled();
    wrapper.findComponent({name: "BModal"}).vm.$emit("ok");
    await flushPromises();
    expect(api.deleteClosure).toHaveBeenCalledWith(1, JETON);
  });
});
