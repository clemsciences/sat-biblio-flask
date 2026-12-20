<template>
  <section class="card card-body text-start" aria-labelledby="titre-liens-ouvrage">
    <h3 id="titre-liens-ouvrage" class="h6">Thématiques et demandes bibliographiques</h3>
    <p v-if="erreur" class="small text-danger mb-1">{{ erreur }}</p>

    <div class="small">
      <strong>Thématiques :</strong>&nbsp;
      <template v-if="thematiques.length">
        <span v-for="(t, i) in thematiques" :key="t.id">
          <router-link :to="{name: 'lire-thematique', params: {id: t.id}}">{{ t.titre }}</router-link>
          <BButton v-if="t.peut_modifier" size="sm" variant="link" class="p-0 ms-1 text-danger align-baseline"
                   :aria-label="`Retirer de la thématique ${t.titre}`" :disabled="enCours"
                   @click="retirer(t.id)">×</BButton><span v-if="i < thematiques.length - 1">, </span>
        </span>
      </template>
      <span v-else class="text-muted">aucune</span>
    </div>
    <div v-if="optionsThematiques.length > 1" class="d-flex gap-2 align-items-center mt-1">
      <BFormSelect v-model="thematiqueChoisie" :options="optionsThematiques" size="sm" class="w-auto"
                   aria-label="Thématique où ajouter cet ouvrage"/>
      <BButton size="sm" variant="outline-primary" :disabled="enCours || !thematiqueChoisie" @click="ajouter">
        Ajouter à la thématique
      </BButton>
    </div>

    <div class="small mt-2">
      <strong>Demandes :</strong>&nbsp;
      <template v-if="demandes.length">
        <span v-for="(d, i) in demandes" :key="d.id">
          <router-link :to="{name: 'lire-demande-bibliographique', params: {id: d.id}}">{{ d.objet }}</router-link>
          <span v-if="i < demandes.length - 1">, </span>
        </span>
      </template>
      <span v-else class="text-muted">aucune</span>
    </div>
  </section>
</template>

<script>
import {BButton, BFormSelect} from "bootstrap-vue-next";
import {
  addEnregistrementThematique, removeEnregistrementThematique, retrieveThematiques,
  retrieveThematiquesEtDemandesEnregistrement
} from "@/services/api";
import {messageErreur} from "./formats";

// Sur la fiche d'un ouvrage (contributeurs et au-delà) : ses thématiques et les demandes qui l'ont utilisé.
export default {
  name: "LiensOuvrage",
  components: {BButton, BFormSelect},
  props: {
    idEnregistrement: {type: Number, required: true},
  },
  data() {
    return {thematiques: [], demandes: [], modifiables: [], thematiqueChoisie: null, enCours: false, erreur: ""};
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    optionsThematiques() {
      const deja = new Set(this.thematiques.map((t) => t.id));
      return [{value: null, text: "Choisir une de mes thématiques"},
        ...this.modifiables.filter((t) => !deja.has(t.id)).map((t) => ({value: t.id, text: t.titre}))];
    },
  },
  watch: {
    idEnregistrement: {
      handler() {
        this.charger();
      },
      immediate: true,
    },
  },
  methods: {
    charger() {
      this.erreur = "";
      retrieveThematiquesEtDemandesEnregistrement(this.idEnregistrement, this.token)
        .then((r) => {
          this.thematiques = r.data.thematiques;
          this.demandes = r.data.demandes;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "Impossible de charger les thématiques de cet ouvrage.");
        });
      retrieveThematiques({}, this.token)
        .then((r) => {
          this.modifiables = r.data.thematiques.filter((t) => t.peut_modifier);
        })
        .catch(() => {});
    },
    executer(promesse, defaut) {
      this.enCours = true;
      this.erreur = "";
      promesse
        .then(() => this.charger())
        .catch((e) => {
          this.erreur = messageErreur(e, defaut);
        })
        .finally(() => {
          this.enCours = false;
        });
    },
    ajouter() {
      const id = this.thematiqueChoisie;
      this.thematiqueChoisie = null;
      this.executer(addEnregistrementThematique(id, this.idEnregistrement, this.token),
          "L'ouvrage n'a pas pu être ajouté à la thématique.");
    },
    retirer(idThematique) {
      this.executer(removeEnregistrementThematique(idThematique, this.idEnregistrement, this.token),
          "L'ouvrage n'a pas pu être retiré de la thématique.");
    },
  },
};
</script>
