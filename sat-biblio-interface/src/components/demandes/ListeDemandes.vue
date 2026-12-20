<template>
  <BContainer>
    <AppTitle info="Trace des demandes d'informations reçues et des réponses faites. On n'y garde pas l'identité du demandeur."
              id="info-demandes">
      Demandes bibliographiques
    </AppTitle>

    <form class="row g-2 mb-3" role="search" @submit.prevent="charger">
      <div class="col-md-5">
        <BFormInput v-model="filtres.q" type="search" placeholder="Chercher dans l'objet, la demande, la réponse"
                    aria-label="Chercher une demande"/>
      </div>
      <div class="col-md-2">
        <BFormSelect v-model="filtres.statut" :options="optionsStatut" aria-label="Statut" @change="charger"/>
      </div>
      <div class="col-md-3">
        <BFormSelect v-model="filtres.id_thematique" :options="optionsThematiques" aria-label="Thématique"
                     @change="charger"/>
      </div>
      <div class="col-md-2 d-flex gap-2">
        <BButton type="submit" variant="outline-primary">Chercher</BButton>
        <BButton variant="primary" :to="{name: 'creer-demande-bibliographique'}">Nouvelle</BButton>
      </div>
    </form>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>
    <p v-else-if="charge && !demandes.length" class="text-muted">Aucune demande.</p>

    <BTable v-if="demandes.length" :items="demandes" :fields="champs" hover small responsive
            class="text-start tbody-clickable" @row-clicked="ouvrir">
      <template #cell(date_reception)="{item}">{{ date(item.date_reception) }}</template>
      <template #cell(canal)="{item}">{{ CANAUX[item.canal] || "" }}</template>
      <template #cell(statut)="{item}">
        <BBadge v-if="item.statut" :variant="couleurStatut(item.statut)">{{ STATUTS[item.statut] }}</BBadge>
      </template>
      <template #cell(benevole)="{item}">{{ item.benevole ? item.benevole.nom : "" }}</template>
      <template #cell(thematiques)="{item}">{{ item.thematiques.map((t) => t.titre).join(", ") }}</template>
    </BTable>
  </BContainer>
</template>

<script>
import {BAlert, BBadge, BButton, BContainer, BFormInput, BFormSelect, BTable} from "bootstrap-vue-next";
import AppTitle from "@/components/visuel/AppTitle.vue";
import {retrieveDemandesBibliographiques, retrieveThematiques} from "@/services/api";
import {CANAUX, date, messageErreur, STATUTS} from "@/components/thematiques/formats";

export default {
  name: "ListeDemandes",
  components: {AppTitle, BAlert, BBadge, BButton, BContainer, BFormInput, BFormSelect, BTable},
  data() {
    return {
      CANAUX,
      STATUTS,
      filtres: {q: "", statut: "", id_thematique: ""},
      demandes: [],
      thematiques: [],
      charge: false,
      erreur: "",
      champs: [
        {key: "date_reception", label: "Reçue le"},
        {key: "objet", label: "Objet"},
        {key: "canal", label: "Canal"},
        {key: "statut", label: "Statut"},
        {key: "benevole", label: "Bénévole"},
        {key: "thematiques", label: "Thématiques"},
      ],
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    optionsStatut() {
      return [{value: "", text: "Tous les statuts"},
        ...Object.entries(STATUTS).map(([value, text]) => ({value, text})),
        {value: "aucun", text: "Sans statut"}];
    },
    optionsThematiques() {
      return [{value: "", text: "Toutes les thématiques"},
        ...this.thematiques.map((t) => ({value: t.id, text: t.titre}))];
    },
  },
  mounted() {
    if (this.$route.query.id_thematique) this.filtres.id_thematique = parseInt(this.$route.query.id_thematique);
    this.charger();
    retrieveThematiques({}, this.token).then((r) => {
      this.thematiques = r.data.thematiques;
    }).catch(() => {});
  },
  methods: {
    date,
    couleurStatut(statut) {
      return {recue: "secondary", en_cours: "warning", repondue: "success"}[statut] || "light";
    },
    charger() {
      this.erreur = "";
      const params = {};
      Object.entries(this.filtres).forEach(([cle, valeur]) => {
        if (valeur !== "" && valeur !== null) params[cle] = typeof valeur === "string" ? valeur.trim() : valeur;
      });
      retrieveDemandesBibliographiques(params, this.token)
        .then((r) => {
          this.demandes = r.data.demandes;
          this.charge = true;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "Impossible de charger les demandes.");
        });
    },
    ouvrir({item}) {
      // BTable envoie {item, index, event}.
      this.$router.push({name: "lire-demande-bibliographique", params: {id: item.id}});
    },
  },
};
</script>

<style scoped>
.tbody-clickable :deep(tbody tr) {
  cursor: pointer;
}
</style>
