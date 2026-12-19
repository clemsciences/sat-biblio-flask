<template>
  <BContainer class="text-start">
    <p class="mb-1"><router-link :to="{name: 'liste-thematiques'}">← Thématiques</router-link></p>
    <BAlert v-if="erreur" :model-value="true" variant="danger" class="mt-2">{{ erreur }}</BAlert>

    <template v-if="t">
      <!-- En-tête : titre, description, bénévoles -->
      <template v-if="!enEdition">
        <div class="d-flex justify-content-between align-items-start gap-2 mt-2">
          <h2>{{ t.titre }}</h2>
          <div v-if="t.peut_modifier || t.peut_supprimer" class="d-flex gap-2 flex-shrink-0">
            <BButton v-if="t.peut_modifier" size="sm" variant="outline-primary" @click="editer">Modifier</BButton>
            <template v-if="t.peut_supprimer">
              <BButton v-if="!confirmerSuppression" size="sm" variant="outline-danger"
                       @click="confirmerSuppression = true">Supprimer</BButton>
              <template v-else>
                <BButton size="sm" variant="danger" :disabled="enCours" @click="supprimer">
                  Confirmer la suppression
                </BButton>
                <BButton size="sm" variant="link" @click="confirmerSuppression = false">Annuler</BButton>
              </template>
            </template>
          </div>
        </div>
        <p v-if="t.description" class="description">{{ t.description }}</p>
        <p class="small text-muted">
          Proposée par {{ t.benevoles.map((b) => b.nom).join(", ") || "—" }} · créée le {{ dateHeure(t.date_creation) }}
          <span v-if="t.date_derniere_modification"> · modifiée le {{ dateHeure(t.date_derniere_modification) }}</span>
        </p>
      </template>

      <form v-else class="card card-body my-2" @submit.prevent="enregistrer">
        <BFormGroup label="Titre" label-for="thematique-titre">
          <BFormInput id="thematique-titre" v-model="brouillon.titre" maxlength="200" required/>
        </BFormGroup>
        <BFormGroup label="Description" label-for="thematique-description" class="mt-2">
          <BFormTextarea id="thematique-description" v-model="brouillon.description" rows="4"/>
        </BFormGroup>
        <BFormGroup label="Bénévoles" class="mt-2">
          <BFormCheckboxGroup v-model="brouillon.benevoles" :options="optionsBenevoles" stacked/>
        </BFormGroup>
        <div class="d-flex gap-2 mt-2">
          <BButton type="submit" variant="primary"
                   :disabled="enCours || !brouillon.titre.trim() || !brouillon.benevoles.length">
            Enregistrer
          </BButton>
          <BButton variant="outline-secondary" @click="enEdition = false">Annuler</BButton>
        </div>
      </form>

      <!-- Ouvrages -->
      <section class="mt-4" aria-labelledby="titre-ouvrages">
        <h3 id="titre-ouvrages" class="h5">
          Ouvrages <span class="text-muted">({{ t.enregistrements.length }})</span>
        </h3>
        <p v-if="!t.enregistrements.length" class="small text-muted">Aucun ouvrage pour le moment.</p>
        <BTable v-else :items="t.enregistrements" :fields="champsOuvrages" small hover responsive>
          <template #cell(cote)="{item}">
            <router-link :to="`/catalogue/lire/${item.id}`">{{ item.cote || "—" }}</router-link>
          </template>
          <template #cell(date_ajout)="{item}">{{ date(item.date_ajout) }}</template>
          <template #cell(actions)="{item}">
            <BButton v-if="t.peut_modifier" size="sm" variant="link" class="p-0 text-danger"
                     :disabled="enCours" @click="retirer(item.id)">Retirer</BButton>
          </template>
        </BTable>
        <div v-if="t.peut_modifier" class="mt-2">
          <p class="small mb-1">Ajouter un ouvrage (ou depuis sa fiche dans le catalogue) :</p>
          <ChoixEnregistrement :exclus="t.enregistrements.map((e) => e.id)" @choisir="ajouter"/>
        </div>
      </section>

      <!-- Demandes bibliographiques liées -->
      <section class="mt-4" aria-labelledby="titre-demandes">
        <h3 id="titre-demandes" class="h5">
          Demandes bibliographiques <span class="text-muted">({{ t.demandes.length }})</span>
        </h3>
        <p v-if="!t.demandes.length" class="small text-muted">
          Aucune demande n'est encore liée à cette thématique.
        </p>
        <ul v-else class="small">
          <li v-for="d in t.demandes" :key="d.id">
            <router-link :to="{name: 'lire-demande-bibliographique', params: {id: d.id}}">{{ d.objet }}</router-link>
            <span class="text-muted">
              <template v-if="d.date_reception"> · reçue le {{ date(d.date_reception) }}</template>
              · liée le {{ date(d.date_association) }}
            </span>
          </li>
        </ul>
      </section>

      <NotesThematique :id-thematique="t.id" @compte="t.n_notes = $event"/>
    </template>
  </BContainer>
