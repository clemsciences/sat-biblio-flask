<template>
  <BContainer>
    <BBreadcrumb class="mt-3 mb-1">
      <BBreadcrumbItem :to="{name: 'liste-fonds-prives'}">Fonds privés</BBreadcrumbItem>
      <BBreadcrumbItem active>Importer</BBreadcrumbItem>
    </BBreadcrumb>
    <h2>Importer des fonds privés</h2>

    <p class="text-start">
      Le fichier reprend les colonnes de l'ancienne table Access <code>T_FONDSPRIVES</code> :
      une ligne par pièce, qui répète le numéro et le libellé du fonds, du sous-fonds et du dossier.
      Les colonnes du sous-fonds, du dossier et de la pièce peuvent rester vides.
      <a :href="urlModele" download="modele-fonds-prives.csv">Télécharger un modèle CSV</a>.
    </p>
    <ul class="text-start small text-muted">
      <li>Formats acceptés : CSV (séparateur virgule, point-virgule ou tabulation) et Excel (.xlsx).</li>
      <li>Le libellé du fonds peut contenir « Notice explicative : … » : ce qui précède devient le donateur,
        ce qui suit la notice.</li>
      <li>Un fonds dont la cote existe déjà en base est ignoré : rien n'est écrasé.</li>
      <li>Chaque import peut être annulé en bas de cette page.</li>
    </ul>

    <BForm @submit.prevent="analyser" class="mb-3">
      <BFormFile v-model="fichier" accept=".csv, .xlsx, .accdb"
                 placeholder="Choisissez le fichier à importer"
                 drop-placeholder="Déposez le fichier ici"/>
      <div class="d-flex gap-2 mt-2">
        <BButton type="submit" variant="primary" :disabled="!fichier || occupe">1. Vérifier le fichier</BButton>
        <BButton variant="success" :disabled="!apercu || occupe || nouveaux.length === 0" @click="importer">
          2. Importer {{ apercu ? `${nouveaux.length} fonds` : "" }}
        </BButton>
        <BSpinner v-if="occupe" small class="align-self-center" label="Traitement en cours"/>
      </div>
    </BForm>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>
    <BAlert v-if="message" :model-value="true" variant="success">{{ message }}</BAlert>

    <!-- Aperçu -->
    <template v-if="apercu">
      <h3 class="h5">Contenu du fichier</h3>
      <p class="text-start mb-1">
        {{ apercu.n_lignes }} lignes, {{ apercu.fonds.length }} fonds,
        dont <strong>{{ nouveaux.length }} nouveaux</strong><template
          v-if="apercu.fonds.length > nouveaux.length"> et {{ apercu.fonds.length - nouveaux.length }}
          déjà en base (ignorés)</template>.
      </p>
      <ul v-if="apercu.lecture.length" class="text-start small">
        <li v-for="s in apercu.lecture" :key="s.libelle">{{ s.libelle }} : {{ s.valeur }}</li>
      </ul>
      <BTable small striped responsive :items="apercu.fonds" :fields="champsApercu" class="mb-4"
              sticky-header="40vh">
        <template #cell(deja_en_base)="data">
          <BBadge v-if="data.value" variant="secondary">déjà en base</BBadge>
          <BBadge v-else variant="success">nouveau</BBadge>
        </template>
      </BTable>
    </template>

    <!-- Imports précédents -->
    <h3 class="h5 mt-4">Imports précédents</h3>
    <BTable small striped responsive :items="imports" :fields="champsImports" show-empty
            empty-text="Aucun import pour le moment.">
      <template #cell(date)="data">{{ formaterDate(data.value) }}</template>
      <template #cell(actions)="data">
        <template v-if="data.item.statut !== 'annulé'">
          <BButton v-if="aConfirmer !== data.item.id" size="sm" variant="outline-danger"
                   @click="aConfirmer = data.item.id">Annuler l'import</BButton>
          <span v-else class="d-inline-flex gap-1 align-items-center">
            <span class="small">Supprimer {{ data.item.n_fonds }} fonds ?</span>
            <BButton size="sm" variant="danger" :disabled="occupe" @click="annuler(data.item.id)">Oui</BButton>
            <BButton size="sm" variant="outline-secondary" @click="aConfirmer = null">Non</BButton>
          </span>
        </template>
      </template>
    </BTable>
  </BContainer>
</template>

<script>
import {annulerImportFondsPrives, importFondsPrives, retrieveImportsFondsPrives} from "@/services/api";
import {
  BAlert, BBadge, BBreadcrumb, BBreadcrumbItem, BButton, BContainer, BForm, BFormFile, BSpinner, BTable
} from "bootstrap-vue-next";

