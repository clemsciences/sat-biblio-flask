<template>
  <BContainer>
    <AppTitle info="Cette page permet de relire la lettre d'information d'un mois, puis de l'envoyer.
L'administrateur choisit qui la reçoit." id="id-lettre-information">
      Lettre d'information
    </AppTitle>

    <BAlert v-if="message" :variant="messageVariant" :model-value="true" class="mb-3">{{ message }}</BAlert>

    <BFormCheckbox switch id="lettre-active" :model-value="active === true"
                   :disabled="active === null || activation" @update:model-value="activer">
      Envoi de la lettre d'information
      <b v-if="active !== null">{{ active ? "activé" : "désactivé" }}</b>
    </BFormCheckbox>
    <p class="small text-muted mb-3">
      Une fois l'envoi activé, la lettre du mois précédent part automatiquement au début du mois, sans mot
      d'introduction. Vous pouvez aussi l'envoyer vous-même ci-dessous : personne ne la reçoit deux fois.
    </p>

    <BCard title="Destinataires" class="mb-3">
      <p class="small text-muted mb-2">
        {{ nombreCoches }} personne(s) cochée(s).
        <template v-if="!isAdmin">Seul l'administrateur peut modifier cette liste.</template>
      </p>
      <BFormInput v-model="filtre" size="sm" class="mb-2" placeholder="Chercher un nom ou une adresse"
                  aria-label="Chercher un destinataire"/>
      <div class="destinataires">
        <div v-for="user in destinatairesFiltres" :key="user.id" class="destinataire">
          <BFormCheckbox :model-value="user.destinataire" :disabled="!isAdmin || enregistrement === user.id"
                         @update:model-value="cocher(user, $event)">
            {{ user.first_name }} {{ user.family_name }}
            <span class="small text-muted">{{ user.email }}</span>
            <span v-if="!user.confirmed" class="small text-danger"> adresse non confirmée : ne recevra rien</span>
            <span v-if="user.date_desinscription" class="small text-danger">
              s'est désinscrit(e) le {{ jour(user.date_desinscription) }}
            </span>
          </BFormCheckbox>
        </div>
      </div>
    </BCard>

    <BCard title="Contenu" class="mb-3">
      <BFormGroup label="Mois" label-for="lettre-mois" class="mb-2">
        <BFormInput id="lettre-mois" type="month" v-model="mois" :max="moisMax" @change="chargerNotes"/>
      </BFormGroup>
      <BFormGroup label="Mot d'introduction (facultatif)" label-for="lettre-introduction" class="mb-2">
        <BFormTextarea id="lettre-introduction" v-model="introduction" rows="3"/>
      </BFormGroup>
      <BFormGroup label="Nouvelles versions de SAT-Biblio" label-for="lettre-versions" class="mb-2">
        <BFormTextarea id="lettre-versions" v-model="versions" rows="8"/>
        <p class="small text-muted mb-0">
          {{ messageNotes }} Ce texte part tel quel : vérifiez qu'il est en français.
        </p>
      </BFormGroup>
      <p class="small text-muted">
        Les nouveaux ouvrages, thématiques et demandes bibliographiques sont ajoutés automatiquement. Les thématiques
        et les demandes ne sont envoyées qu'aux contributeurs et au-delà. Les ouvrages importés en masse n'y figurent pas.
      </p>
      <BButton variant="primary" :disabled="occupe || !mois" @click="voirApercu">Voir l'aperçu</BButton>
    </BCard>

    <BCard v-if="apercu" title="Aperçu" class="mb-3">
      <BFormSelect v-model="version" size="sm" class="mb-2" aria-label="Version de la lettre" :options="[
        {value: 'contributeur', text: 'Lettre des contributeurs et au-delà'},
        {value: 'lecteur', text: 'Lettre des lecteurs'}]"/>
      <p v-if="apercu[`vide_${version}`]" class="text-muted">Rien à annoncer ce mois-ci : cette lettre ne partira pas.</p>
      <iframe v-else sandbox="" title="Aperçu de la lettre" class="apercu" :srcdoc="apercu[`html_${version}`]"/>
      <p class="my-2">
        {{ apercu.a_envoyer }} lettre(s) à envoyer<template v-if="apercu.deja_envoyes">,
        {{ apercu.deja_envoyes }} déjà envoyée(s) pour ce mois</template>.
      </p>
      <p v-if="!active" class="small text-danger mb-2">
        Activez l'envoi, en haut de la page, pour pouvoir envoyer la lettre.
      </p>
      <BButton variant="success" :disabled="occupe || !active || apercu.a_envoyer === 0" @click="confirmation = true">
        Envoyer la lettre
      </BButton>
    </BCard>

    <BModal v-model="confirmation" title="Envoyer la lettre d'information" cancel-title="Annuler" ok-title="Envoyer"
            @ok="envoyer">
      <p v-if="apercu">« {{ apercu.titre }} » va partir par e-mail à {{ apercu.a_envoyer }} personne(s).</p>
    </BModal>
  </BContainer>
