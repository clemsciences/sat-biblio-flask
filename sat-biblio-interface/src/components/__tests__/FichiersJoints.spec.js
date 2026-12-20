import {beforeEach, describe, expect, it, vi} from "vitest";
import {echec, flushPromises, JETON, monter, reponse} from "./monter";
import FichiersJoints from "@/components/thematiques/FichiersJoints.vue";
import * as api from "@/services/api";

vi.mock("@/services/api");

const PDF = {id: 4, nom: "reponse.pdf", type_mime: "application/pdf", taille: 2048, ajoute_par: "Camille Test",
  date_ajout: "2026-12-19T10:00:00", peut_supprimer: true};

function choisirFichier(wrapper, fichier) {
  const champ = wrapper.find("input[type=file]");
  Object.defineProperty(champ.element, "files", {value: [fichier], configurable: true});
  return champ.trigger("change");
}

describe("FichiersJoints", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("refuse un fichier de plus de 3 Mo sans l'envoyer", async () => {
    const {wrapper} = monter(FichiersJoints, {props: {cible: {note: 1}, fichiers: []}});
    const gros = new File([new Uint8Array(3 * 1024 * 1024 + 1)], "gros.pdf", {type: "application/pdf"});
    await choisirFichier(wrapper, gros);
    expect(api.uploadFichierJoint).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("Le fichier dépasse 3 Mo.");
  });

  it("envoie un fichier et l'ajoute à la liste", async () => {
    api.uploadFichierJoint.mockReturnValue(reponse({fichier: PDF}));
    const {wrapper} = monter(FichiersJoints, {props: {cible: {demande: 8}, fichiers: []}});
    const fichier = new File(["%PDF-1.4"], "reponse.pdf", {type: "application/pdf"});
    await choisirFichier(wrapper, fichier);
    await flushPromises();
    expect(api.uploadFichierJoint).toHaveBeenCalledWith({demande: 8}, fichier, JETON);
    expect(wrapper.emitted("update:fichiers")[0][0]).toEqual([PDF]);
  });

  it("affiche le message du serveur si le NAS est indisponible", async () => {
    api.uploadFichierJoint.mockReturnValue(echec(503, "Le stockage des fichiers est indisponible pour le moment."));
    const {wrapper} = monter(FichiersJoints, {props: {cible: {note: 1}, fichiers: []}});
    await choisirFichier(wrapper, new File(["%PDF-1.4"], "a.pdf"));
    await flushPromises();
    expect(wrapper.text()).toContain("indisponible");
  });

  it("lit le message d'erreur d'un téléchargement refusé", async () => {
    const erreur = new Error("503");
    erreur.response = {status: 503, data: new Blob([JSON.stringify({message: "NAS indisponible"})])};
    api.downloadFichierJoint.mockReturnValue(Promise.reject(erreur));
    const {wrapper} = monter(FichiersJoints, {props: {cible: {note: 1}, fichiers: [PDF]}});
    await wrapper.findAll("button").find((b) => b.text() === "reponse.pdf").trigger("click");
    await flushPromises();
    await new Promise((r) => setTimeout(r, 0));
    expect(wrapper.text()).toContain("NAS indisponible");
  });

  it("demande confirmation avant de supprimer", async () => {
    api.deleteFichierJoint.mockReturnValue(reponse({}));
    const {wrapper} = monter(FichiersJoints, {props: {cible: {note: 1}, fichiers: [PDF]}});
    await wrapper.findAll("button").find((b) => b.text() === "Supprimer").trigger("click");
    expect(api.deleteFichierJoint).not.toHaveBeenCalled();
    await wrapper.findAll("button").find((b) => b.text() === "Confirmer").trigger("click");
    await flushPromises();
    expect(api.deleteFichierJoint).toHaveBeenCalledWith(4, JETON);
    expect(wrapper.emitted("update:fichiers")[0][0]).toEqual([]);
  });
});
