<template>
  <BContainer class="text-start">
    <p class="mb-2">
      <router-link :to="{name: 'mes-listes-de-favoris'}">← Mes listes de favoris</router-link>
    </p>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>

    <template v-if="liste">
      <!-- En-tête : nom et description, modifiables -->
      <form v-if="edition" class="mb-3" @submit.prevent="enregistrer">
        <BFormInput v-model="brouillon.nom" maxlength="200" class="mb-2" aria-label="Nom de la liste"/>
        <BFormTextarea v-model="brouillon.description" rows="2" max-rows="8" maxlength="5000"
                       placeholder="À quoi sert cette liste ? (reprise dans l'export PDF)"
                       aria-label="Description de la liste"/>
        <div class="mt-2 d-flex gap-2">
          <BButton type="submit" size="sm" variant="primary" :disabled="!brouillon.nom.trim() || enCours">
            Enregistrer
          </BButton>
          <BButton size="sm" variant="outline-secondary" @click="edition = false">Annuler</BButton>
        </div>
      </form>
      <div v-else class="mb-3">
        <div class="d-flex align-items-baseline gap-2">
          <h1 class="h3 mb-1">{{ liste.nom }}</h1>
          <BButton size="sm" variant="link" class="p-0" @click="editer">Modifier</BButton>
        </div>
        <p v-if="liste.description" class="description mb-1">{{ liste.description }}</p>
        <p class="small text-muted mb-0">
          {{ liste.n_favoris }} ouvrage{{ liste.n_favoris > 1 ? "s" : "" }} — créée le
          {{ dateHeure(liste.date_creation) }}
        </p>
      </div>

      <!-- Tri et exports -->
      <div class="d-flex flex-wrap align-items-center gap-3 py-2 mb-2 border-top border-bottom">
        <div class="d-flex align-items-center gap-2">
          <span class="small text-muted">Trier par</span>
          <BFormRadioGroup v-model="tri" :options="optionsTri" class="small"
                           @update:model-value="charger"/>
        </div>
        <div class="d-flex flex-wrap align-items-center gap-2 ms-lg-auto">
          <BButton size="sm" :disabled="!favoris.length || exportEnCours" @click="exporter('xlsx')">
            Exporter en Excel
          </BButton>
          <BButton size="sm" :disabled="!favoris.length || exportEnCours" @click="exporter('pdf')">
            Exporter en PDF
          </BButton>
          <BFormCheckbox v-model="avecNotes" class="small">Inclure mes notes dans le PDF</BFormCheckbox>
        </div>
      </div>

      <p v-if="!favoris.length" class="text-muted">
        Cette liste est vide. Ajoutez-y des ouvrages parmi vos favoris ci-dessous.
      </p>

      <ul class="list-unstyled">
        <li v-for="f in favoris" :key="f.id" class="py-2 border-bottom d-flex gap-2">
          <div class="flex-grow-1">
            <router-link :to="`/catalogue/lire/${f.id_enregistrement}`" class="fw-semibold me-2">
              {{ f.enregistrement.cote || "—" }}
            </router-link>
            <span>{{ f.enregistrement.titre }}</span>
            <span v-if="f.enregistrement.auteurs" class="text-muted"> — {{ f.enregistrement.auteurs }}</span>
            <p v-if="f.note" class="note small mb-0 mt-1">{{ f.note }}</p>
          </div>
          <BButton size="sm" variant="link" class="p-0 text-danger align-self-start" :disabled="enCours"
                   @click="retirer(f)">
            Retirer de la liste
          </BButton>
        </li>
      </ul>

      <!-- Ajout d'un favori -->
      <form class="d-flex flex-wrap gap-2 mt-3" @submit.prevent="ajouter">
        <BFormSelect v-model="aAjouter" :options="optionsAjout" class="w-auto flex-grow-1" style="max-width: 40rem"
                     aria-label="Favori à ajouter"/>
        <BButton type="submit" variant="outline-primary" :disabled="!aAjouter || enCours">Ajouter à la liste</BButton>
      </form>
      <p v-if="tousLesFavoris && optionsAjout.length === 1" class="small text-muted mt-1">
        Pour ajouter un autre ouvrage, mettez-le d'abord en favori depuis sa fiche.
      </p>

      <div class="mt-5">
        <BButton v-if="!confirmerSuppression" size="sm" variant="outline-danger" @click="confirmerSuppression = true">
          Supprimer la liste
        </BButton>
        <template v-else>
          <span class="small me-2">Supprimer la liste ? Les ouvrages restent dans vos favoris.</span>
          <BButton size="sm" variant="danger" class="me-2" :disabled="enCours" @click="supprimer">Supprimer</BButton>
          <BButton size="sm" variant="outline-secondary" @click="confirmerSuppression = false">Annuler</BButton>
        </template>
      </div>
    </template>
  </BContainer>
</template>