</template>

<script>
import axios from "axios";
import AppTitle from "@/components/visuel/AppTitle.vue";
import {
  previewNewsletter, retrieveNewsletterActive, retrieveNewsletterRecipients, sendNewsletter, updateNewsletterActive,
  updateNewsletterRecipient
} from "@/services/api";
import {moisPrecedent, notesDuMois} from "@/services/lettreInformation";

export default {
  name: "LettreInformation",
  components: {AppTitle},
  data() {
    return {
      active: null, // inconnu tant que le serveur n'a pas répondu
      activation: false,
      destinataires: [],
      filtre: "",
      enregistrement: null,
      mois: moisPrecedent(),
      moisMax: moisPrecedent(),
      introduction: "",
      versions: "",
      releases: null,
      messageNotes: "",
      apercu: null,
      version: "contributeur",
      confirmation: false,
      occupe: false,
      message: "",
      messageVariant: "success",
    };
  },
  computed: {
    isAdmin() {
      return this.$store.getters.isAdmin;
    },
    token() {
      return this.$store.state.connectionInfo.token;
    },
    nombreCoches() {
      return this.destinataires.filter((user) => user.destinataire).length;
    },
    destinatairesFiltres() {
      const filtre = this.filtre.trim().toLowerCase();
      return this.destinataires.filter(
        (user) => `${user.first_name} ${user.family_name} ${user.email}`.toLowerCase().includes(filtre));
    },
    contenu() {
      return {mois: this.mois, introduction: this.introduction, versions: this.versions};
    },
  },
  watch: {
    // On n'envoie que ce qui a été relu : toute modification oblige à revoir l'aperçu.
    contenu() {
      this.apercu = null;
    },
  },
  mounted() {
    this.chargerActivation();
    this.chargerDestinataires();
    this.chargerNotes();
  },
  methods: {
    jour(date) {
      return date.split("-").reverse().join("/");
    },
    signaler(message, variant = "success") {
      this.message = message;
      this.messageVariant = variant;
    },
    erreur(err) {
      this.signaler(err.response?.data?.message || "Le serveur ne répond pas.", "danger");
    },
    async chargerActivation() {
      try {
        this.active = (await retrieveNewsletterActive(this.token)).data.active;
      } catch (err) {
        this.erreur(err);
      }
    },
    async activer(active) {
      const avant = this.active;
      this.active = active;
      this.activation = true;
      try {
        this.active = (await updateNewsletterActive(active, this.token)).data.active;
      } catch (err) {
        this.active = avant;
        this.erreur(err);
      } finally {
        this.activation = false;
      }
    },
    async chargerDestinataires() {
      try {
        this.destinataires = (await retrieveNewsletterRecipients(this.token)).data.destinataires;
      } catch (err) {
        this.erreur(err);
      }
    },
    async cocher(user, destinataire) {
      this.enregistrement = user.id;
      const avant = user.destinataire;
      user.destinataire = destinataire;
      try {
        Object.assign(user, (await updateNewsletterRecipient(user.id, destinataire, this.token)).data.destinataire);
        this.apercu = null;
      } catch (err) {
        user.destinataire = avant;
        this.erreur(err);
      } finally {
        this.enregistrement = null;
      }
    },
    async chargerNotes() {
      try {
        this.releases ??= (await axios.get("https://api.github.com/repos/clemsciences/sat-biblio-flask/releases")).data;
        this.versions = notesDuMois(this.releases, this.mois);
        this.messageNotes = this.versions ? "Repris des notes de version." : "Aucune version publiée ce mois-là.";
      } catch {
        this.messageNotes = "Les notes de version n'ont pas pu être chargées depuis GitHub.";
      }
    },
    async voirApercu() {
      this.occupe = true;
      this.message = "";
      const demande = this.contenu;
      try {
        const apercu = (await previewNewsletter(demande, this.token)).data;
        if (demande === this.contenu) this.apercu = apercu;
      } catch (err) {
        this.erreur(err);
      } finally {
        this.occupe = false;
      }
    },
    async envoyer() {
      this.occupe = true;
      try {
        const {data} = await sendNewsletter(this.contenu, this.token);
        this.signaler(data.message, data.success ? "success" : "warning");
      } catch (err) {
        this.erreur(err);
      } finally {
        this.apercu = null;
        this.occupe = false;
      }
    },
  },
};
</script>

<style scoped>
.destinataires {
  max-height: 20rem;
  overflow-y: auto;
}
.apercu {
  width: 100%;
  height: 30rem;
  border: 1px solid #ccc;
  background: white;
}
</style>
