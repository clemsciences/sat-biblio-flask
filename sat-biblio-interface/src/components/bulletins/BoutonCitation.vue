<template>
  <span class="d-inline-flex align-items-center gap-2">
    <BButton :size="size" :variant="variant" @click="copier">
      {{ libelle }}
    </BButton>
    <span v-if="copie" class="text-success small">Copié</span>
  </span>
</template>

<script>
/**
 * Copie une citation dans le presse-papier.
 *
 * `navigator.clipboard` n'est disponible qu'en contexte sécurisé (HTTPS ou
 * localhost) : on garde une solution de repli pour que le bouton fonctionne
 * aussi derrière un accès en clair.
 */
export default {
  name: "BoutonCitation",
  props: {
    citation: {type: String, required: true},
    libelle: {type: String, default: "Copier la citation"},
    variant: {type: String, default: "outline-secondary"},
    size: {type: String, default: "sm"},
  },
  emits: ["copiee"],
  data() {
    return {copie: false};
  },
  methods: {
    async copier() {
      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(this.citation);
        } else {
          const zone = document.createElement("textarea");
          zone.value = this.citation;
          zone.setAttribute("readonly", "");
          zone.style.position = "fixed";
          zone.style.opacity = "0";
          document.body.appendChild(zone);
          zone.select();
          document.execCommand("copy");
          document.body.removeChild(zone);
        }
        this.copie = true;
        setTimeout(() => {
          this.copie = false;
        }, 2000);
        this.$emit("copiee", this.citation);
      } catch (raison) {
        console.error(raison);
      }
    },
  },
};
</script>
