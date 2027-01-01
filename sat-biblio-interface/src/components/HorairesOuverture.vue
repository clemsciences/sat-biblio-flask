<template>
  <section class="my-4" aria-labelledby="titre-horaires">
    <h3 id="titre-horaires">Horaires d'ouverture</h3>
    <p>Mardi de 18h à 21h ; mercredi et samedi de 10h à 13h.</p>
    <p v-if="erreurChargement" class="text-danger">
      Les fermetures exceptionnelles n'ont pas pu être chargées : seuls les horaires habituels sont affichés.
    </p>

    <BRow class="justify-content-center">
      <BCol v-for="mois in calendriers" :key="mois.titre" md="6" lg="5" class="mb-3">
        <table class="table table-bordered calendrier">
          <caption class="caption-top text-center fw-bold">{{ mois.titre }}</caption>
          <thead>
            <tr>
              <th v-for="jour in JOURS" :key="jour" scope="col"><abbr :title="jour">{{ jour.slice(0, 3) }}</abbr></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(semaine, i) in mois.semaines" :key="i">
              <td v-for="(jour, j) in semaine" :key="j" :class="classes(jour)"
                  :aria-current="jour?.date === aujourdhui ? 'date' : null" :title="jour?.fermeture?.motif || null">
                <template v-if="jour">
                  {{ jour.numero }}
                  <span v-if="jour.horaire && jour.fermeture" class="horaire">Fermé</span>
                  <!-- <wbr> : sur un téléphone, l'horaire passe sur deux lignes. -->
                  <span v-else-if="jour.horaire" class="horaire">{{ jour.horaire.split("-")[0] }}-<wbr/>{{ jour.horaire.split("-")[1] }}</span>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
      </BCol>
    </BRow>

    <div v-if="fermeturesVisibles.length">
      <h4 class="h6">Fermetures exceptionnelles</h4>
      <ul class="list-unstyled fermetures">
        <li v-for="fermeture in fermeturesVisibles" :key="fermeture.id">
          Fermé {{ periodeLisible(fermeture) }}<template v-if="fermeture.motif"> : {{ fermeture.motif }}</template>
          <BButton v-if="canManage" size="sm" variant="outline-danger" class="ms-2" :disabled="occupe"
                   @click="aRetirer = fermeture; confirmation = true">
            Retirer
          </BButton>
        </li>
      </ul>
    </div>

    <template v-if="canManage">
      <BButton v-if="!formulaire" size="sm" variant="secondary" @click="formulaire = true">
        Noter une fermeture exceptionnelle
      </BButton>
      <BForm v-else class="formulaire text-start mx-auto" @submit.prevent="annoncer">
        <BFormGroup label="Premier jour de fermeture" label-for="fermeture-debut" class="mb-2">
          <BFormInput id="fermeture-debut" v-model="debut" type="date" :min="aujourdhui" required/>
        </BFormGroup>
        <BFormGroup label="Dernier jour (vide si un seul jour)" label-for="fermeture-fin" class="mb-2">
          <BFormInput id="fermeture-fin" v-model="fin" type="date" :min="debut || aujourdhui"/>
        </BFormGroup>
        <BFormGroup label="Motif (facultatif, visible par tous)" label-for="fermeture-motif" class="mb-2">
          <BFormInput id="fermeture-motif" v-model="motif" maxlength="200"/>
        </BFormGroup>
        <BButton type="submit" variant="primary" :disabled="occupe || !debut">Annoncer la fermeture</BButton>
        <BButton variant="link" @click="formulaire = false">Annuler</BButton>
      </BForm>
      <p v-if="message" :class="echec ? 'text-danger' : 'text-success'" role="status" class="mt-2">{{ message }}</p>
      <BModal v-model="confirmation" title="Retirer la fermeture" cancel-title="Annuler" ok-title="Retirer"
              @ok="retirer">
        <p v-if="aRetirer">
          La bibliothèque sera de nouveau annoncée ouverte aux horaires habituels {{ periodeLisible(aRetirer) }}.
        </p>
      </BModal>
    </template>
  </section>
</template>

<script>
import {createClosure, deleteClosure, retrieveClosures} from "@/services/api";
import {aujourdHui, calendrierDuMois, JOURS, periodeLisible} from "@/services/horaires";

export default {
  name: "HorairesOuverture",
  data() {
    return {
      JOURS,
      aujourdhui: aujourdHui(),
      fermetures: [],
      erreurChargement: false,
      formulaire: false,
      debut: "",
      fin: "",
      motif: "",
      aRetirer: null,
      confirmation: false,
      occupe: false,
      message: "",
      echec: false,
    };
  },
  computed: {
    canManage() {
      return this.$store.getters.canManage;
    },
    calendriers() {
      return [0, 1].map((decalage) => calendrierDuMois(this.aujourdhui, decalage, this.fermetures));
    },
    // Le gestionnaire voit aussi les fermetures plus lointaines, pour pouvoir les retirer.
    fermeturesVisibles() {
      const dernier = this.calendriers[1].semaines.flat().filter(Boolean).at(-1).date;
      return this.fermetures.filter(
        (f) => f.date_fin >= this.aujourdhui && (this.canManage || f.date_debut <= dernier));
    },
  },
  mounted() {
    this.charger();
  },
  methods: {
    periodeLisible,
    classes(jour) {
      if (!jour) return "";
      return {
        passe: jour.date < this.aujourdhui,
        aujourdhui: jour.date === this.aujourdhui,
        ouvert: jour.horaire && !jour.fermeture,
        ferme: jour.horaire && jour.fermeture,
      };
    },
    async charger() {
      try {
        this.fermetures = (await retrieveClosures()).data.fermetures ?? [];
        this.erreurChargement = false;
      } catch {
        this.erreurChargement = true;
      }
    },
    async modifier(action) {
      this.occupe = true;
      this.message = "";
      try {
        this.message = (await action()).data.message;
        this.echec = false;
      } catch (err) {
        this.message = err.response?.data?.message || "Le serveur ne répond pas.";
        this.echec = true;
      }
      await this.charger();
      this.occupe = false;
      return !this.echec;
    },
    async annoncer() {
      const fermeture = {date_debut: this.debut, date_fin: this.fin || this.debut, motif: this.motif};
      if (await this.modifier(() => createClosure(fermeture, this.$store.state.connectionInfo.token))) {
        this.debut = this.fin = this.motif = "";
        this.formulaire = false;
      }
    },
    retirer() {
      return this.modifier(() => deleteClosure(this.aRetirer.id, this.$store.state.connectionInfo.token));
    },
  },
};
</script>

<style scoped>
section > p {
  text-align: center;
}
.calendrier {
  table-layout: fixed;
}
.calendrier th, .calendrier td {
  padding: 0.25rem 0.1rem;
  text-align: center;
  height: 3rem;
}
.calendrier th {
  height: auto;
}
.calendrier abbr {
  text-decoration: none;
}
.horaire {
  display: block;
  font-size: 0.7rem;
  font-weight: bold;
  line-height: 1.1;
}
.calendrier .ouvert {
  background-color: #d1e7dd;
}
.calendrier .ferme {
  background-color: #f8d7da;
}
.calendrier .passe {
  opacity: 0.5;
}
.calendrier .aujourdhui {
  outline: 2px solid #0d6efd;
  outline-offset: -2px;
}
.formulaire {
  max-width: 25rem;
}
</style>