const COLONNES = ["numfond", "libnumfond", "sousnumfond", "libsousnumfond",
  "soussousnumfond", "Libsoussousnumfond", "numdetfond", "libdetfond"];
const EXEMPLE = [
  ["FP 200", "DUPONT, Notice explicative : archives de fouilles données en 2026.", "01", "Fouilles de Loches",
    "01", "Correspondance", "01", "Lettre du maire, 1952"],
  ["FP 200", "DUPONT, Notice explicative : archives de fouilles données en 2026.", "01", "Fouilles de Loches",
    "01", "Correspondance", "02", "Réponse au maire, 1952"],
  ["FP 200", "DUPONT, Notice explicative : archives de fouilles données en 2026.", "02", "Photographies",
    "", "", "01", "Tirages du chantier"],
];

function ligneCsv(valeurs) {
  return valeurs.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(";");
}

export default {
  name: "ImportFondsPrives",
  components: {
    BAlert, BBadge, BBreadcrumb, BBreadcrumbItem, BButton, BContainer, BForm, BFormFile, BSpinner, BTable
  },
  data() {
    return {
      fichier: null,
      apercu: null,
      imports: [],
      occupe: false,
      erreur: "",
      message: "",
      aConfirmer: null,
      champsApercu: [
        {key: "code", label: "Cote"},
        {key: "donateur", label: "Donateur"},
        {key: "n_elements", label: "Éléments", class: "text-end"},
        {key: "deja_en_base", label: ""},
      ],
      champsImports: [
        {key: "id", label: "N°"},
        {key: "date", label: "Date"},
        {key: "fichier", label: "Fichier"},
        {key: "utilisateur", label: "Par"},
        {key: "n_fonds", label: "Fonds", class: "text-end"},
        {key: "n_elements", label: "Éléments", class: "text-end"},
        {key: "statut", label: "Statut"},
        {key: "actions", label: ""},
      ],
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    nouveaux() {
      return this.apercu ? this.apercu.fonds.filter((f) => !f.deja_en_base) : [];
    },
    urlModele() {
      // Le BOM permet à Excel de reconnaître l'UTF-8.
      const contenu = "﻿" + [COLONNES, ...EXEMPLE].map(ligneCsv).join("\r\n") + "\r\n";
      return URL.createObjectURL(new Blob([contenu], {type: "text/csv;charset=utf-8"}));
    },
  },
  watch: {
    fichier(nouveau) {
      this.apercu = null;
      if (nouveau) {
        this.erreur = "";
        this.message = "";
      }
    },
  },
  mounted() {
    this.chargerImports();
  },
  beforeUnmount() {
    URL.revokeObjectURL(this.urlModele);
  },
  methods: {
    formaterDate(iso) {
      return iso ? new Date(iso + "Z").toLocaleString("fr-FR") : "";
    },
    envoyer(essai) {
      const formData = new FormData();
      formData.append("file", this.fichier);
      formData.append("essai", essai ? "1" : "0");
      this.occupe = true;
      this.erreur = "";
      this.message = "";
      return importFondsPrives(formData, this.token)
        .catch((e) => {
          this.erreur = e.response?.data?.message || "L'envoi du fichier a échoué.";
          throw e;
        })
        .finally(() => {
          this.occupe = false;
        });
    },
    analyser() {
      this.envoyer(true).then((r) => {
        this.apercu = r.data;
      }).catch(() => {});
    },
    importer() {
      this.envoyer(false).then((r) => {
        const stats = Object.fromEntries(r.data.ecriture.map((s) => [s.libelle, s.valeur]));
        const n = (stats.sous_fonds || 0) + (stats.dossier || 0) + (stats.piece || 0);
        this.message = `Import n° ${r.data.id_import} terminé : ${stats.fonds || 0} fonds et ${n} éléments créés.`;
        this.apercu = null;
        this.fichier = null;
        this.chargerImports();
      }).catch(() => {});
    },
    annuler(id) {
      this.occupe = true;
      this.erreur = "";
      annulerImportFondsPrives(id, this.token)
        .then((r) => {
          this.message = `Import n° ${id} annulé : ${r.data.n_fonds} fonds et ${r.data.n_elements} éléments supprimés.`;
          this.chargerImports();
        })
        .catch((e) => {
          this.erreur = e.response?.data?.message || "L'annulation a échoué.";
        })
        .finally(() => {
          this.occupe = false;
          this.aConfirmer = null;
        });
    },
    chargerImports() {
      retrieveImportsFondsPrives(this.token)
        .then((r) => {
          this.imports = r.data.imports;
        })
        .catch(() => {
          this.erreur = "Impossible de charger la liste des imports.";
        });
    },
  },
};
</script>
