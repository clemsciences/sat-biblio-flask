<template>
  <section aria-labelledby="titre-horaires">
    <h3 id="titre-horaires" class="h5">Horaires d'ouverture</h3>
    <p>Mardi de 18h à 21h ; mercredi et samedi de 10h à 13h.</p>
    <p v-if="erreurChargement" class="text-danger">
      Les changements exceptionnels n'ont pas pu être chargés : seuls les horaires habituels sont affichés.
    </p>

    <BRow class="justify-content-center">
      <BCol v-for="mois in calendriers" :key="mois.titre" md="6">
        <table class="table table-bordered calendrier">
          <caption class="caption-top text-center fw-bold py-1">{{ mois.titre }}</caption>
          <thead>
            <tr>
              <th v-for="jour in JOURS" :key="jour" scope="col"><abbr :title="jour">{{ jour.slice(0, 3) }}</abbr></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(semaine, i) in mois.semaines" :key="i">
              <td v-for="(jour, j) in semaine" :key="j" :class="classes(jour)"
                  :aria-current="jour?.date === aujourdhui ? 'date' : null">
                <template v-if="jour">
                  {{ jour.numero }}
                  <!-- <wbr> : dans une case étroite, l'horaire passe sur deux lignes. -->
                  <span v-for="[debut, fin] in horaires(jour)" :key="debut + fin" class="horaire">{{ debut }}-<wbr/>{{ fin }}</span>
                  <span v-if="estFerme(jour)" class="horaire">Fermé</span>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
      </BCol>
    </BRow>

    <div v-if="exceptionsVisibles.length">
      <h4 class="h6">Changements exceptionnels</h4>
      <ul class="list-unstyled exceptions small">
        <li v-for="exception in exceptionsVisibles" :key="(exception.date ? 'o' : 'f') + exception.id" class="mb-1">
          {{ annonce(exception) }}
          <BButton v-if="canManage" size="sm" variant="outline-danger" class="ms-2 py-0" :disabled="occupe"
                   @click="aRetirer = exception; confirmation = true">
            Retirer
          </BButton>
        </li>
      </ul>
    </div>

    <template v-if="canManage">
      <BButton v-if="!formulaire" size="sm" variant="secondary" @click="formulaire = true">
        Annoncer un changement d'horaire
      </BButton>
      <BForm v-else class="formulaire text-start mx-auto" @submit.prevent="annoncer">
        <BFormGroup label="Que voulez-vous annoncer ?" label-for="exception-type" class="mb-2">
          <BFormSelect id="exception-type" v-model="type" :options="TYPES"/>
        </BFormGroup>

        <template v-if="type === 'ouverture'">
          <BFormGroup label="Date" label-for="ouverture-date" class="mb-2">
            <BFormInput id="ouverture-date" v-model="debut" type="date" :min="aujourdhui" required/>
          </BFormGroup>
          <div class="d-flex gap-3">
            <BFormGroup label="Heure de début" label-for="ouverture-debut" class="mb-2 flex-fill">
              <BFormInput id="ouverture-debut" v-model="heureDebut" type="time" required/>
            </BFormGroup>
            <BFormGroup label="Heure de fin" label-for="ouverture-fin" class="mb-2 flex-fill">
              <BFormInput id="ouverture-fin" v-model="heureFin" type="time" required/>
            </BFormGroup>
          </div>
        </template>

        <BFormGroup v-else-if="type === 'annulation'" label="Horaire qui ne sera pas assuré" label-for="annulation-date"
                    class="mb-2">
          <BFormSelect id="annulation-date" v-model="debut" :options="horairesAnnulables" required/>
        </BFormGroup>

        <template v-else>
          <BFormGroup label="Premier jour de fermeture" label-for="fermeture-debut" class="mb-2">
            <BFormInput id="fermeture-debut" v-model="debut" type="date" :min="aujourdhui" required/>
          </BFormGroup>
          <BFormGroup label="Dernier jour de fermeture" label-for="fermeture-fin" class="mb-2">
            <BFormInput id="fermeture-fin" v-model="fin" type="date" :min="debut || aujourdhui" required/>
          </BFormGroup>
          <p class="small text-muted">Les ouvertures exceptionnelles annoncées pendant cette période restent affichées.</p>
        </template>

        <BFormGroup label="Motif (facultatif, visible par tous)" label-for="exception-motif" class="mb-2">
          <BFormInput id="exception-motif" v-model="motif" maxlength="200"/>
        </BFormGroup>
        <BButton type="submit" variant="primary" :disabled="occupe || !complet">Annoncer</BButton>
        <BButton variant="link" @click="formulaire = false">Fermer</BButton>
      </BForm>
      <p v-if="message" :class="echec ? 'text-danger' : 'text-success'" role="status" class="mt-2">{{ message }}</p>
      <BModal v-model="confirmation" title="Retirer l'annonce" cancel-title="Annuler" ok-title="Retirer" @ok="retirer">
        <p v-if="aRetirer">« {{ annonce(aRetirer) }} » ne sera plus affiché.</p>
      </BModal>
    </template>
  </section>
