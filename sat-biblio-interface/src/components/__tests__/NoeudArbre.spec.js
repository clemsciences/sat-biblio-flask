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
