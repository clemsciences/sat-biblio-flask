<template>
  <BContainer class="text-start">
    <AppTitle info="Une liste regroupe des favoris pour un projet (exposition, article…). Un favori peut être dans
                    plusieurs listes. Chaque liste peut être exportée en Excel ou en PDF. Elles ne sont visibles que
                    par vous."
              id="info-listes-favoris">
      Mes listes de favoris
    </AppTitle>

    <p class="mb-3">
      <router-link :to="{name: 'mes-favoris'}">Tous mes favoris</router-link>
    </p>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>

    <form class="row g-2 mb-4" @submit.prevent="creer">
      <div class="col-md-4">
        <BFormInput v-model="nouvelle.nom" maxlength="200" placeholder="Nom de la nouvelle liste"
                    aria-label="Nom de la nouvelle liste"/>
      </div>
      <div class="col-md-6">
        <BFormInput v-model="nouvelle.description" maxlength="5000" placeholder="À quoi sert-elle ? (facultatif)"
                    aria-label="Description de la nouvelle liste"/>
      </div>
      <div class="col-md-2 d-grid">
        <BButton type="submit" variant="primary" :disabled="!nouvelle.nom.trim() || enCours">Créer</BButton>
      </div>
    </form>

    <p v-if="charge && !listes.length" class="text-muted">
      Aucune liste pour l'instant.
    </p>

    <BRow cols="1" cols-md="2" cols-lg="3" class="g-3">
      <BCol v-for="l in listes" :key="l.id">
        <BCard class="h-100">
          <h3 class="h5">
            <router-link :to="{name: 'lire-liste-de-favoris', params: {id: l.id}}">{{ l.nom }}</router-link>
          </h3>
          <p v-if="l.description" class="description small mb-2">{{ l.description }}</p>
          <p class="small text-muted mb-0">
            {{ l.n_favoris }} ouvrage{{ l.n_favoris > 1 ? "s" : "" }} — créée le {{ dateHeure(l.date_creation) }}
          </p>
          <template #footer>
            <div class="d-flex gap-2">
              <BButton size="sm" variant="outline-primary" :to="{name: 'lire-liste-de-favoris', params: {id: l.id}}">
                Ouvrir
              </BButton>
              <BButton v-if="idASupprimer !== l.id" size="sm" variant="outline-danger" class="ms-auto"
                       @click="idASupprimer = l.id">
                Supprimer
              </BButton>
              <template v-else>
                <BButton size="sm" variant="danger" class="ms-auto" :disabled="enCours" @click="supprimer(l)">
                  Supprimer la liste ?
                </BButton>
                <BButton size="sm" variant="outline-secondary" @click="idASupprimer = null">Non</BButton>
              </template>
            </div>
          </template>
        </BCard>
      </BCol>
    </BRow>
    <p v-if="listes.length" class="small text-muted mt-3">
      Supprimer une liste ne retire pas ses ouvrages de vos favoris.
    </p>
  </BContainer>
</template>

<script>
import {BAlert, BButton, BCard, BCol, BContainer, BFormInput, BRow} from "bootstrap-vue-next";
import AppTitle from "@/components/visuel/AppTitle.vue";
import {createListeFavoris, deleteListeFavoris, retrieveListesFavoris} from "@/services/api";
import {dateHeure, messageErreur} from "@/components/thematiques/formats";

export default {
  name: "MesListesFavoris",
  components: {AppTitle, BAlert, BButton, BCard, BCol, BContainer, BFormInput, BRow},
  data() {
    return {
      listes: [],
      charge: false,
      erreur: "",
      enCours: false,
      nouvelle: {nom: "", description: ""},
      idASupprimer: null,
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
  },
  mounted() {
    this.charger();
  },
  methods: {
    dateHeure,
    charger() {
      retrieveListesFavoris(this.token)
        .then((r) => {
          this.listes = r.data.listes;
          this.charge = true;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "Impossible de charger les listes.");
        });
    },
    creer() {
      this.enCours = true;
      this.erreur = "";
      createListeFavoris(this.nouvelle.nom.trim(), this.token, this.nouvelle.description.trim())
        .then((r) => {
          this.$router.push({name: "lire-liste-de-favoris", params: {id: r.data.liste.id}});
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "La liste n'a pas pu être créée.");
        })
        .finally(() => {
          this.enCours = false;
        });
    },
    supprimer(liste) {
      this.enCours = true;
      deleteListeFavoris(liste.id, this.token)
        .then(() => {
          this.listes = this.listes.filter((l) => l.id !== liste.id);
          this.idASupprimer = null;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "La liste n'a pas pu être supprimée.");
        })
        .finally(() => {
          this.enCours = false;
        });
    },
  },
};
</script>

<style scoped>
.description {
  white-space: pre-line;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
