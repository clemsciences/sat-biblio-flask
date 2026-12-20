<template>
    <BForm @submit.prevent>
      <BFormGroup label="Prénom">
        <BFormInput type="text"
                      v-model="firstName"
                      :disabled="disabled"
                      ref="first_name"/>
      </BFormGroup>
      <BFormGroup label="Nom">
        <BFormInput type="text"
                      v-model="familyName"
                      :disabled="disabled"
                      ref="family_name"/>
      </BFormGroup>
      <BFormGroup v-if="!disabled" label="Biographie" label-for="auteur-biographie"
                  :description="`Facultative, ${TAILLE_MAX_BIOGRAPHIE} caractères au plus.`">
        <BFormTextarea id="auteur-biographie"
                       v-model="biography"
                       rows="3"
                       max-rows="12"
                       :maxlength="TAILLE_MAX_BIOGRAPHIE"/>
      </BFormGroup>
      <div v-else-if="auteur.biography" class="mb-3">
        <div class="fw-semibold">Biographie</div>
        <p class="biographie mb-0">{{ auteur.biography }}</p>
      </div>
      <BButton type="submit"
                v-if="!disabled"
                :disabled="isIncorrect || disabled"
                ref="submit"
                @click="onSubmit">Enregistrer</BButton>
<!--      <BNFSearchBadge :author="authorString" labelPrefix="- Auteur"/>-->
      <span class="mx-3">{{ message }}</span>
    </BForm>
</template>

<script>
// import BNFSearchBadge from "@/components/badges/BNFSearchBadge";

import {Author} from "@/services/objectManager";

// Même limite que l'API (TAILLE_MAX_BIOGRAPHIE dans author_routes.py).
const TAILLE_MAX_BIOGRAPHIE = 10000;

export default {
  name: "AuteurFormulaire",
  components: {/*BNFSearchBadge*/},
  props: {
    auteur: Author,
    onSubmit: Function,
    message: {
      type: String,
      default: ""
    },
    disabled: {
      type: Boolean,
      default: false
    }

  },
  emits: ["update:first_name", "update:family_name", "update:biography"],
  data: function() {
    return {
      refs: ["first_name", "family_name", "submit"],
      TAILLE_MAX_BIOGRAPHIE,
    }
  },
  computed: {
    firstName: {
      get() {
        return this.auteur.first_name;
      },
      set(value) {
        this.$emit('update:first_name', value);
      }
    },
    familyName: {
      get() {
        return this.auteur.family_name;
      },
      set(value) {
        this.$emit('update:family_name', value);
      }
    },
    biography: {
      get() {
        return this.auteur.biography || "";
      },
      set(value) {
        this.$emit('update:biography', value);
      }
    },
    isIncorrect: function () {
      return this.auteur.first_name.length === 0 || this.auteur.family_name.length === 0;
    }
  },
  methods: {

  }
}
</script>

<style scoped>
.biographie {
  white-space: pre-line;
}
</style>