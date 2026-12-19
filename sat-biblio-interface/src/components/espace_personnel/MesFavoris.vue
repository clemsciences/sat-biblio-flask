<template>
  <BContainer class="text-start">
    <AppTitle info="Les ouvrages que vous avez mis en favori depuis leur fiche. Ils ne sont visibles que par vous."
              id="info-favoris">
      Mes favoris
    </AppTitle>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>

    <!-- Listes -->
    <section class="mb-3" aria-labelledby="titre-listes">
      <h3 id="titre-listes" class="h6">Listes</h3>
      <div class="d-flex flex-wrap gap-2 align-items-center">
        <BButton size="sm" :variant="listeActive === null ? 'primary' : 'outline-primary'" @click="filtrer(null)">
          Tous
        </BButton>
        <template v-for="l in listes" :key="l.id">
          <span v-if="idListeEnEdition === l.id" class="d-inline-flex gap-1">
            <BFormInput v-model="nomListe" size="sm" maxlength="200" aria-label="Nom de la liste"
                        @keydown.enter="renommer(l)" @keydown.esc="idListeEnEdition = null"/>
            <BButton size="sm" variant="primary" :disabled="!nomListe.trim()" @click="renommer(l)">OK</BButton>
          </span>
          <BButtonGroup v-else size="sm">
            <BButton :variant="listeActive === l.id ? 'primary' : 'outline-primary'" @click="filtrer(l.id)">
              {{ l.nom }} <span class="opacity-75">({{ l.n_favoris }})</span>
            </BButton>
            <BButton variant="outline-secondary" title="Renommer" aria-label="Renommer la liste"
                     @click="idListeEnEdition = l.id; nomListe = l.nom">
              <IBiPencil aria-hidden="true"/>
            </BButton>
            <BButton v-if="idListeASupprimer !== l.id" variant="outline-danger" title="Supprimer la liste"
                     aria-label="Supprimer la liste" @click="idListeASupprimer = l.id">
              <IBiTrash aria-hidden="true"/>
            </BButton>
            <BButton v-else variant="danger" @click="supprimerListe(l)">Supprimer la liste ?</BButton>
          </BButtonGroup>
        </template>
        <form class="d-inline-flex gap-1" @submit.prevent="creerListe">
          <BFormInput v-model="nouvelleListe" size="sm" maxlength="200" placeholder="Nouvelle liste"
                      aria-label="Nom de la nouvelle liste"/>
          <BButton type="submit" size="sm" variant="outline-secondary" :disabled="!nouvelleListe.trim()">
            Créer
          </BButton>
        </form>
      </div>
      <p class="small text-muted mt-1 mb-0">Supprimer une liste ne retire pas ses ouvrages de vos favoris.</p>
    </section>

    <p v-if="charge && !favoris.length" class="text-muted">
      Aucun favori{{ listeActive !== null ? " dans cette liste" : "" }}. Ajoutez-en depuis la fiche d'un ouvrage du
      <router-link to="/catalogue">catalogue</router-link>.
    </p>

    <ul class="list-unstyled">
      <li v-for="f in favoris" :key="f.id" class="favori py-2 border-bottom">
        <div class="d-flex flex-wrap gap-2 align-items-baseline">
          <router-link :to="`/catalogue/lire/${f.id_enregistrement}`" class="fw-semibold">
            {{ f.enregistrement.cote || "—" }}
          </router-link>
          <span>{{ f.enregistrement.titre }}</span>
          <span v-if="f.enregistrement.auteurs" class="text-muted">— {{ f.enregistrement.auteurs }}</span>
          <span class="small text-muted ms-auto">ajouté le {{ dateHeure(f.date_ajout) }}</span>
        </div>
        <div class="small">
          <BBadge v-for="l in f.listes" :key="l.id" variant="light" class="me-1 border">{{ l.nom }}</BBadge>
        </div>
        <template v-if="idEnEdition === f.id">
          <BFormTextarea v-model="brouillon.note" rows="2" max-rows="8" maxlength="10000" class="mt-1"
                         aria-label="Note personnelle"/>
          <BFormCheckboxGroup v-if="listes.length" v-model="brouillon.listes" class="mt-1 small"
                              :options="listes.map((l) => ({value: l.id, text: l.nom}))"/>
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
import {
  BAlert, BBadge, BButton, BButtonGroup, BContainer, BFormCheckboxGroup, BFormInput, BFormTextarea
} from "bootstrap-vue-next";
import AppTitle from "@/components/visuel/AppTitle.vue";
import {
  createListeFavoris, deleteFavori, deleteListeFavoris, retrieveFavoris, retrieveListesFavoris, updateFavori,
  updateListeFavoris
} from "@/services/api";
import {dateHeure, messageErreur} from "@/components/thematiques/formats";

export default {
  name: "MesFavoris",
  components: {
    AppTitle, BAlert, BBadge, BButton, BButtonGroup, BContainer, BFormCheckboxGroup, BFormInput, BFormTextarea,
  },
  data() {
    return {
      favoris: [],
      listes: [],
      listeActive: null,
      charge: false,
      erreur: "",
      enCours: false,
      idEnEdition: null,
      brouillon: {note: "", listes: []},
      nouvelleListe: "",
      idListeEnEdition: null,
      idListeASupprimer: null,
      nomListe: "",
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
  },
  mounted() {
    if (this.$route.query.liste) this.listeActive = parseInt(this.$route.query.liste);
    this.chargerListes();
    this.chargerFavoris();
  },
  methods: {
    dateHeure,
    echec(defaut) {
      return (e) => {
        this.erreur = messageErreur(e, defaut);
      };
    },
    chargerListes() {
      retrieveListesFavoris(this.token)
        .then((r) => {
          this.listes = r.data.listes;
        })
        .catch(this.echec("Impossible de charger les listes."));
    },
    chargerFavoris() {
      const params = this.listeActive !== null ? {liste: this.listeActive} : {};
      retrieveFavoris(params, this.token)
        .then((r) => {
          this.favoris = r.data.favoris;
          this.charge = true;
        })
        .catch(this.echec("Impossible de charger les favoris."));
    },
    filtrer(idListe) {
      this.listeActive = idListe;
      this.$router.replace({query: idListe !== null ? {liste: idListe} : {}});
      this.chargerFavoris();
    },
    creerListe() {
      createListeFavoris(this.nouvelleListe.trim(), this.token)
        .then(() => {
          this.nouvelleListe = "";
          this.chargerListes();
        })
        .catch(this.echec("La liste n'a pas pu être créée."));
    },
    renommer(liste) {
      if (!this.nomListe.trim()) return;
      updateListeFavoris(liste.id, this.nomListe.trim(), this.token)
        .then(() => {
          this.idListeEnEdition = null;
          this.chargerListes();
          this.chargerFavoris();
        })
        .catch(this.echec("La liste n'a pas pu être renommée."));
    },
    supprimerListe(liste) {
      deleteListeFavoris(liste.id, this.token)
        .then(() => {
          this.idListeASupprimer = null;
          if (this.listeActive === liste.id) this.filtrer(null);
          else this.chargerFavoris();
          this.chargerListes();
        })
        .catch(this.echec("La liste n'a pas pu être supprimée."));
    },
    editer(favori) {
      this.idEnEdition = favori.id;
      this.brouillon = {note: favori.note, listes: favori.listes.map((l) => l.id)};
    },
    enregistrer(favori) {
      this.enCours = true;
      updateFavori(favori.id, this.brouillon, this.token)
        .then(() => {
          this.idEnEdition = null;
          this.chargerFavoris();
          this.chargerListes();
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
          this.chargerListes();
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
