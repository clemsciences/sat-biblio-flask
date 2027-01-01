// Les emprunts déclenchent des emails : le gestionnaire et la personne qui s'inscrit en sont prévenus.
import {expect, it, vi} from "vitest";
import {monter} from "./monter";
import CreationUtilisateur from "@/components/utilisateur/CreationUtilisateur.vue";
import EmpruntFormulaire from "@/components/emprunt/EmpruntFormulaire.vue";
import {BookBorrowing} from "@/services/objectManager";

vi.mock("@/services/api");

const ANNONCE = "l'emprunteur reçoit un email de confirmation";

function formulaire(isUpdate) {
  return monter(EmpruntFormulaire, {
    droit: 4, props: {borrowing: new BookBorrowing(), message: "", isUpdate, onSubmit: () => {}}
  }).wrapper;
}

it("l'annonce au gestionnaire qui crée un emprunt", () => {
  expect(formulaire(false).text()).toContain(ANNONCE);
});

it("ne l'annonce pas en modification, qui n'envoie rien", () => {
  expect(formulaire(true).text()).not.toContain(ANNONCE);
});

it("l'annonce à l'inscription", () => {
  const {wrapper} = monter(CreationUtilisateur);
  expect(wrapper.text()).toContain("Si vous empruntez un livre, vous y recevrez une confirmation");
});
