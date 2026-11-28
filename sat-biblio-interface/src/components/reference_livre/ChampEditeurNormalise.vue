<template>
  <div>
    <BFormInput :model-value="modelValue"
                @update:model-value="onInput"
                :disabled="disabled"
                :list="listId"
                autocomplete="off"
                placeholder="Laissé vide : repris de l'éditeur tel qu'imprimé"/>
    <datalist :id="listId">
      <option v-for="editeur in suggestions" :key="editeur.nom" :value="editeur.nom">
        {{ editeur.n_references }} référence(s)
      </option>
    </datalist>
    <small class="text-muted">
      Même valeur pour toutes les références d'un même éditeur : sert à la recherche et au tri.
      Choisir de préférence un éditeur déjà proposé.
    </small>
  </div>
</template>

<script>
import {searchPublishers} from "@/services/api";

let compteur = 0;

export default {
  name: "ChampEditeurNormalise",
  props: {
    modelValue: {type: String, default: ""},
    disabled: {type: Boolean, default: false},
  },
  emits: ["update:modelValue"],
  data() {
    compteur += 1;
    return {
      listId: `editeurs-normalises-${compteur}`,
      suggestions: [],
      minuteur: null,
    };
  },
  methods: {
    onInput(valeur) {
      this.$emit("update:modelValue", valeur);
      // Petite attente pour ne pas interroger le serveur à chaque frappe.
      clearTimeout(this.minuteur);
      this.minuteur = setTimeout(() => this.chercher(valeur), 250);
    },
    chercher(valeur) {
      if (!valeur || valeur.trim().length < 2) {
        this.suggestions = [];
        return;
      }
      const params = new URLSearchParams({q: valeur.trim(), size: "15", sortBy: "n_references", sortDesc: "true"});
      searchPublishers(params.toString(), this.$store.state.connectionInfo.token)
        .then(response => {
          this.suggestions = response.data.success ? response.data.editeurs : [];
        })
        .catch(() => {
          this.suggestions = [];
        });
    },
  },
  beforeUnmount() {
    clearTimeout(this.minuteur);
  },
};
</script>
