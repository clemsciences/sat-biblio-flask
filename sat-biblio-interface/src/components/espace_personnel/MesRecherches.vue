<template>
  <BContainer class="text-start">
    <AppTitle info="Les recherches que vous avez enregistrées depuis le catalogue. Elles ne sont visibles que par vous."
              id="info-recherches">
      Mes recherches
    </AppTitle>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>
    <p v-if="charge && !recherches.length" class="text-muted">
      Aucune recherche enregistrée. Dans le <router-link to="/catalogue">catalogue</router-link>, réglez vos filtres
      puis cliquez sur « Enregistrer cette recherche ».
    </p>

    <ul class="list-unstyled">
      <li v-for="r in recherches" :key="r.id" class="py-2 border-bottom">
        <div v-if="idEnEdition === r.id" class="d-flex gap-2">
          <BFormInput v-model="nom" size="sm" maxlength="200" placeholder="Nom (facultatif)" aria-label="Nom"
                      @keydown.enter="renommer(r)" @keydown.esc="idEnEdition = null"/>
          <BButton size="sm" variant="primary" @click="renommer(r)">OK</BButton>
          <BButton size="sm" variant="outline-secondary" @click="idEnEdition = null">Annuler</BButton>
        </div>
        <div v-else class="d-flex flex-wrap gap-2 align-items-baseline">
          <router-link :to="lien(r)" class="fw-semibold">{{ r.nom || "Recherche sans nom" }}</router-link>
          <span class="small text-muted">{{ dateHeure(r.date_creation) }}</span>
          <span class="ms-auto">
            <BButton size="sm" variant="link" class="p-0 me-2" @click="idEnEdition = r.id; nom = r.nom">
              Renommer
            </BButton>
            <template v-if="idASupprimer === r.id">
              <BButton size="sm" variant="danger" class="py-0 me-1" @click="supprimer(r)">Confirmer</BButton>
              <BButton size="sm" variant="link" class="p-0" @click="idASupprimer = null">Annuler</BButton>
            </template>
            <BButton v-else size="sm" variant="link" class="p-0 text-danger" @click="idASupprimer = r.id">
              Supprimer
            </BButton>
          </span>
        </div>
        <div class="small">{{ resume(r) }}</div>
      </li>
    </ul>
  </BContainer>
</template>

<script>
import {BAlert, BButton, BContainer, BFormInput} from "bootstrap-vue-next";
import AppTitle from "@/components/visuel/AppTitle.vue";
import {deleteRechercheEnregistree, retrieveRecherchesEnregistrees, updateRechercheEnregistree} from "@/services/api";
import {
  dateHeure, messageErreur, parametresPourCatalogue, resumeRecherche
} from "@/components/thematiques/formats";

export default {
  name: "MesRecherches",
  components: {AppTitle, BAlert, BButton, BContainer, BFormInput},
  data() {
    return {recherches: [], charge: false, erreur: "", idEnEdition: null, idASupprimer: null, nom: ""};
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    estAdmin() {
      return this.$store.getters.isAdmin;
    },
  },
  mounted() {
    this.charger();
  },
  methods: {
    dateHeure,
    resume(r) {
      return resumeRecherche(r.parametres, this.estAdmin);
    },
    lien(r) {
      // Le critère réservé aux administrateurs est retiré si l'on n'a plus ce droit.
      return {path: "/catalogue", query: parametresPourCatalogue(r.parametres, this.estAdmin)};
    },
    charger() {
      retrieveRecherchesEnregistrees(this.token)
        .then((r) => {
          this.recherches = r.data.recherches;
          this.charge = true;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "Impossible de charger vos recherches.");
        });
    },
    renommer(recherche) {
      updateRechercheEnregistree(recherche.id, this.nom.trim(), this.token)
        .then((r) => {
          Object.assign(recherche, r.data.recherche);
          this.idEnEdition = null;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "La recherche n'a pas pu être renommée.");
        });
    },
    supprimer(recherche) {
      deleteRechercheEnregistree(recherche.id, this.token)
        .then(() => {
          this.recherches = this.recherches.filter((r) => r.id !== recherche.id);
          this.idASupprimer = null;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "La recherche n'a pas pu être supprimée.");
        });
    },
  },
};
</script>