<script>
import {
  BAlert, BButton, BContainer, BFormCheckbox, BFormInput, BFormRadioGroup, BFormSelect, BFormTextarea
} from "bootstrap-vue-next";
import {
  addFavoriAListe, deleteListeFavoris, exportListeFavoris, removeFavoriDeListe, retrieveFavoris,
  retrieveListeFavoris, updateListeFavoris
} from "@/services/api";
import {dateHeure, messageErreur} from "@/components/thematiques/formats";

export default {
  name: "LireListeFavoris",
  components: {
    BAlert, BButton, BContainer, BFormCheckbox, BFormInput, BFormRadioGroup, BFormSelect, BFormTextarea,
  },
  data() {
    return {
      liste: null,
      favoris: [],
      tousLesFavoris: null,
      tri: "cote",
      optionsTri: [{value: "cote", text: "Cote"}, {value: "date", text: "Date d'ajout"}],
      avecNotes: false,
      erreur: "",
      enCours: false,
      exportEnCours: false,
      edition: false,
      brouillon: {nom: "", description: ""},
      aAjouter: null,
      confirmerSuppression: false,
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    id() {
      return parseInt(this.$route.params.id);
    },
    optionsAjout() {
      const deja = new Set(this.favoris.map((f) => f.id));
      const restants = (this.tousLesFavoris || []).filter((f) => !deja.has(f.id));
      return [
        {value: null, text: restants.length ? "Choisir un favori à ajouter" : "Tous vos favoris sont déjà dans la liste"},
        ...restants.map((f) => ({
          value: f.id,
          text: `${f.enregistrement.cote || "—"} — ${f.enregistrement.titre}`,
        })),
      ];
    },
  },
  watch: {
    "$route.params.id": {
      handler() {
        this.liste = null;
        this.edition = false;
        this.confirmerSuppression = false;
        this.charger();
      },
      immediate: true,
    },
  },
  mounted() {
    retrieveFavoris({}, this.token)
      .then((r) => {
        this.tousLesFavoris = r.data.favoris;
      })
      .catch(() => {});
  },
  methods: {
    dateHeure,
    echec(defaut) {
      return (e) => {
        this.erreur = messageErreur(e, defaut);
      };
    },
    charger() {
      retrieveListeFavoris(this.id, this.tri, this.token)
        .then((r) => {
          this.liste = r.data.liste;
          this.favoris = r.data.favoris;
        })
        .catch(this.echec("Impossible de charger la liste."));
    },
    editer() {
      this.brouillon = {nom: this.liste.nom, description: this.liste.description};
      this.edition = true;
    },
    enregistrer() {
      this.enCours = true;
      updateListeFavoris(this.id, {nom: this.brouillon.nom.trim(), description: this.brouillon.description.trim()},
          this.token)
        .then((r) => {
          this.liste = r.data.liste;
          this.edition = false;
        })
        .catch(this.echec("La liste n'a pas pu être enregistrée."))
        .finally(() => {
          this.enCours = false;
        });
    },
    ajouter() {
      this.enCours = true;
      addFavoriAListe(this.id, this.aAjouter, this.token)
        .then(() => {
          this.aAjouter = null;
          this.charger();
        })
        .catch(this.echec("L'ouvrage n'a pas pu être ajouté."))
        .finally(() => {
          this.enCours = false;
        });
    },
    retirer(favori) {
      this.enCours = true;
      removeFavoriDeListe(this.id, favori.id, this.token)
        .then((r) => {
          this.liste = r.data.liste;
          this.favoris = this.favoris.filter((f) => f.id !== favori.id);
        })
        .catch(this.echec("L'ouvrage n'a pas pu être retiré."))
        .finally(() => {
          this.enCours = false;
        });
    },
    exporter(format) {
      this.exportEnCours = true;
      this.erreur = "";
      exportListeFavoris(this.id, {format, notes: this.avecNotes ? "1" : "0", tri: this.tri}, this.token)
        .then((r) => {
          const url = URL.createObjectURL(r.data);
          const lien = document.createElement("a");
          lien.href = url;
          const base = this.liste.nom.replace(/[^\p{L}\p{N}_-]+/gu, "-").replace(/^-+|-+$/g, "").slice(0, 60);
          lien.download = `liste-${base || "favoris"}.${format}`;
          lien.click();
          setTimeout(() => URL.revokeObjectURL(url), 60_000);
        })
        .catch(this.echec("L'export n'a pas pu être fait."))
        .finally(() => {
          this.exportEnCours = false;
        });
    },
    supprimer() {
      this.enCours = true;
      deleteListeFavoris(this.id, this.token)
        .then(() => {
          this.$router.push({name: "mes-listes-de-favoris"});
        })
        .catch(this.echec("La liste n'a pas pu être supprimée."))
        .finally(() => {
          this.enCours = false;
        });
    },
  },
};
</script>

<style scoped>
.description, .note {
  white-space: pre-line;
}
.note {
  border-left: 3px solid var(--bs-border-color, #dee2e6);
  padding-left: .5rem;
}
</style>
