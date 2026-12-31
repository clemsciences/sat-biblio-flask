<template>
  <!-- Une liste à nous plutôt qu'un <datalist> : le navigateur y filtrerait en tenant compte des accents. -->
  <div class="position-relative">
    <BFormInput :model-value="modelValue"
                :size="size"
                :placeholder="placeholder"
                :aria-label="ariaLabel"
                autocomplete="off"
                role="combobox"
                aria-autocomplete="list"
                :aria-expanded="visible"
                :aria-controls="listId"
                :aria-activedescendant="visible && actif >= 0 ? `${listId}-${actif}` : undefined"
                @update:model-value="onInput"
                @focus="$emit('focus')"
                @blur="onBlur"
                @keydown="onKeydown"/>
    <ul v-show="visible" :id="listId" role="listbox" class="list-group position-absolute w-100 shadow suggestions">
      <li v-for="(mot, i) in suggestions" :id="`${listId}-${i}`" :key="mot.text" role="option"
          :aria-selected="i === actif"
          class="list-group-item list-group-item-action d-flex justify-content-between py-1"
          :class="{active: i === actif}"
          @mousedown.prevent="choisir(mot)">
        <span>{{ mot.text }}</span>
        <small>{{ mot.count }}</small>
      </li>
    </ul>
  </div>
</template>

<script>
import {BFormInput} from "bootstrap-vue-next";

let compteur = 0;

export default {
  name: "ChampSuggestions",
  components: {BFormInput},
  props: {
    modelValue: {type: String, default: ""},
    suggestions: {type: Array, default: () => []},
    placeholder: {type: String, default: ""},
    ariaLabel: {type: String, default: undefined},
    size: {type: String, default: undefined},
  },
  // valider : Entrée sans suggestion choisie, ou sortie du champ
  emits: ["update:modelValue", "choisir", "valider", "focus"],
  data() {
    compteur += 1;
    return {listId: `suggestions-mots-clefs-${compteur}`, ouvert: false, actif: -1};
  },
  computed: {
    visible() {
      return this.ouvert && this.suggestions.length > 0;
    },
  },
  methods: {
    onInput(valeur) {
      this.ouvert = true;
      this.actif = -1;
      this.$emit("update:modelValue", String(valeur ?? ""));
    },
    choisir(mot) {
      this.fermer();
      this.$emit("choisir", mot.text);
    },
    fermer() {
      this.ouvert = false;
      this.actif = -1;
    },
    onBlur() {
      this.fermer();
      this.$emit("valider");
    },
    onKeydown(e) {
      const n = this.suggestions.length;
      if ((e.key === "ArrowDown" || e.key === "ArrowUp") && n > 0) {
        e.preventDefault();
        this.ouvert = true;
        // de -1 (aucune suggestion) à n - 1, en boucle
        this.actif = (this.actif + 1 + (e.key === "ArrowDown" ? 1 : n) + n + 1) % (n + 1) - 1;
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (this.visible && this.actif >= 0) {
          this.choisir(this.suggestions[this.actif]);
        } else {
          this.fermer();
          this.$emit("valider");
        }
      } else if (e.key === "Escape") {
        this.fermer();
      }
    },
  },
};
</script>

<style scoped>
.suggestions {
  z-index: 1050;
  max-height: 20rem;
  overflow-y: auto;
  cursor: pointer;
}
</style>
