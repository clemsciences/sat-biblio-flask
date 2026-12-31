<template>
  <ChampSuggestions :model-value="modelValue"
                    :suggestions="suggestions"
                    size="sm"
                    placeholder="Filtrer en fonction de mots-clefs"
                    aria-label="Filtrer en fonction de mots-clefs"
                    @focus="charger"
                    @update:model-value="$emit('update:modelValue', $event)"
                    @choisir="choisir"/>
</template>

<script>
import ChampSuggestions from "@/components/mots_clefs/ChampSuggestions.vue";
import {chargerMotsClefs, critereExact, suggerer} from "@/services/motsClefs";

export default {
  name: "FiltreMotsClefs",
  components: {ChampSuggestions},
  props: {
    modelValue: {type: String, default: ""},
  },
  emits: ["update:modelValue"],
  data() {
    return {motsClefs: null};
  },
  computed: {
    // Ce qui précède le terme en cours de saisie, et ce terme. Il commence après le guillemet resté ouvert,
    // sinon après le dernier séparateur ou le dernier guillemet.
    saisie() {
      const ouvert = (this.modelValue.match(/"/g) || []).length % 2;
      const [, debut = "", terme] = this.modelValue.match(ouvert ? /^(.*")(.*)$/s : /^(.*[;,"\s])?(.*)$/s);
      return {debut, terme};
    },
    suggestions() {
      return suggerer(this.motsClefs, this.saisie.terme);
    },
  },
  methods: {
    async charger() {
      if (!this.motsClefs) this.motsClefs = await chargerMotsClefs();
    },
    choisir(texte) {
      let {debut} = this.saisie;
      // guillemet ouvert à la main : celui du critère le remplace
      if ((debut.match(/"/g) || []).length % 2) debut = debut.replace(/"(?=[^"]*$)/, "");
      debut = debut.trim();
      this.$emit("update:modelValue", `${debut}${debut ? " " : ""}${critereExact(texte)}`);
    },
  },
};
</script>
