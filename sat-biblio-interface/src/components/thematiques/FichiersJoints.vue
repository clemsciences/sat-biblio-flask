<template>
  <div class="fichiers-joints">
    <ul v-if="fichiers.length" class="list-unstyled small mb-2">
      <li v-for="f in fichiers" :key="f.id" class="d-flex align-items-center gap-2 py-1">
        <img v-if="apercus[f.id]" :src="apercus[f.id]" :alt="f.nom" class="apercu" @click="ouvrir(f)"/>
        <IBiFileEarmark v-else aria-hidden="true"/>
        <BButton variant="link" size="sm" class="p-0 text-start" @click="ouvrir(f)">{{ f.nom }}</BButton>
        <span class="text-muted">{{ taille(f.taille) }} · {{ f.ajoute_par }}, {{ dateHeure(f.date_ajout) }}</span>
        <template v-if="f.peut_supprimer">
          <template v-if="idASupprimer === f.id">
            <BButton size="sm" variant="danger" class="py-0" :disabled="enCours" @click="supprimer(f)">
              Confirmer
            </BButton>
            <BButton size="sm" variant="link" class="p-0" @click="idASupprimer = null">Annuler</BButton>
          </template>
          <BButton v-else size="sm" variant="link" class="p-0 text-danger" @click="idASupprimer = f.id">
            Supprimer
          </BButton>
        </template>
      </li>
    </ul>
    <div v-if="peutAjouter" class="d-flex align-items-center gap-2 flex-wrap">
      <input ref="choix" type="file" class="form-control form-control-sm w-auto" :accept="EXTENSIONS.join(',')"
             :disabled="enCours" aria-label="Joindre un fichier" @change="envoyer"/>
      <span class="small text-muted">JPG, PNG, PDF, DOC, DOCX, XLS, XLSX ; 3 Mo au plus.</span>
    </div>
    <p v-if="erreur" class="small text-danger mt-1 mb-0">{{ erreur }}</p>
  </div>
</template>

<script>
import {BButton} from "bootstrap-vue-next";
import {deleteFichierJoint, downloadFichierJoint, uploadFichierJoint} from "@/services/api";
import {dateHeure, EXTENSIONS_ACCEPTEES, messageErreur, taille, TAILLE_MAX_FICHIER} from "./formats";

// Fichiers joints à une note de thématique ({note: id}) ou à une demande ({demande: id}).
// Le contenu est chargé avec le jeton, puis affiché (images) ou téléchargé (autres fichiers).
export default {
  name: "FichiersJoints",
  components: {BButton},
  props: {
    cible: {type: Object, required: true},
    fichiers: {type: Array, default: () => []},
    peutAjouter: {type: Boolean, default: true},
  },
  emits: ["update:fichiers"],
  data() {
    return {EXTENSIONS: EXTENSIONS_ACCEPTEES, apercus: {}, idASupprimer: null, enCours: false, erreur: ""};
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
  },
  watch: {
    fichiers: {
      handler() {
        this.chargerApercus();
      },
      immediate: true,
    },
  },
  beforeUnmount() {
    Object.values(this.apercus).forEach((url) => URL.revokeObjectURL(url));
  },
  methods: {
    dateHeure,
    taille,
    chargerApercus() {
      for (const f of this.fichiers) {
        if (f.type_mime.startsWith("image/") && !this.apercus[f.id]) {
          downloadFichierJoint(f.id, this.token)
            .then((r) => {
              this.apercus = {...this.apercus, [f.id]: URL.createObjectURL(r.data)};
            })
            .catch(() => {});
        }
      }
    },
    ouvrir(f) {
      downloadFichierJoint(f.id, this.token)
        .then((r) => {
          const url = URL.createObjectURL(r.data);
          const lien = document.createElement("a");
          lien.href = url;
          if (f.type_mime.startsWith("image/") || f.type_mime === "application/pdf") {
            lien.target = "_blank";
            lien.rel = "noopener";
          } else {
            lien.download = f.nom;
          }
          lien.click();
          setTimeout(() => URL.revokeObjectURL(url), 60_000);
        })
        .catch(async (e) => {
          // La réponse est demandée en blob : le message d'erreur JSON est à relire.
          let message = "";
          try {
            message = JSON.parse(await e.response.data.text()).message;
          } catch {
            message = "";
          }
          this.erreur = message || "Le fichier n'a pas pu être ouvert.";
        });
    },
    envoyer(evenement) {
      const fichier = evenement.target.files[0];
      if (!fichier) return;
      this.erreur = "";
      if (fichier.size > TAILLE_MAX_FICHIER) {
        this.erreur = "Le fichier dépasse 3 Mo.";
        this.$refs.choix.value = "";
        return;
      }
      this.enCours = true;
      uploadFichierJoint(this.cible, fichier, this.token)
        .then((r) => {
          this.$emit("update:fichiers", [...this.fichiers, r.data.fichier]);
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "Le fichier n'a pas pu être envoyé.");
        })
        .finally(() => {
          this.enCours = false;
          if (this.$refs.choix) this.$refs.choix.value = "";
        });
    },
    supprimer(f) {
      this.idASupprimer = null;
      this.enCours = true;
      this.erreur = "";
      deleteFichierJoint(f.id, this.token)
        .then(() => {
          if (this.apercus[f.id]) URL.revokeObjectURL(this.apercus[f.id]);
          this.$emit("update:fichiers", this.fichiers.filter((x) => x.id !== f.id));
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "Le fichier n'a pas pu être supprimé.");
        })
        .finally(() => {
          this.enCours = false;
        });
    },
  },
};
</script>

<style scoped>
.apercu {
  width: 48px;
  height: 48px;
  object-fit: cover;
  border-radius: 4px;
  cursor: pointer;
}
</style>