</template>

<script>
import {
  BAlert, BButton, BContainer, BFormCheckboxGroup, BFormGroup, BFormInput, BFormTextarea, BTable
} from "bootstrap-vue-next";
import {
  addEnregistrementThematique, deleteThematique, removeEnregistrementThematique, retrieveBenevoles,
  retrieveThematique, updateThematique
} from "@/services/api";
import ChoixEnregistrement from "./ChoixEnregistrement.vue";
import NotesThematique from "./NotesThematique.vue";
import {date, dateHeure, messageErreur} from "./formats";

export default {
  name: "LireThematique",
  components: {
    BAlert, BButton, BContainer, BFormCheckboxGroup, BFormGroup, BFormInput, BFormTextarea, BTable,
    ChoixEnregistrement, NotesThematique,
  },
  data() {
    return {
      t: null,
      erreur: "",
      enEdition: false,
      brouillon: {titre: "", description: "", benevoles: []},
      benevoles: [],
      confirmerSuppression: false,
      enCours: false,
      champsOuvrages: [
        {key: "cote", label: "Cote"},
        {key: "titre", label: "Titre"},
        {key: "auteurs", label: "Auteurs"},
        {key: "annee", label: "Année"},
        {key: "date_ajout", label: "Ajouté le"},
        {key: "actions", label: ""},
      ],
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    id() {
      return parseInt(this.$route.params.id);
    },
    optionsBenevoles() {
      return this.benevoles.map((b) => ({value: b.id, text: b.nom}));
    },
  },
  watch: {
    id: {
      handler() {
        this.charger();
      },
      immediate: true,
    },
  },
  methods: {
    date,
    dateHeure,
    appliquer(promesse, defaut) {
      this.enCours = true;
      this.erreur = "";
      return promesse
        .then((r) => {
          this.t = r.data.thematique;
          return r;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, defaut);
        })
        .finally(() => {
          this.enCours = false;
        });
    },
    charger() {
      this.t = null;
      this.enEdition = false;
      this.appliquer(retrieveThematique(this.id, this.token), "Impossible de charger la thématique.");
    },
    editer() {
      this.brouillon = {
        titre: this.t.titre,
        description: this.t.description,
        benevoles: this.t.benevoles.map((b) => b.id),
      };
      this.enEdition = true;
      if (!this.benevoles.length) {
        retrieveBenevoles(this.token).then((r) => {
          this.benevoles = r.data.benevoles;
        });
      }
    },
    enregistrer() {
      this.appliquer(updateThematique(this.id, {
        titre: this.brouillon.titre.trim(),
        description: this.brouillon.description.trim(),
        benevoles: this.brouillon.benevoles,
      }, this.token), "La thématique n'a pas pu être modifiée.").then((r) => {
        if (r) this.enEdition = false;
      });
    },
    ajouter(idEnregistrement) {
      this.appliquer(addEnregistrementThematique(this.id, idEnregistrement, this.token),
          "L'ouvrage n'a pas pu être ajouté.");
    },
    retirer(idEnregistrement) {
      this.appliquer(removeEnregistrementThematique(this.id, idEnregistrement, this.token),
          "L'ouvrage n'a pas pu être retiré.");
    },
    supprimer() {
      this.enCours = true;
      deleteThematique(this.id, this.token)
        .then(() => {
          this.$router.push({name: "liste-thematiques"});
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "La thématique n'a pas pu être supprimée.");
        })
        .finally(() => {
          this.enCours = false;
          this.confirmerSuppression = false;
        });
    },
  },
};
</script>

<style scoped>
.description {
  white-space: pre-line;
}
</style>
