<template>
  <BContainer class="text-start">
    <p class="mb-1">
      <router-link :to="{name: 'liste-demandes-bibliographiques'}">← Demandes bibliographiques</router-link>
    </p>
    <h2 class="mt-2">{{ estNouvelle ? "Nouvelle demande bibliographique" : form.objet || "Demande" }}</h2>
    <p v-if="d" class="small text-muted">
      Saisie par {{ d.createur || "—" }} le {{ dateHeure(d.date_creation) }}
      <span v-if="d.date_derniere_modification"> · modifiée le {{ dateHeure(d.date_derniere_modification) }}</span>
    </p>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>
    <BAlert v-if="message" :model-value="true" variant="success" dismissible @close="message = ''">
      {{ message }}
    </BAlert>

    <form v-if="estNouvelle || d" class="card card-body" @submit.prevent="enregistrer">
      <BAlert :model-value="true" variant="info" class="small py-2">
        Ne saisissez ni le nom ni les coordonnées du demandeur : on garde seulement la trace de l'aide apportée.
      </BAlert>
      <BFormGroup label="Objet" label-for="demande-objet">
        <BFormInput id="demande-objet" v-model="form.objet" maxlength="300" required
                    placeholder="Ex. : moulins du Cher au XIXe siècle"/>
      </BFormGroup>
      <div class="row g-2 mt-1">
        <BFormGroup class="col-md-3" label="Reçue le" label-for="demande-reception">
          <BFormInput id="demande-reception" v-model="form.date_reception" type="date"/>
        </BFormGroup>
        <BFormGroup class="col-md-3" label="Répondue le" label-for="demande-reponse">
          <BFormInput id="demande-reponse" v-model="form.date_reponse" type="date"/>
        </BFormGroup>
        <BFormGroup class="col-md-3" label="Canal" label-for="demande-canal">
          <BFormSelect id="demande-canal" v-model="form.canal" :options="optionsCanal"/>
        </BFormGroup>
        <BFormGroup class="col-md-3" label="Statut (facultatif)" label-for="demande-statut">
          <BFormSelect id="demande-statut" v-model="form.statut" :options="optionsStatut"/>
        </BFormGroup>
      </div>
      <BFormGroup class="mt-2" label="Bénévole qui a répondu" label-for="demande-benevole">
        <BFormSelect id="demande-benevole" v-model="form.id_benevole" :options="optionsBenevoles"/>
      </BFormGroup>
      <BFormGroup class="mt-2" label="Demande" label-for="demande-texte">
        <BFormTextarea id="demande-texte" v-model="form.texte_demande" rows="4"/>
      </BFormGroup>
      <BFormGroup class="mt-2" label="Réponse" label-for="demande-reponse-texte">
        <BFormTextarea id="demande-reponse-texte" v-model="form.texte_reponse" rows="5"/>
      </BFormGroup>
      <div class="d-flex gap-2 mt-3">
        <BButton type="submit" variant="primary" :disabled="enCours || !form.objet.trim()">
          {{ estNouvelle ? "Créer la demande" : "Enregistrer" }}
        </BButton>
        <template v-if="d && d.peut_supprimer">
          <BButton v-if="!confirmerSuppression" variant="outline-danger" class="ms-auto"
                   @click="confirmerSuppression = true">Supprimer</BButton>
          <template v-else>
            <BButton variant="danger" class="ms-auto" :disabled="enCours" @click="supprimer">
              Confirmer la suppression
            </BButton>
            <BButton variant="link" @click="confirmerSuppression = false">Annuler</BButton>
          </template>
        </template>
      </div>
    </form>

    <template v-if="d">
      <!-- Thématiques concernées -->
      <section class="mt-4" aria-labelledby="titre-demande-thematiques">
        <h3 id="titre-demande-thematiques" class="h5">Thématiques concernées</h3>
        <ul v-if="d.thematiques.length" class="small">
          <li v-for="t in d.thematiques" :key="t.id">
            <router-link :to="{name: 'lire-thematique', params: {id: t.id}}">{{ t.titre }}</router-link>
            <span class="text-muted"> · liée le {{ dateHeure(t.date_association) }}
              <template v-if="t.associee_par"> par {{ t.associee_par }}</template></span>
            <BButton size="sm" variant="link" class="p-0 ms-2 text-danger" :disabled="enCours"
                     @click="dissocier(t.id)">Retirer</BButton>
          </li>
        </ul>
        <p v-else class="small text-muted">Aucune thématique liée.</p>
        <div class="d-flex gap-2 align-items-center">
          <BFormSelect v-model="thematiqueChoisie" :options="optionsThematiques" size="sm" class="w-auto"
                       aria-label="Thématique à lier"/>
          <BButton size="sm" variant="outline-primary" :disabled="enCours || !thematiqueChoisie" @click="associer">
            Lier
          </BButton>
        </div>
      </section>

      <!-- Ouvrages utilisés -->
      <section class="mt-4" aria-labelledby="titre-demande-ouvrages">
        <h3 id="titre-demande-ouvrages" class="h5">
          Ouvrages utilisés <span class="text-muted">({{ d.enregistrements.length }})</span>
        </h3>
        <ul v-if="d.enregistrements.length" class="small">
          <li v-for="e in d.enregistrements" :key="e.id">
            <router-link :to="`/catalogue/lire/${e.id}`">{{ e.cote || "—" }}</router-link>
            {{ e.titre }}<span v-if="e.auteurs" class="text-muted"> — {{ e.auteurs }}</span>
            <BButton size="sm" variant="link" class="p-0 ms-2 text-danger" :disabled="enCours"
                     @click="retirerOuvrage(e.id)">Retirer</BButton>
          </li>
        </ul>
        <ChoixEnregistrement :exclus="d.enregistrements.map((e) => e.id)" @choisir="ajouterOuvrage"/>
      </section>

      <!-- Fichiers -->
      <section class="mt-4 mb-4" aria-labelledby="titre-demande-fichiers">
        <h3 id="titre-demande-fichiers" class="h5">Fichiers joints</h3>
        <FichiersJoints :cible="{demande: d.id}" :fichiers="d.fichiers" @update:fichiers="d.fichiers = $event"/>
      </section>
    </template>
  </BContainer>
