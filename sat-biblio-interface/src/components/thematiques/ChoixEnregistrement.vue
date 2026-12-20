<template>
  <div class="choix-enregistrement">
    <form class="d-flex gap-2" @submit.prevent="chercher">
      <BFormInput v-model="texte" size="sm" placeholder="Titre ou cote (ex. A 12)"
                  aria-label="Chercher un ouvrage par titre ou par cote"/>
      <BButton type="submit" size="sm" variant="outline-primary" :disabled="enCours || !texte.trim()">
        Chercher
      </BButton>
    </form>
    <p v-if="erreur" class="small text-danger mt-1 mb-0">{{ erreur }}</p>
    <p v-else-if="cherche && !resultats.length" class="small text-muted mt-1 mb-0">Aucun ouvrage trouvé.</p>
    <ul v-if="resultats.length" class="list-unstyled small mt-2 mb-0">
      <li v-for="r in resultats" :key="r.id" class="d-flex align-items-baseline gap-2 py-1 border-bottom">
        <span class="text-nowrap fw-semibold">{{ r.cote }}</span>
        <span class="flex-grow-1">{{ r.reference }}<span v-if="r.authors" class="text-muted"> — {{ r.authors }}</span></span>
        <span v-if="exclus.includes(r.id)" class="text-muted text-nowrap">déjà ajouté</span>
        <BButton v-else size="sm" variant="link" class="p-0 text-nowrap" @click="$emit('choisir', r.id)">
          Ajouter
        </BButton>
      </li>
    </ul>
  </div>
</template>

<script>
import {BButton, BFormInput} from "bootstrap-vue-next";
import {retrieveBookRecordsWithReference} from "@/services/api";
import {messageErreur} from "./formats";

// Recherche d'un enregistrement du catalogue par titre ou par cote ; émet `choisir` avec son identifiant.
export default {
  name: "ChoixEnregistrement",
  components: {BButton, BFormInput},
  props: {
    exclus: {type: Array, default: () => []},
  },
  emits: ["choisir"],
  data() {
    return {texte: "", resultats: [], enCours: false, cherche: false, erreur: ""};
  },
  methods: {
    chercher() {
      const texte = this.texte.trim();
      if (!texte) return;
      // « A 12 », « BBH 3 » : une cote ; sinon un titre.
      const estCote = /^[A-Za-z]{1,4}\s+\d+$/.test(texte);
      const params = new URLSearchParams({size: "15", page: "1"});
      params.set(estCote ? "cote" : "titre", estCote ? texte.toUpperCase().replace(/\s+/, " ") : texte);
      this.enCours = true;
      this.erreur = "";
      retrieveBookRecordsWithReference(`?${params.toString()}`)
        .then((r) => {
          this.resultats = r.data.enregistrements || [];
          this.cherche = true;
        })
        .catch((e) => {
          this.erreur = messageErreur(e, "La recherche a échoué.");
        })
        .finally(() => {
          this.enCours = false;
        });
    },
  },
};
</script>
