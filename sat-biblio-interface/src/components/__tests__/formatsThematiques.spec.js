import { describe, it, expect } from "vitest";
import {
  date, parametresPourCatalogue, resumeRecherche, taille
} from "@/components/thematiques/formats";

describe("resumeRecherche", () => {
  it("résume les critères, le tri et la page", () => {
    const resume = resumeRecherche({
      title: encodeURIComponent("Ponts de Tours"), annee_publication_mode: "between",
      annee_publication_year_min: "1800", annee_publication_year_max: "1850", sortBy: "cote", sortDesc: "true",
      page: "3",
    }, false);
    expect(resume).toBe("Titre : Ponts de Tours · Année de publication entre 1800 et 1850 · "
        + "tri : cote (décroissant) · page 3");
  });

  it("masque le critère réservé aux administrateurs", () => {
    const p = {date_modif_mode: "after", date_modif: "2026-01-01"};
    expect(resumeRecherche(p, false)).toBe("Tout le catalogue");
    expect(resumeRecherche(p, true)).toBe("Dernière modification après 2026-01-01");
  });
});

describe("parametresPourCatalogue", () => {
  it("retire les critères d'administrateur pour un non-administrateur", () => {
    const p = {title: "x", date_modif_mode: "between", date_modif_min: "a", date_modif_max: "b"};
    expect(parametresPourCatalogue(p, false)).toEqual({title: "x"});
    expect(parametresPourCatalogue(p, true)).toEqual(p);
  });
});

describe("formats", () => {
  it("affiche une date sans décalage de fuseau", () => {
    expect(date("2026-12-01")).toBe("01/12/2026");
  });

  it("affiche une taille lisible", () => {
    expect(taille(512)).toBe("512 o");
    expect(taille(2048)).toBe("2 Ko");
    expect(taille(3 * 1024 * 1024)).toBe("3.0 Mo");
  });
});
