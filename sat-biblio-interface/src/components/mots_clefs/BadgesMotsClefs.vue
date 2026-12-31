<template>
  <span class="d-inline-flex flex-wrap gap-1">
    <button v-for="terme in termes" :key="terme" type="button"
            class="badge rounded-pill text-bg-secondary border-0 text-wrap text-start"
            :title="`Voir les ouvrages du mot-clef « ${terme} »`"
            @click.stop="$emit('choisir', terme)">{{ terme }}</button>
  </span>
</template>

<script>
import {decouper} from "@/services/motsClefs";

export default {
  name: "BadgesMotsClefs",
  props: {
    texte: {type: String, default: ""},
  },
  emits: ["choisir"],
  computed: {
    termes() {
      return decouper(this.texte);
    },
  },
};
</script>
