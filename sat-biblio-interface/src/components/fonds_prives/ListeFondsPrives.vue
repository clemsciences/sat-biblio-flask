<template>
  <BContainer>
    <AppTitle title="Fonds privés" info="" id="id-liste-fonds-prives"/>
    <div v-if="$store.getters.canManage" class="text-end">
      <BButton size="sm" variant="outline-primary" :to="{name: 'import-fonds-prives'}">Importer des fonds</BButton>
    </div>
    <p>
      Archives données à la Société archéologique de Touraine par des chercheurs.
      Chaque fonds est classé en sous-fonds, dossiers et pièces.
    </p>

    <BRow class="my-2">
      <BCol md="8" lg="6">
        <BFormInput type="search" v-model="recherche" debounce="300"
                    placeholder="Rechercher un fonds (cote, donateur, notice)"
                    aria-label="Rechercher un fonds"/>
      </BCol>
      <BCol md="4" lg="6" class="mt-2 mt-md-0">
        <BFormCheckbox v-model="dansLesElements" switch>
          Chercher aussi dans les dossiers et les pièces
        </BFormCheckbox>
      </BCol>
    </BRow>

    <BAlert v-if="erreur" :model-value="true" variant="danger">{{ erreur }}</BAlert>

    <!-- Fonds -->
    <template v-if="!dansLesElements || recherche.trim().length === 0">
      <BRow class="align-items-center">
        <BCol cols="auto">
          <BPagination v-model="page" :total-rows="total" :per-page="taille" aria-controls="table-fonds"/>
        </BCol>
        <BCol cols="auto" class="text-muted small">{{ total }} fonds</BCol>
      </BRow>
      <BTable id="table-fonds" striped bordered hover responsive stacked="md"
              class="tbody-clickable"
              :items="fonds" :fields="champsFondsAffiches" :busy="chargement"
              primary-key="id" @row-clicked="ouvrirFonds">
        <template #cell(code)="data">
          <RouterLink :to="{name: 'lire-fonds-prive', params: {id: data.item.id}}" class="text-nowrap">
            {{ data.item.code }}
          </RouterLink>
        </template>
        <template #table-caption>Cliquez sur un fonds pour parcourir son classement.</template>
      </BTable>
    </template>

    <!-- Éléments (recherche dans tous les fonds) -->
    <template v-else>
      <BRow class="align-items-center">
        <BCol cols="auto">
          <BPagination v-model="pageElements" :total-rows="totalElements" :per-page="taille"
                       aria-controls="table-elements"/>
        </BCol>
        <BCol cols="auto" class="text-muted small">{{ totalElements }} éléments</BCol>
      </BRow>
      <BTable id="table-elements" striped bordered hover responsive stacked="md"
              class="tbody-clickable"
              :items="elements" :fields="champsElements" :busy="chargement"
              primary-key="id" @row-clicked="ouvrirElement">
        <template #cell(intitule)="data">
          <RouterLink :to="lienElement(data.item)">{{ libelle(data.item) }}</RouterLink>
        </template>
      </BTable>
    </template>
  </BContainer>
</template>

<script>
import AppTitle from "@/components/visuel/AppTitle.vue";
import {retrieveFondsPrives, searchElementsFondsPrive} from "@/services/api";
import {libelleElement} from "@/components/fonds_prives/libelles";
import {
  BAlert, BButton, BCol, BContainer, BFormCheckbox, BFormInput, BPagination, BRow, BTable
} from "bootstrap-vue-next";

export default {
  name: "ListeFondsPrives",
  components: {AppTitle, BAlert, BButton, BCol, BContainer, BFormCheckbox, BFormInput, BPagination, BRow, BTable},
  data() {
    return {
      recherche: this.$route.query.q || "",
      dansLesElements: this.$route.query.elements === "1",
      page: 1,
      pageElements: 1,
      taille: 50,
      fonds: [],
      total: 0,
      elements: [],
      totalElements: 0,
      chargement: false,
      erreur: "",
      champsFonds: [
        {key: "code", label: "Cote"},
        {key: "donateur", label: "Donateur"},
        {key: "date_entree", label: "Entrée"},
        {key: "n_elements", label: "Éléments", class: "text-end"},
      ],
      champsElements: [
        {key: "cote", label: "Cote", tdClass: "text-nowrap"},
        {key: "niveau_libelle", label: "Niveau"},
        {key: "intitule", label: "Intitulé"},
      ],
    };
  },
  computed: {
    // La date d'entrée n'est pas toujours renseignée : sans aucune date, la colonne est masquée.
    champsFondsAffiches() {
      return this.fonds.some((f) => f.date_entree)
        ? this.champsFonds
        : this.champsFonds.filter((c) => c.key !== "date_entree");
    },
    token() {
      return this.$store.state.connectionInfo.token;
    },
  },
  watch: {
    recherche() {
      this.page = 1;
      this.pageElements = 1;
      this.majUrl();
      this.charger();
    },
    dansLesElements() {
      this.majUrl();
      this.charger();
    },
    page() {
      this.charger();
    },
    pageElements() {
      this.charger();
    },
  },
  mounted() {
    this.charger();
  },
  methods: {
    libelle: libelleElement,
    majUrl() {
      const query = {};
      if (this.recherche.trim()) query.q = this.recherche.trim();
      if (this.dansLesElements) query.elements = "1";
      this.$router.replace({query});
    },
    charger() {
      const q = this.recherche.trim();
      this.chargement = true;
      this.erreur = "";
      const requete = this.dansLesElements && q
        ? searchElementsFondsPrive({q, page: this.pageElements, size: this.taille}, this.token)
            .then((r) => {
              this.elements = r.data.elements;
              this.totalElements = r.data.total;
            })
        : retrieveFondsPrives({q, page: this.page, size: this.taille}, this.token)
            .then((r) => {
              this.fonds = r.data.fonds;
              this.total = r.data.total;
            });
      requete
        .catch(() => {
          this.erreur = "Impossible de charger les fonds privés.";
        })
        .finally(() => {
          this.chargement = false;
        });
    },
    ouvrirFonds(item) {
      this.$router.push({name: "lire-fonds-prive", params: {id: item.id}});
    },
    lienElement(item) {
      return {name: "lire-fonds-prive", params: {id: item.id_fonds}, query: {element: item.id}};
    },
    ouvrirElement(item) {
      this.$router.push(this.lienElement(item));
    },
  },
};
</script>
