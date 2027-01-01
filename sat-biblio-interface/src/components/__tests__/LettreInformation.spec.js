import {beforeEach, describe, expect, it, vi} from "vitest";
import axios from "axios";
import {echec, flushPromises, JETON, monter, reponse} from "./monter";
import LettreInformation from "@/components/admin/LettreInformation.vue";
import {moisPrecedent, notesDuMois, texteSimple} from "@/services/lettreInformation";
import * as api from "@/services/api";

vi.mock("@/services/api");
vi.mock("axios");

const MOIS = moisPrecedent();
const lecteur = {id: 1, first_name: "Anne", family_name: "Blois", email: "anne@test.local", confirmed: true,
                 destinataire: false, date_desinscription: null};
const parti = {...lecteur, id: 2, first_name: "Luc", email: "luc@test.local", date_desinscription: "2026-11-03"};

beforeEach(() => {
  vi.clearAllMocks();
  axios.get.mockResolvedValue({data: [{name: "v2.1", published_at: `${MOIS}-10T12:00:00Z`, body: "- **Neuf**"}]});
  api.retrieveNewsletterRecipients.mockReturnValue(reponse({destinataires: [{...lecteur}, {...parti}]}));
  api.retrieveNewsletterActive.mockReturnValue(reponse({active: true}));
  api.updateNewsletterActive.mockImplementation((active) => reponse({active}));
  api.updateNewsletterRecipient.mockImplementation((id, destinataire) =>
    reponse({destinataire: {...lecteur, id, destinataire}}));
  api.previewNewsletter.mockReturnValue(reponse({titre: "Nouveautés", html_lecteur: "<p>L</p>", vide_lecteur: false,
    html_contributeur: "<p>C</p>", vide_contributeur: false, a_envoyer: 3, deja_envoyes: 0}));
  api.sendNewsletter.mockReturnValue(reponse({message: "Lettre envoyée à 3 destinataire(s)."}));
});

async function ouvrir(droit = 5) {
  const {wrapper} = monter(LettreInformation, {droit});
  await flushPromises();
  return wrapper;
}
const bouton = (wrapper, texte) => wrapper.findAll("button").find((b) => b.text() === texte);
const cases = (wrapper) => wrapper.findAll(".destinataire input[type=checkbox]");

describe("Lettre d'information : textes", () => {
  it("trouve le mois précédent, y compris en janvier", () => {
    expect(moisPrecedent(new Date(2027, 0, 31))).toBe("2026-12");
    expect(moisPrecedent(new Date(2026, 2, 31))).toBe("2026-02");
  });

  it("retire le Markdown et ne garde que les versions publiées dans le mois", () => {
    expect(texteSimple("# Titre\n- **gras** `code`\n    - [lien](https://a.fr)"))
      .toBe("Titre\n• gras code\n    • lien (https://a.fr)");
    const releases = [{tag_name: "b", published_at: "2026-12-20T10:00:00Z", body: "2"},
                      {tag_name: "a", published_at: "2026-11-30T23:30:00Z", body: "1"},
                      {tag_name: "c", published_at: "2027-01-02T10:00:00Z", body: "3"},
                      {tag_name: "d", published_at: "2026-12-21T10:00:00Z", body: "4", draft: true}];
    expect(notesDuMois(releases, "2026-12")).toBe("a\n1\n\nb\n2");
  });
});

describe("LettreInformation", () => {
  it("laisse l'administrateur cocher un destinataire", async () => {
    const wrapper = await ouvrir();
    await cases(wrapper)[0].setValue(true);
    await flushPromises();
    expect(api.updateNewsletterRecipient).toHaveBeenCalledWith(1, true, JETON);
    expect(wrapper.text()).toContain("1 personne(s) cochée(s)");
    expect(wrapper.text()).toContain("s'est désinscrit(e) le 03/11/2026");
  });

  it("décoche de nouveau si le serveur refuse", async () => {
    api.updateNewsletterRecipient.mockImplementation(() => echec(500, "Panne"));
    const wrapper = await ouvrir();
    await cases(wrapper)[0].setValue(true);
    await flushPromises();
    expect(wrapper.text()).toContain("0 personne(s) cochée(s)");
    expect(wrapper.text()).toContain("Panne");
  });

  it("ne laisse pas un gestionnaire modifier la liste", async () => {
    const wrapper = await ouvrir(4);
    expect(cases(wrapper).every((c) => c.element.disabled)).toBe(true);
  });

  it("n'envoie qu'après l'aperçu et la confirmation", async () => {
    const wrapper = await ouvrir(4);
    expect(wrapper.find("#lettre-versions").element.value).toBe("v2.1\n• Neuf");
    expect(bouton(wrapper, "Envoyer la lettre")).toBeUndefined();
    await bouton(wrapper, "Voir l'aperçu").trigger("click");
    await flushPromises();
    expect(wrapper.find("iframe").attributes("srcdoc")).toBe("<p>C</p>");
    await bouton(wrapper, "Envoyer la lettre").trigger("click");
    expect(api.sendNewsletter).not.toHaveBeenCalled();
    wrapper.findComponent({name: "BModal"}).vm.$emit("ok");
    await flushPromises();
    expect(api.sendNewsletter).toHaveBeenCalledWith(
      {mois: MOIS, introduction: "", versions: "v2.1\n• Neuf"}, JETON);
    expect(wrapper.text()).toContain("Lettre envoyée à 3 destinataire(s).");
  });

  it("laisse un gestionnaire activer l'envoi, sans quoi la lettre ne peut pas partir", async () => {
    api.retrieveNewsletterActive.mockReturnValue(reponse({active: false}));
    const wrapper = await ouvrir(4);
    await bouton(wrapper, "Voir l'aperçu").trigger("click");
    await flushPromises();
    expect(bouton(wrapper, "Envoyer la lettre").element.disabled).toBe(true);
    await wrapper.find("#lettre-active").setValue(true);
    await flushPromises();
    expect(api.updateNewsletterActive).toHaveBeenCalledWith(true, JETON);
    expect(bouton(wrapper, "Envoyer la lettre").element.disabled).toBe(false);
  });

  it("revient à l'état précédent si le serveur refuse l'activation", async () => {
    api.updateNewsletterActive.mockImplementation(() => echec(403, "Accès interdit."));
    const wrapper = await ouvrir(4);
    await wrapper.find("#lettre-active").setValue(false);
    await flushPromises();
    expect(wrapper.find("#lettre-active").element.checked).toBe(true);
    expect(wrapper.text()).toContain("Accès interdit.");
  });

  it("redemande l'aperçu après une modification", async () => {
    const wrapper = await ouvrir(4);
    await bouton(wrapper, "Voir l'aperçu").trigger("click");
    await flushPromises();
    await wrapper.find("#lettre-introduction").setValue("Bonjour");
    expect(bouton(wrapper, "Envoyer la lettre")).toBeUndefined();
  });
});
