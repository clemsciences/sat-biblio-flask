<template>
  <section class="notes" aria-labelledby="titre-notes">
    <h4 id="titre-notes" class="h6 mt-4">
      Notes <span v-if="notes.length" class="text-muted">({{ notes.length }})</span>
    </h4>
    <p class="small text-muted mb-2">Visibles par tous les utilisateurs connectés.</p>

    <BAlert v-if="erreur" :model-value="true" variant="danger" class="py-2 small">{{ erreur }}</BAlert>

    <ul class="list-unstyled mb-3">
      <li v-for="note in notes" :key="note.id" class="note">
        <div class="small text-muted d-flex flex-wrap gap-2 align-items-baseline">
          <strong class="text-body">{{ note.auteur }}</strong>
          <span>{{ date(note.date_creation) }}</span>
          <span v-if="note.date_derniere_modification" class="fst-italic">
            modifiée le {{ date(note.date_derniere_modification) }}
          </span>
          <span v-if="note.peut_modifier && idEnEdition !== note.id" class="ms-auto">
            <template v-if="idASupprimer === note.id">
              <BButton size="sm" variant="danger" class="py-0 me-2" :disabled="enCours" @click="supprimer(note)">
                Confirmer la suppression
              </BButton>
              <BButton size="sm" variant="link" class="p-0" @click="idASupprimer = null">Annuler</BButton>
            </template>
            <template v-else>
              <BButton size="sm" variant="link" class="p-0 me-2" @click="editer(note)">Modifier</BButton>
              <BButton size="sm" variant="link" class="p-0 text-danger" @click="idASupprimer = note.id">
                Supprimer
              </BButton>
            </template>
          </span>
        </div>
        <form v-if="idEnEdition === note.id" @submit.prevent="enregistrer(note)">
          <BFormTextarea v-model="brouillon" rows="3" max-rows="12" :maxlength="TAILLE_MAX"
                         aria-label="Modifier la note" @keydown.esc="idEnEdition = null"/>
          <div class="mt-1 d-flex gap-2">
            <BButton type="submit" size="sm" variant="primary" :disabled="enCours || !brouillon.trim()">
              Enregistrer
            </BButton>
            <BButton size="sm" variant="outline-secondary" :disabled="enCours" @click="idEnEdition = null">
              Annuler
            </BButton>
          </div>
        </form>
        <p v-else class="texte mb-0">{{ note.texte }}</p>
      </li>
    </ul>

    <form @submit.prevent="ajouter">
      <BFormTextarea ref="nouvelle" v-model="nouvelle" rows="2" max-rows="12" :maxlength="TAILLE_MAX"
                     placeholder="Ajouter une note (précision, correction, renvoi…)" aria-label="Nouvelle note"
                     @keydown.ctrl.enter="ajouter"/>
      <div class="mt-1 d-flex align-items-center gap-2">
        <BButton type="submit" size="sm" variant="primary" :disabled="enCours || !nouvelle.trim()">
          Ajouter la note
        </BButton>
        <span class="small text-muted">Ctrl+Entrée</span>
      </div>
    </form>
  </section>
</template>

<script>
import {
  addNoteFondsPrive, deleteNoteFondsPrive, retrieveNotesFondsPrive, updateNoteFondsPrive
} from "@/services/api";
import {BAlert, BButton, BFormTextarea} from "bootstrap-vue-next";

// Notes des utilisateurs sur un fonds ({fonds: id}) ou sur un élément ({element: id}).
// Émet `compte` avec le nombre de notes à chaque changement, pour l'arbre.
export default {
  name: "NotesFondsPrive",
  components: {BAlert, BButton, BFormTextarea},
  props: {
    cible: {type: Object, required: true},
  },
  emits: ["compte"],
  data() {
    return {
      TAILLE_MAX: 10000,
      notes: [],
      nouvelle: "",
      idEnEdition: null,
      idASupprimer: null,
      brouillon: "",
      enCours: false,
      erreur: "",
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    cle() {
      return JSON.stringify(this.cible);
    },
  },
  watch: {
    cle: {
      handler() {
        this.charger();
      },
      immediate: true,
    },
  },
  methods: {
    date(iso) {
      // Les dates du serveur sont en UTC, sans fuseau.
      return iso ? new Date(`${iso}Z`).toLocaleString("fr-FR", {dateStyle: "short", timeStyle: "short"}) : "";
    },
    message(e, defaut) {
      return e?.response?.data?.message || defaut;
    },
    charger() {
      const cle = this.cle;
      this.notes = [];
      this.nouvelle = "";
      this.idEnEdition = null;
      this.erreur = "";
      retrieveNotesFondsPrive(this.cible, this.token)
        .then((r) => {
          if (cle === this.cle) this.notes = r.data.notes;
        })
        .catch((e) => {
          this.erreur = this.message(e, "Impossible de charger les notes.");
        });
    },
    focus() {
      this.$refs.nouvelle?.$el?.focus?.();
      this.$refs.nouvelle?.$el?.scrollIntoView?.({block: "nearest"});
    },
    ajouter() {
      const texte = this.nouvelle.trim();
      if (!texte || this.enCours) return;
      this.enCours = true;
      this.erreur = "";
      addNoteFondsPrive(this.cible, texte, this.token)
        .then((r) => {
          this.notes.push(r.data.note);
          this.nouvelle = "";
          this.$emit("compte", this.notes.length);
        })
        .catch((e) => {
          this.erreur = this.message(e, "La note n'a pas pu être ajoutée.");
        })
        .finally(() => {
          this.enCours = false;
        });
    },
    editer(note) {
      this.idASupprimer = null;
      this.idEnEdition = note.id;
      this.brouillon = note.texte;
    },
    enregistrer(note) {
      this.enCours = true;
      this.erreur = "";
      updateNoteFondsPrive(note.id, this.brouillon.trim(), this.token)
        .then((r) => {
          Object.assign(note, r.data.note);
          this.idEnEdition = null;
        })
        .catch((e) => {
          this.erreur = this.message(e, "La note n'a pas pu être modifiée.");
        })
        .finally(() => {
          this.enCours = false;
        });
    },
    supprimer(note) {
      this.idASupprimer = null;
      this.enCours = true;
      this.erreur = "";
      deleteNoteFondsPrive(note.id, this.token)
        .then(() => {
          this.notes = this.notes.filter((n) => n.id !== note.id);
          this.$emit("compte", this.notes.length);
        })
        .catch((e) => {
          this.erreur = this.message(e, "La note n'a pas pu être supprimée.");
        })
        .finally(() => {
          this.enCours = false;
        });
    },
  },
};
</script>

<style scoped>
.note {
  border-left: 3px solid var(--bs-border-color, #dee2e6);
  padding: .25rem 0 .25rem .6rem;
  margin-bottom: .6rem;
}
.texte {
  white-space: pre-line;
  text-align: left;
}
</style>
