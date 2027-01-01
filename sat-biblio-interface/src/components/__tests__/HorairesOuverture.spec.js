import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {echec, flushPromises, JETON, monter, reponse} from "./monter";
import HorairesOuverture from "@/components/HorairesOuverture.vue";
import {annonce, aujourdHui, calendrierDuMois, periodeLisible} from "@/services/horaires";
import * as api from "@/services/api";

vi.mock("@/services/api");

const INVENTAIRE = {id: 1, date_debut: "2027-01-19", date_fin: "2027-01-20", motif: "Inventaire"};
const LOINTAINE = {id: 2, date_debut: "2027-08-01", date_fin: "2027-08-31", motif: "Été"};
const ATELIER = {id: 1, date: "2027-01-21", heure_debut: "14:00", heure_fin: "17:30", motif: "Atelier"};
const REMPLACEMENT = {id: 2, date: "2027-01-20", heure_debut: "15:00", heure_fin: "18:00", motif: ""};

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({now: new Date("2027-01-15T12:00:00Z"), toFake: ["Date"]});
  api.retrieveClosures.mockImplementation(() => reponse({fermetures: [INVENTAIRE, LOINTAINE]}));
  api.retrieveOpenings.mockImplementation(() => reponse({ouvertures: [REMPLACEMENT, ATELIER]}));
  api.createOpening.mockImplementation(() => reponse({message: "L'ouverture est annoncée."}));
  api.deleteOpening.mockImplementation(() => reponse({message: "L'ouverture est retirée."}));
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

  it("annonce chaque sorte de changement", () => {
    expect(annonce(ATELIER)).toBe("Ouverture exceptionnelle le jeudi 21 janvier 2027, 14h-17h30 : Atelier");
    expect(annonce({date_debut: "2027-01-19", date_fin: "2027-01-19", motif: ""}))
      .toBe("Pas d'ouverture le mardi 19 janvier 2027 (18h-21h d'habitude)");
    expect(annonce(INVENTAIRE)).toBe("Fermé du mardi 19 janvier 2027 au mercredi 20 janvier 2027 : Inventaire");
  });
});

describe("HorairesOuverture", () => {
  const ouvrirFormulaire = async (droit, type) => {
    const wrapper = await ouvrir(droit);
    await bouton(wrapper, "Annoncer un changement d'horaire").trigger("click");
    await wrapper.find("#exception-type").setValue(type);
    return wrapper;
  };
  const valider = async (wrapper) => {
    await wrapper.find("form").trigger("submit");
    await flushPromises();
  };

  it("affiche deux mois, avec les fermetures et les ouvertures", async () => {
    const wrapper = await ouvrir();
    expect(wrapper.findAll("caption").map((c) => c.text())).toEqual(["janvier 2027", "février 2027"]);
    expect(jour(wrapper, 0, 16).text()).toContain("10h-13h");
    expect(jour(wrapper, 0, 19).text()).toContain("Fermé");
    expect(jour(wrapper, 0, 21).text()).toContain("14h-17h30");
    // L'horaire habituel est annulé, mais une ouverture est prévue ce jour-là.
    expect(jour(wrapper, 0, 20).text()).toContain("15h-18h");
    expect(jour(wrapper, 0, 20).text()).not.toMatch(/Fermé|10h/);
    expect(wrapper.findAll(".exceptions li")).toHaveLength(3);
    expect(wrapper.findAll("button")).toHaveLength(0);
  });

  it("prévient quand les changements ne sont pas chargés", async () => {
    api.retrieveOpenings.mockImplementation(() => echec(500, "Panne"));
    expect((await ouvrir()).text()).toContain("seuls les horaires habituels");
  });

  it.each([4, 5])("annonce une ouverture (droit %i)", async (droit) => {
    const wrapper = await ouvrirFormulaire(droit, "ouverture");
    await wrapper.find("#ouverture-date").setValue("2027-02-04");
    await wrapper.find("#ouverture-debut").setValue("14:00");
    expect(wrapper.find("button[type=submit]").element.disabled).toBe(true);
    await wrapper.find("#ouverture-fin").setValue("17:00");
    await valider(wrapper);
    expect(api.createOpening).toHaveBeenCalledWith(
      {date: "2027-02-04", heure_debut: "14:00", heure_fin: "17:00", motif: ""}, JETON);
    expect(wrapper.text()).toContain("L'ouverture est annoncée.");
    expect(api.retrieveOpenings).toHaveBeenCalledTimes(2);
  });

  it("annule un horaire habituel choisi dans la liste", async () => {
    const wrapper = await ouvrirFormulaire(4, "annulation");
    const choix = wrapper.findAll("#annulation-date option").map((o) => o.text());
    expect(choix.slice(0, 3)).toEqual(
      ["Choisissez un horaire", "samedi 16 janvier 2027, 10h-13h", "samedi 23 janvier 2027, 10h-13h"]);
    await wrapper.find("#annulation-date").setValue("2027-01-16");
    await valider(wrapper);
    expect(api.createClosure).toHaveBeenCalledWith(
      {date_debut: "2027-01-16", date_fin: "2027-01-16", motif: ""}, JETON);
  });

  it("annonce une fermeture de plusieurs jours, et garde la saisie si le serveur refuse", async () => {
    api.createClosure.mockImplementation(() => echec(400, "Cette fermeture est déjà passée."));
    const wrapper = await ouvrirFormulaire(4, "fermeture");
    await wrapper.find("#fermeture-debut").setValue("2027-02-02");
    await wrapper.find("#fermeture-fin").setValue("2027-02-06");
    await wrapper.find("#exception-motif").setValue("Travaux");
    await valider(wrapper);
    expect(api.createClosure).toHaveBeenCalledWith(
      {date_debut: "2027-02-02", date_fin: "2027-02-06", motif: "Travaux"}, JETON);
    expect(wrapper.text()).toContain("déjà passée");
    expect(wrapper.find("#fermeture-debut").element.value).toBe("2027-02-02");
  });

  it("retire la bonne annonce, après confirmation", async () => {
    const wrapper = await ouvrir(4);
    expect(wrapper.find(".exceptions").text()).toContain("Été");
    for (const [texte, retrait] of [["Inventaire", api.deleteClosure], ["Atelier", api.deleteOpening]]) {
      await wrapper.findAll(".exceptions li").find((li) => li.text().includes(texte)).find("button").trigger("click");
      expect(retrait).not.toHaveBeenCalled();
      wrapper.findComponent({name: "BModal"}).vm.$emit("ok");
      await flushPromises();
      expect(retrait).toHaveBeenCalledWith(1, JETON);
    }
  });
});
