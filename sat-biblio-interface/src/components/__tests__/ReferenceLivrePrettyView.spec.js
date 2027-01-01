import {describe, expect, it} from "vitest";
import {monter} from "./monter";
import ReferenceLivrePrettyView from "@/components/reference_livre/ReferenceLivrePrettyView.vue";

const BALZAC = {first_name: "Honoré de", family_name: "Balzac"};
const SUITE = "Le Curé de Tours, Paris, Garnier, 1953, 320 p.";

// La citation affichée et celle que « Copier » place dans le presse-papiers.
function citations(auteurs) {
  const reference = {authorsForm: "", selectedAuthors: [], titre: "Le Curé de Tours", lieu_edition: "Paris",
                     editeur: "Garnier", annee: "1953", nb_page: "320", ...auteurs};
  const {wrapper} = monter(ReferenceLivrePrettyView, {props: {reference}});
  return [wrapper.find("#copy-btn").text().replace(/\s+/g, " "), wrapper.find("#rendering").element.value];
}

describe("citation bibliographique", () => {
  it.each([
    ["les auteurs tels que le livre les mentionne", {authorsForm: "H. de Balzac", selectedAuthors: [BALZAC]}, "H. de Balzac, "],
    ["les auteurs mentionnés, sans auteur du catalogue", {authorsForm: "H. de Balzac"}, "H. de Balzac, "],
    ["les auteurs du catalogue", {selectedAuthors: [BALZAC]}, "Balzac (Honoré de), "],
    ["un ouvrage sans auteur", {}, "[anonyme], "],
  ])("sépare du titre %s", (_, auteurs, debut) => {
    expect(citations(auteurs)).toEqual([debut + SUITE, debut + SUITE]);
  });
});
