import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import { reactive } from "vue";
import NoeudArbre from "@/components/fonds_prives/NoeudArbre.vue";
import { libelleElement } from "@/components/fonds_prives/libelles";

const noeud = (id, code, intitule, enfants = []) =>
  ({ id, code, intitule, niveau_libelle: "Dossier", cote: `FP 001 ${code}`, enfants });

describe("libelleElement", () => {
  it("affiche le niveau et le code quand l'intitulé est vide", () => {
    expect(libelleElement({ intitule: " ", niveau_libelle: "Pièce", code: "03" })).toBe("Pièce 03");
    expect(libelleElement({ intitule: "LOCHES", niveau_libelle: "Pièce", code: "03" })).toBe("LOCHES");
  });
});

describe("NoeudArbre", () => {
  const arbre = noeud(1, "01", "Dossier A", [noeud(2, "01", ""), noeud(3, "02", "Lettre")]);

  it("ne rend les enfants que si le nœud est ouvert", async () => {
    const ouverts = reactive(new Set());
    const wrapper = mount(NoeudArbre, { props: { noeud: arbre, ouverts } });
    expect(wrapper.findAll("li")).toHaveLength(1);
    ouverts.add(1);
    await wrapper.vm.$nextTick();
    expect(wrapper.findAll("li")).toHaveLength(3);
    expect(wrapper.text()).toContain("Lettre");
  });

  it("émet basculer et choisir avec l'identifiant du nœud", async () => {
    const wrapper = mount(NoeudArbre, { props: { noeud: arbre, ouverts: new Set() } });
    await wrapper.find("button.bascule").trigger("click");
    await wrapper.find("a.intitule").trigger("click");
    expect(wrapper.emitted("basculer")[0]).toEqual([1]);
    expect(wrapper.emitted("choisir")[0]).toEqual([1]);
  });
});

describe("NoeudArbre : notes et modification sur place", () => {
  const feuille = () => ({ ...noeud(7, "03", "Ancien"), n_notes: 2 });
  const attendre = () => new Promise((r) => setTimeout(r));

  it("affiche le nombre de notes et émet commenter", async () => {
    const wrapper = mount(NoeudArbre, { props: { noeud: feuille(), ouverts: new Set() } });
    expect(wrapper.find(".n-notes").text()).toBe("2");
    await wrapper.find("button.a-des-notes").trigger("click");
    expect(wrapper.emitted("commenter")[0]).toEqual([7]);
  });

  it("n'offre pas la modification sans fonction renommer", () => {
    const wrapper = mount(NoeudArbre, { props: { noeud: feuille(), ouverts: new Set() } });
    expect(wrapper.find('button[title="Modifier l\'intitulé"]').exists()).toBe(false);
  });

  it("enregistre le nouvel intitulé puis referme le champ", async () => {
    const appels = [];
    const renommer = (id, intitule) => { appels.push([id, intitule]); return Promise.resolve(); };
    const wrapper = mount(NoeudArbre, { props: { noeud: feuille(), ouverts: new Set(), renommer } });
    await wrapper.find('button[title="Modifier l\'intitulé"]').trigger("click");
    await wrapper.find("input").setValue("  Nouveau  ");
    await wrapper.find("form").trigger("submit");
    await attendre();
    expect(appels).toEqual([[7, "Nouveau"]]);
    expect(wrapper.find("input").exists()).toBe(false);
  });

  it("garde le champ ouvert et affiche l'erreur si l'enregistrement échoue", async () => {
    const renommer = () => Promise.reject({ response: { data: { message: "Accès interdit." } } });
    const wrapper = mount(NoeudArbre, { props: { noeud: feuille(), ouverts: new Set(), renommer } });
    await wrapper.find('button[title="Modifier l\'intitulé"]').trigger("click");
    await wrapper.find("input").setValue("Autre");
    await wrapper.find("form").trigger("submit");
    await attendre();
    expect(wrapper.find("input").exists()).toBe(true);
    expect(wrapper.text()).toContain("Accès interdit.");
  });

  it("Échap annule sans appeler renommer", async () => {
    let appele = false;
    const renommer = () => { appele = true; return Promise.resolve(); };
    const wrapper = mount(NoeudArbre, { props: { noeud: feuille(), ouverts: new Set(), renommer } });
    await wrapper.find('button[title="Modifier l\'intitulé"]').trigger("click");
    await wrapper.find("input").trigger("keydown", { key: "Escape" });
    expect(wrapper.find("input").exists()).toBe(false);
    expect(appele).toBe(false);
  });
});