</template>

<script>
import {
  BAlert, BButton, BContainer, BFormGroup, BFormInput, BFormSelect, BFormTextarea
} from "bootstrap-vue-next";
import {
  addEnregistrementDemande, addThematiqueDemande, createDemandeBibliographique, deleteDemandeBibliographique,
  removeEnregistrementDemande, removeThematiqueDemande, retrieveBenevoles, retrieveDemandeBibliographique,
  retrieveThematiques, updateDemandeBibliographique
} from "@/services/api";
import ChoixEnregistrement from "@/components/thematiques/ChoixEnregistrement.vue";
import FichiersJoints from "@/components/thematiques/FichiersJoints.vue";
import {CANAUX, dateHeure, messageErreur, STATUTS} from "@/components/thematiques/formats";

function formulaireVide(idBenevole) {
  return {
    objet: "", texte_demande: "", texte_reponse: "", canal: "", statut: "",
    date_reception: new Date().toISOString().slice(0, 10), date_reponse: "", id_benevole: idBenevole ?? null,
  };
}

export default {
  name: "LireDemande",
  components: {
    BAlert, BButton, BContainer, BFormGroup, BFormInput, BFormSelect, BFormTextarea, ChoixEnregistrement,
    FichiersJoints,
  },
  data() {
    return {
      d: null,
      form: formulaireVide(this.$store.state.connectionInfo.id),
      benevoles: [],
      thematiques: [],
      thematiqueChoisie: null,
      erreur: "",
      message: "",
      enCours: false,
      confirmerSuppression: false,
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    estNouvelle() {
      return !this.$route.params.id;
    },
    id() {
      return parseInt(this.$route.params.id);
    },
    optionsCanal() {
      return [{value: "", text: "—"}, ...Object.entries(CANAUX).map(([value, text]) => ({value, text}))];
    },
    optionsStatut() {
      return [{value: "", text: "—"}, ...Object.entries(STATUTS).map(([value, text]) => ({value, text}))];
    },
    optionsBenevoles() {
      return [{value: null, text: "—"}, ...this.benevoles.map((b) => ({value: b.id, text: b.nom}))];
    },
    optionsThematiques() {
      const deja = new Set((this.d?.thematiques || []).map((t) => t.id));
      return [{value: null, text: "Choisir une thématique"},
        ...this.thematiques.filter((t) => !deja.has(t.id)).map((t) => ({value: t.id, text: t.titre}))];
    },
  },
  watch: {
    "$route.params.id": {
      handler() {
        this.charger();
      },
      immediate: true,
    },
  },
  mounted() {
    retrieveBenevoles(this.token).then((r) => {
      this.benevoles = r.data.benevoles;
    }).catch(() => {});
    retrieveThematiques({}, this.token).then((r) => {
      this.thematiques = r.data.thematiques;
    }).catch(() => {});
  },
  methods: {
    dateHeure,
    remplir(demande) {
      this.d = demande;
      this.form = {
        objet: demande.objet,
        texte_demande: demande.texte_demande,
        texte_reponse: demande.texte_reponse,
        canal: demande.canal,
        statut: demande.statut,
        date_reception: demande.date_reception || "",
        date_reponse: demande.date_reponse || "",
        id_benevole: demande.benevole ? demande.benevole.id : null,
      };
    },
    appliquer(promesse, defaut) {
      this.enCours = true;
      this.erreur = "";
      return promesse
        .then((r) => {
          this.remplir(r.data.demande);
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
      this.erreur = "";
      this.message = "";
      if (this.estNouvelle) {
        this.d = null;
        this.form = formulaireVide(this.$store.state.connectionInfo.id);
        return;
      }
      this.appliquer(retrieveDemandeBibliographique(this.id, this.token), "Impossible de charger la demande.");
    },
    donnees() {
      return {...this.form, objet: this.form.objet.trim()};
    },
    enregistrer() {
      if (this.estNouvelle) {
        this.enCours = true;
        this.erreur = "";
        createDemandeBibliographique(this.donnees(), this.token)
          .then((r) => {
            this.$router.replace({name: "lire-demande-bibliographique", params: {id: r.data.demande.id}});
          })
          .catch((e) => {
            this.erreur = messageErreur(e, "La demande n'a pas pu être créée.");
          })
          .finally(() => {
            this.enCours = false;
          });
        return;
      }
      this.appliquer(updateDemandeBibliographique(this.id, this.donnees(), this.token),
          "La demande n'a pas pu être enregistrée.").then((r) => {
        if (r) this.message = "Demande enregistrée.";
      });
    },
    supprimer() {
      this.enCours = true;
      deleteDemandeBibliographique(this.id, this.token)
        .then(() => {
          this.$router.push({name: "liste-demandes-bibliographiques"});
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "La demande n'a pas pu être supprimée.");
        })
        .finally(() => {
          this.enCours = false;
          this.confirmerSuppression = false;
        });
    },
    associer() {
      this.appliquer(addThematiqueDemande(this.id, this.thematiqueChoisie, this.token),
          "La thématique n'a pas pu être liée.").then(() => {
        this.thematiqueChoisie = null;
      });
    },
    dissocier(idThematique) {
      this.appliquer(removeThematiqueDemande(this.id, idThematique, this.token),
          "La thématique n'a pas pu être retirée.");
    },
    ajouterOuvrage(idEnregistrement) {
      this.appliquer(addEnregistrementDemande(this.id, idEnregistrement, this.token),
          "L'ouvrage n'a pas pu être ajouté.");
    },
    retirerOuvrage(idEnregistrement) {
      this.appliquer(removeEnregistrementDemande(this.id, idEnregistrement, this.token),
          "L'ouvrage n'a pas pu être retiré.");
    },
  },
};
</script>
