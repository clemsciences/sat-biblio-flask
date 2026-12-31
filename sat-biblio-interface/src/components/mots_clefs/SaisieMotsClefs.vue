<template>
  <div>
    <BadgesMotsClefs v-if="disabled" :texte="modelValue || ''" @choisir="$router.push(routeCatalogue($event))"/>
    <template v-else>
      <div v-if="termes.length" class="d-flex flex-wrap gap-1 mb-2">
        <span v-for="terme in termes" :key="terme"
              class="badge rounded-pill d-inline-flex align-items-center gap-1 text-wrap text-start"
              :class="estNouveau(terme) ? 'text-bg-warning' : 'text-bg-secondary'">
          {{ terme }}<template v-if="estNouveau(terme)"> (nouveau)</template>
          <button type="button" class="retirer" :aria-label="`Retirer ${terme}`" @click="retirer(terme)">×</button>
        </span>
      </div>
      <ChampSuggestions v-model="saisie"
                        :suggestions="suggestions"
                        placeholder="Ajouter un mot-clef"
                        aria-label="Ajouter un mot-clef"
                        @focus="charger"
                        @choisir="ajouter([$event])"
                        @valider="ajouter(decouper(saisie))"/>
      <small class="text-muted">
        Choisir de préférence un mot-clef proposé. Pour en ajouter un nouveau, le taper puis appuyer sur Entrée ou Espace ;
        les mots composés s'écrivent avec des tirets (vie-quotidienne).
      </small>
    </template>
  </div>
</template>

<script>
import BadgesMotsClefs from "@/components/mots_clefs/BadgesMotsClefs.vue";
import ChampSuggestions from "@/components/mots_clefs/ChampSuggestions.vue";
import {
  chargerMotsClefs, decouper, estConnu, joindre, routeCatalogue, suggerer
} from "@/services/motsClefs";

export default {
  name: "SaisieMotsClefs",
  components: {BadgesMotsClefs, ChampSuggestions},
  props: {
    modelValue: {type: String, default: ""},
    disabled: {type: Boolean, default: false},
  },
  emits: ["update:modelValue"],
  data() {
    return {saisie: "", motsClefs: null};
  },
  computed: {
    termes() {
      return decouper(this.modelValue);
    },
    suggestions() {
      return suggerer(this.motsClefs, this.saisie, {exclus: this.termes});
    },
  },
  watch: {
    // Une espace, une virgule ou un point-virgule termine le mot-clef.
    saisie(valeur) {
      if (/[;,\s]/.test(valeur)) this.ajouter(decouper(valeur));
    },
  },
  methods: {
    decouper,
    routeCatalogue,
    async charger() {
      if (!this.motsClefs) this.motsClefs = await chargerMotsClefs();
    },
    estNouveau(terme) {
      return this.motsClefs !== null && !estConnu(this.motsClefs, terme);
    },
    ajouter(nouveaux) {
      const termes = [...new Set([...this.termes, ...nouveaux])];
      this.saisie = "";
      if (termes.length > this.termes.length) this.$emit("update:modelValue", joindre(termes));
    },
    retirer(terme) {
      this.$emit("update:modelValue", joindre(this.termes.filter((t) => t !== terme)));
    },
  },
};
</script>

<style scoped>
.retirer {
  border: 0;
  padding: 0 0.15rem;
  background: none;
  color: inherit;
  line-height: 1;
}
</style>
