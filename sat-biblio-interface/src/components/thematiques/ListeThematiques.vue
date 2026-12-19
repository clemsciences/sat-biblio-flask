<template>
  <BContainer>
    <AppTitle info="Une thématique regroupe des ouvrages selon la vision d'un ou de plusieurs bénévoles."
              id="info-thematiques">
      Thématiques
    </AppTitle>

    <div class="d-flex flex-wrap gap-2 mb-3">
      <form class="d-flex gap-2 flex-grow-1" role="search" @submit.prevent="charger">
        <BFormInput v-model="q" type="search" placeholder="Chercher dans les titres et descriptions"
                    aria-label="Chercher une thématique"/>
        <BButton type="submit" variant="outline-primary">Chercher</BButton>
      </form>
      <BButton variant="primary" @click="creationOuverte = !creationOuverte">Nouvelle thématique</BButton>
    </div>

    <form v-if="creationOuverte" class="card card-body mb-3" @submit.prevent="creer">
      <BFormGroup label="Titre" label-for="nouvelle-thematique-titre">
        <BFormInput id="nouvelle-thematique-titre" v-model="nouvelle.titre" maxlength="200" required/>
      </BFormGroup>
      <BFormGroup label="Description" label-for="nouvelle-thematique-description" class="mt-2">
        <BFormTextarea id="nouvelle-thematique-description" v-model="nouvelle.description" rows="3"
                       placeholder="Ce que regroupe cette thématique, et pourquoi."/>
      </BFormGroup>
      <p class="small text-muted mt-2 mb-2">Vous en serez bénévole ; vous pourrez en ajouter d'autres ensuite.</p>
      <div class="d-flex gap-2">
        <BButton type="submit" variant="primary" :disabled="enCours || !nouvelle.titre.trim()">Créer</BButton>
        <BButton variant="outline-secondary" @click="creationOuverte = false">Annuler</BButton>
      </div>
    </form>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>
    <p v-else-if="charge && !thematiques.length" class="text-muted">Aucune thématique.</p>

    <div class="list-group">
      <router-link v-for="t in thematiques" :key="t.id" :to="{name: 'lire-thematique', params: {id: t.id}}"
                   class="list-group-item list-group-item-action text-start">
        <div class="d-flex justify-content-between flex-wrap gap-2">
          <strong>{{ t.titre }}</strong>
          <span class="small text-muted">
            {{ t.n_enregistrements }} ouvrage(s) · {{ t.n_notes }} note(s) · {{ t.n_demandes }} demande(s)
          </span>
        </div>
        <div v-if="t.description" class="small description">{{ t.description }}</div>
        <div class="small text-muted">
          {{ t.benevoles.map((b) => b.nom).join(", ") }} — créée le {{ date(t.date_creation) }}
        </div>
      </router-link>
    </div>
  </BContainer>
</template>

<script>
import {BAlert, BButton, BContainer, BFormGroup, BFormInput, BFormTextarea} from "bootstrap-vue-next";
import AppTitle from "@/components/visuel/AppTitle.vue";
import {createThematique, retrieveThematiques} from "@/services/api";
import {date, messageErreur} from "./formats";

export default {
  name: "ListeThematiques",
  components: {AppTitle, BAlert, BButton, BContainer, BFormGroup, BFormInput, BFormTextarea},
  data() {
    return {
      q: "",
      thematiques: [],
      charge: false,
      erreur: "",
      creationOuverte: false,
      nouvelle: {titre: "", description: ""},
      enCours: false,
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
    date,
    charger() {
      this.erreur = "";
      retrieveThematiques({q: this.q.trim()}, this.token)
        .then((r) => {
          this.thematiques = r.data.thematiques;
          this.charge = true;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "Impossible de charger les thématiques.");
        });
    },
    creer() {
      this.enCours = true;
      this.erreur = "";
      createThematique({titre: this.nouvelle.titre.trim(), description: this.nouvelle.description.trim()},
          this.token)
        .then((r) => {
          this.$router.push({name: "lire-thematique", params: {id: r.data.thematique.id}});
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "La thématique n'a pas pu être créée.");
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
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
