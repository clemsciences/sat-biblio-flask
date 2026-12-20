<template>
  <BContainer class="text-start">
    <AppTitle info="Les ouvrages que vous avez mis en favori depuis leur fiche. Ils ne sont visibles que par vous."
              id="info-favoris">
      Mes favoris
    </AppTitle>

    <p class="mb-3">
      <router-link :to="{name: 'mes-listes-de-favoris'}">Mes listes de favoris</router-link>
      <span class="text-muted small"> — pour regrouper des favoris par projet, les exporter en Excel ou en PDF.</span>
    </p>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>

    <p v-if="charge && !favoris.length" class="text-muted">
      Aucun favori. Ajoutez-en depuis la fiche d'un ouvrage du
      <router-link to="/catalogue">catalogue</router-link>.
    </p>

    <ul class="list-unstyled">
      <li v-for="f in favoris" :key="f.id" class="py-2 border-bottom">
        <div class="d-flex flex-wrap gap-2 align-items-baseline">
          <router-link :to="`/catalogue/lire/${f.id_enregistrement}`" class="fw-semibold">
            {{ f.enregistrement.cote || "—" }}
          </router-link>
          <span>{{ f.enregistrement.titre }}</span>
          <span v-if="f.enregistrement.auteurs" class="text-muted">— {{ f.enregistrement.auteurs }}</span>
          <span class="small text-muted ms-auto">ajouté le {{ dateHeure(f.date_ajout) }}</span>
        </div>
        <div v-if="f.listes.length" class="small">
          <router-link v-for="l in f.listes" :key="l.id" :to="{name: 'lire-liste-de-favoris', params: {id: l.id}}"
                       class="badge text-bg-light border me-1 text-decoration-none">
            {{ l.nom }}
          </router-link>
        </div>
        <template v-if="idEnEdition === f.id">
          <BFormTextarea v-model="brouillon.note" rows="2" max-rows="8" maxlength="10000" class="mt-1"
                         aria-label="Note personnelle"/>
          <div v-if="listes.length" class="mt-1 small">
            <span class="text-muted">Listes :</span>
            <BFormCheckboxGroup v-model="brouillon.listes" class="d-inline ms-1"
                                :options="listes.map((l) => ({value: l.id, text: l.nom}))"/>
          </div>
          <div class="mt-1 d-flex gap-2">
            <BButton size="sm" variant="primary" :disabled="enCours" @click="enregistrer(f)">Enregistrer</BButton>
            <BButton size="sm" variant="outline-secondary" @click="idEnEdition = null">Annuler</BButton>
          </div>
        </template>
        <template v-else>
          <p v-if="f.note" class="note small mb-1">{{ f.note }}</p>
          <BButton size="sm" variant="link" class="p-0 me-2" @click="editer(f)">Note et listes</BButton>
          <BButton size="sm" variant="link" class="p-0 text-danger" :disabled="enCours" @click="retirer(f)">
            Retirer des favoris
          </BButton>
        </template>
      </li>
    </ul>
  </BContainer>
</template>

<script>
import {BAlert, BButton, BContainer, BFormCheckboxGroup, BFormTextarea} from "bootstrap-vue-next";
import AppTitle from "@/components/visuel/AppTitle.vue";
import {deleteFavori, retrieveFavoris, retrieveListesFavoris, updateFavori} from "@/services/api";
import {dateHeure, messageErreur} from "@/components/thematiques/formats";

export default {
  name: "MesFavoris",
  components: {AppTitle, BAlert, BButton, BContainer, BFormCheckboxGroup, BFormTextarea},
  data() {
    return {
      favoris: [],
      listes: [],
      charge: false,
      erreur: "",
      enCours: false,
      idEnEdition: null,
      brouillon: {note: "", listes: []},
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
  },
  mounted() {
    retrieveListesFavoris(this.token)
      .then((r) => {
        this.listes = r.data.listes;
      })
      .catch(this.echec("Impossible de charger les listes."));
    this.chargerFavoris();
  },
  methods: {
    dateHeure,
    echec(defaut) {
      return (e) => {
        this.erreur = messageErreur(e, defaut);
      };
    },
    chargerFavoris() {
      retrieveFavoris({}, this.token)
        .then((r) => {
          this.favoris = r.data.favoris;
          this.charge = true;
        })
        .catch(this.echec("Impossible de charger les favoris."));
    },
    editer(favori) {
      this.idEnEdition = favori.id;
      this.brouillon = {note: favori.note, listes: favori.listes.map((l) => l.id)};
    },
    enregistrer(favori) {
      this.enCours = true;
      updateFavori(favori.id, this.brouillon, this.token)
        .then((r) => {
          this.idEnEdition = null;
          this.favoris = this.favoris.map((f) => (f.id === favori.id ? r.data.favori : f));
        })
        .catch(this.echec("Le favori n'a pas pu être enregistré."))
        .finally(() => {
          this.enCours = false;
        });
    },
    retirer(favori) {
      this.enCours = true;
      deleteFavori(favori.id, this.token)
        .then(() => {
          this.favoris = this.favoris.filter((f) => f.id !== favori.id);
        })
        .catch(this.echec("Le favori n'a pas pu être retiré."))
        .finally(() => {
          this.enCours = false;
        });
    },
  },
};
</script>

<style scoped>
.note {
  white-space: pre-line;
  border-left: 3px solid var(--bs-border-color, #dee2e6);
  padding-left: .5rem;
}
</style>