</template>

<script>
import {
  createClosure, createOpening, deleteClosure, deleteOpening, retrieveClosures, retrieveOpenings
} from "@/services/api";
import {annonce, aujourdHui, calendrierDuMois, dateLisible, heureLisible, JOURS} from "@/services/horaires";

const TYPES = [
  {value: "ouverture", text: "Une ouverture en plus"},
  {value: "annulation", text: "Un horaire habituel qui ne sera pas assuré"},
  {value: "fermeture", text: "Une fermeture de plusieurs jours"},
];

export default {
  name: "HorairesOuverture",
  data() {
    return {
      JOURS,
      TYPES,
      aujourdhui: aujourdHui(),
      fermetures: [],
      ouvertures: [],
      erreurChargement: false,
      formulaire: false,
      type: "ouverture",
      debut: "",
      fin: "",
      heureDebut: "",
      heureFin: "",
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
    token() {
      return this.$store.state.connectionInfo.token;
    },
    calendriers() {
      return [0, 1].map((decalage) =>
        calendrierDuMois(this.aujourdhui, decalage, this.fermetures, this.ouvertures));
    },
    joursAffiches() {
      return this.calendriers.flatMap((mois) => mois.semaines.flat()).filter(Boolean);
    },
    // Le gestionnaire voit aussi les annonces plus lointaines, pour pouvoir les retirer.
    exceptionsVisibles() {
      const dernier = this.joursAffiches.at(-1).date;
      const debut = (e) => e.date || e.date_debut;
      return [...this.fermetures, ...this.ouvertures]
        .filter((e) => (e.date || e.date_fin) >= this.aujourdhui && (this.canManage || debut(e) <= dernier))
        .sort((a, b) => debut(a).localeCompare(debut(b)));
    },
    horairesAnnulables() {
      return [{value: "", text: "Choisissez un horaire"}, ...this.joursAffiches
        .filter((jour) => jour.horaire && !jour.fermeture && jour.date >= this.aujourdhui)
        .map((jour) => ({value: jour.date, text: `${dateLisible(jour.date)}, ${jour.horaire}`}))];
    },
    complet() {
      return this.debut && (this.type !== "ouverture" || (this.heureDebut && this.heureFin))
        && (this.type !== "fermeture" || this.fin);
    },
  },
  watch: {
    type() {
      this.debut = this.fin = "";
    },
  },
  mounted() {
    this.charger();
  },
  methods: {
    annonce,
    horaires(jour) {
      const habituel = jour.horaire && !jour.fermeture ? [jour.horaire.split("-")] : [];
      return [...habituel, ...jour.ouvertures.map((o) => [heureLisible(o.heure_debut), heureLisible(o.heure_fin)])];
    },
    estFerme(jour) {
      return jour.horaire && jour.fermeture && !jour.ouvertures.length;
    },
    classes(jour) {
      if (!jour) return "";
      return {
        passe: jour.date < this.aujourdhui,
        aujourdhui: jour.date === this.aujourdhui,
        ouvert: jour.horaire && !jour.fermeture && !jour.ouvertures.length,
        exceptionnel: jour.ouvertures.length > 0,
        ferme: this.estFerme(jour),
      };
    },
    async charger() {
      try {
        const [fermetures, ouvertures] = await Promise.all([retrieveClosures(), retrieveOpenings()]);
        this.fermetures = fermetures.data.fermetures ?? [];
        this.ouvertures = ouvertures.data.ouvertures ?? [];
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
      const {type, motif, debut} = this;
      const envoi = type === "ouverture"
        ? () => createOpening({date: debut, heure_debut: this.heureDebut, heure_fin: this.heureFin, motif}, this.token)
        : () => createClosure({date_debut: debut, date_fin: type === "fermeture" ? this.fin : debut, motif}, this.token);
      if (await this.modifier(envoi)) {
        this.debut = this.fin = this.heureDebut = this.heureFin = this.motif = "";
        this.formulaire = false;
      }
    },
    retirer() {
      const {id, date} = this.aRetirer;
      return this.modifier(() => (date ? deleteOpening : deleteClosure)(id, this.token));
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
  height: 2.6rem;
  font-size: 0.85rem;
}
.calendrier th {
  height: auto;
}
.calendrier abbr {
  text-decoration: none;
}
.horaire {
  display: block;
  font-size: 0.65rem;
  font-weight: bold;
  line-height: 1.1;
}
.calendrier .ouvert {
  background-color: #d1e7dd;
}
.calendrier .exceptionnel {
  background-color: #cfe2ff;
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
