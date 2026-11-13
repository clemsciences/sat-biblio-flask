<template>
  <BContainer>
    <div v-if="chargement" class="text-center my-5">
      <BSpinner label="Chargement..."/>
    </div>

    <BAlert :model-value="erreur !== ''" variant="danger">{{ erreur }}</BAlert>

    <template v-if="!chargement && page">
      <AppTitle :info="`Page ${page.numero_page || page.ordre_ocr} du fascicule, texte océrisé par Gallica puis corrigé.`"
                id="id-page-bulletin">
        {{ page.titre_fascicule }}
      </AppTitle>

      <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
        <div class="d-flex align-items-center gap-2">
          <BButton size="sm" variant="outline-secondary" :disabled="!page.precedente"
                   @click="allerA(page.precedente)">← Page précédente</BButton>
          <span class="text-muted small">
            p. {{ page.numero_page || "?" }}
            <span v-if="page.numero_page_estime" :title="titreNumeroEstime">(numéro déduit)</span>
            — vue {{ page.ordre_ocr }} / {{ page.nb_pages_fascicule }}
          </span>
          <BButton size="sm" variant="outline-secondary" :disabled="!page.suivante"
                   @click="allerA(page.suivante)">Page suivante →</BButton>
        </div>
        <div class="d-flex align-items-center gap-2">
          <a :href="page.liens.vue || page.liens.document" target="_blank" rel="noopener"
             class="btn btn-sm btn-outline-primary">
            Vérifier sur Gallica
          </a>
          <BoutonCitation :citation="page.citation"/>
        </div>
      </div>

      <BAlert :model-value="!page.liens.vue_exacte" variant="light" class="small py-2">
        La vue exacte de cette page sur Gallica n'a pas pu être déterminée : le lien
        ouvre le fascicule, où la page {{ page.numero_page || page.ordre_ocr }} est à
        atteindre par la pagination.
      </BAlert>

      <BCard class="mb-3">
        <BCardBody>
          <div class="d-flex flex-wrap gap-3 mb-2 align-items-center">
            <BFormCheckbox v-model="surlignerEntites">Surligner les entités repérées</BFormCheckbox>
            <span class="text-muted small">
              Sélectionnez un passage pour en obtenir une citation prête à l'emploi.
            </span>
          </div>
          <p ref="texte" class="texte-page" @mouseup="lireSelection" @keyup="lireSelection"
             v-html="texteAffiche"></p>
        </BCardBody>
      </BCard>

      <BCard v-if="selection" class="mb-3 border-primary">
        <BCardHeader class="fw-bold bg-primary-subtle">Citer la sélection</BCardHeader>
        <BCardBody>
          <p class="fst-italic">{{ citationSelection }}</p>
          <BoutonCitation :citation="citationSelection" libelle="Copier la citation de l'extrait"
                          variant="primary"/>
        </BCardBody>
      </BCard>

      <BCard class="mb-4">
        <BCardHeader class="fw-bold bg-primary-subtle">Repères de cette page</BCardHeader>
        <BCardBody>
          <div v-for="groupe in groupes" :key="groupe.titre" class="mb-2">
            <span class="fw-bold me-2">{{ groupe.titre }} :</span>
            <span v-if="!groupe.valeurs.length" class="text-muted fst-italic">rien de repéré</span>
            <router-link v-for="valeur in groupe.valeurs" :key="valeur"
                         :to="{name: 'bulletins-recherche', query: {[groupe.filtre]: valeur}}"
                         class="badge me-1 mb-1" :class="groupe.classe">
              {{ groupe.libelle ? groupe.libelle(valeur) : valeur }}
            </router-link>
          </div>
        </BCardBody>
      </BCard>
    </template>
  </BContainer>
</template>

<script>
import AppTitle from "@/components/visuel/AppTitle.vue";
import BoutonCitation from "@/components/bulletins/BoutonCitation.vue";
import {getPageBulletin} from "@/services/api.js";
import {citerExtrait, echapperHtml, libelleSiecle} from "@/services/bulletins.js";

export default {
  name: "PageBulletin",
  components: {AppTitle, BoutonCitation},
  data() {
    return {
      page: null,
      selection: "",
      surlignerEntites: false,
      chargement: false,
      erreur: "",
      titreNumeroEstime: "Ce numéro n'a pas été lu sur la page : il est déduit de la"
        + " pagination des pages voisines.",
    };
  },
  computed: {
    citationSelection() {
      return citerExtrait(this.selection, this.page?.citation || "");
    },
    groupes() {
      if (!this.page) {
        return [];
      }
      return [
        {titre: "Lieux", valeurs: this.page.lieux, filtre: "lieu", classe: "text-bg-success"},
        {titre: "Personnes", valeurs: this.page.personnes, filtre: "personne", classe: "text-bg-info"},
        {titre: "Sujets", valeurs: this.page.sujets, filtre: "sujet", classe: "text-bg-warning"},
        {
          titre: "Siècles", valeurs: this.page.siecles.map(String), filtre: "siecle",
          classe: "text-bg-secondary", libelle: libelleSiecle,
        },
      ];
    },
    texteAffiche() {
      if (!this.page) {
        return "";
      }
      // Le texte océrisé n'est jamais du HTML de confiance : il est échappé, puis
      // seules les balises <mark> que nous ajoutons y sont réintroduites.
      const texte = echapperHtml(this.page.texte);
      if (!this.surlignerEntites) {
        return texte;
      }
      const entites = [...this.page.lieux, ...this.page.personnes, ...this.page.sujets]
        .map((entite) => entite.split(" (")[0].trim())
        .filter((entite) => entite.length > 3)
        .sort((a, b) => b.length - a.length);
      let surligne = texte;
      for (const entite of entites) {
        const motif = new RegExp(`(?<![\\w>])(${this.echapperRegex(echapperHtml(entite))})(?![\\w<])`, "gi");
        surligne = surligne.replace(motif, "<mark>$1</mark>");
      }
      return surligne;
    },
  },
  watch: {
    "$route.params": {
      handler() {
        this.charger();
      },
      immediate: true,
    },
  },
  methods: {
    echapperRegex(valeur) {
      return valeur.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    },
    charger() {
      const {ark, ordre} = this.$route.params;
      this.chargement = true;
      this.erreur = "";
      this.selection = "";
      getPageBulletin(ark, ordre, this.$store.state.connectionInfo.token).then((reponse) => {
        this.page = reponse.data.page;
      }).catch((raison) => {
        console.error(raison);
        this.erreur = raison.response?.data?.message || "Cette page n'a pas pu être chargée.";
      }).finally(() => {
        this.chargement = false;
      });
    },
    allerA(ordre) {
      this.$router.push({
        name: "bulletins-page",
        params: {ark: this.$route.params.ark, ordre},
      });
    },
    lireSelection() {
      const selection = window.getSelection();
      if (!selection || selection.isCollapsed || !this.$refs.texte) {
        this.selection = "";
        return;
      }
      // On n'accepte que les sélections faites dans le texte de la page.
      if (!this.$refs.texte.contains(selection.anchorNode)) {
        return;
      }
      this.selection = selection.toString().trim();
    },
  },
};
</script>

<style scoped>
.texte-page {
  line-height: 1.8;
  text-align: justify;
  white-space: pre-wrap;
}

.texte-page :deep(mark) {
  padding: 0 0.1em;
}
</style>
