<template>
  <BContainer>
    <AppTitle title="Enregistrement" info=""/>

    <div class="d-flex justify-content-between align-items-start flex-wrap gap-2 mb-3">
      <BoutonFavori v-if="connected" :id-enregistrement="recordId"/>
      <span v-else></span>
      <BDropdown right text="Télécharger le Dublin Core" variant="primary">
        <BDropdownItem @click="downloadDublinCore('json')">JSON</BDropdownItem>
        <BDropdownItem @click="downloadDublinCore('xml')">XML</BDropdownItem>
      </BDropdown>
    </div>

    <BContainer class="mb-3">
      <ReferenceLivrePrettyView :reference="reference"/>
    </BContainer>

    <LiensOuvrage v-if="canContribute" :id-enregistrement="recordId" class="mb-3"/>

    <EnregistrementCompletFormulaire
        :record-with-reference="bookRecordWithReference"
        :reference-id="referenceId"
        :record-id="recordId"
        :disabled="!canModify"
        :save="update"
        :message="message"
        @update:authors="bookRecordWithReference.authors = $event"
        @update:authorsForm="bookRecordWithReference.authorsForm = $event"
        @update:titre="bookRecordWithReference.titre = $event"
        @update:lieu_edition="bookRecordWithReference.lieu_edition = $event"
        @update:editeur="bookRecordWithReference.editeur = $event"
        @update:editeur_normalise="bookRecordWithReference.editeur_normalise = $event"
        @update:publication_annee="bookRecordWithReference.publication_annee = $event"
        @update:nb_page="bookRecordWithReference.nb_page = $event"
        @update:reference_description="bookRecordWithReference.reference_description = $event"
        @update:cote="bookRecordWithReference.cote = $event"
        @update:annee_entree="bookRecordWithReference.annee_entree = $event"
        @update:provenance="bookRecordWithReference.provenance = $event"
        @update:aide_a_la_recherche="bookRecordWithReference.aide_a_la_recherche = $event"
        @update:observations="bookRecordWithReference.observations = $event"
    />

  </BContainer>

</template>

<script>
import AppTitle from "../visuel/AppTitle.vue";
import EnregistrementCompletFormulaire from "./EnregistrementCompletFormulaire.vue";
import {BookRecordWithReference, BookReference} from "@/services/objectManager.js";
import {retrieveBookRecordWithReference, updateBookRecordWithReference} from "@/services/api.js";
import {mapState} from "vuex";
import {canEdit} from "@/services/rights";
import ReferenceLivrePrettyView from "@/components/reference_livre/ReferenceLivrePrettyView.vue";
import BoutonFavori from "@/components/espace_personnel/BoutonFavori.vue";
import LiensOuvrage from "@/components/thematiques/LiensOuvrage.vue";

export default {
  name: "LireEnregistrementComplet",
  components: {ReferenceLivrePrettyView, EnregistrementCompletFormulaire, AppTitle, BoutonFavori, LiensOuvrage},
  data() {
    return {
      bookRecordWithReference: new BookRecordWithReference(),
      message: "",
      recordId: parseInt(this.$route.params.id),
      referenceId: null,
      reference: new BookReference()

    }
  },
  mounted() {
    this.retrieve();
  },
  methods: {
    downloadDublinCore(format) {
      const id = this.recordId;
      const fmt = (format || 'json').toLowerCase();
      const url = `${import.meta.env.VITE_APP_SITE_API_URL}/book-records-with-reference/${id}/dublin-core/?format=${fmt}`;
      window.open(url, '_blank');
    },
    retrieve() {
      retrieveBookRecordWithReference(this.recordId).then(
          (response) => {
            if(response.data.success) {
              const recordWithReference = response.data.record_with_reference;
              this.referenceId = response.data.reference.id;
              this.reference.annee = response.data.reference.annee;
              this.reference.titre = response.data.reference.titre;
              this.reference.ark_name = response.data.reference.ark_name;
              this.reference.description = response.data.reference.description;
              this.reference.nb_page = response.data.reference.nb_page;
              this.reference.editeur = response.data.reference.editeur;
              this.reference.lieu_edition = response.data.reference.lieu_edition;
              this.reference.selectedAuthors = response.data.reference.selectedAuthors;
              this.reference.authorsForm = response.data.reference.authors_form;
              console.log(this.reference);

              this.bookRecordWithReference.authors = recordWithReference.authors;
              this.bookRecordWithReference.selectedAuthors = recordWithReference.authors;
              this.bookRecordWithReference.authorsForm = recordWithReference.authors_form;
              this.bookRecordWithReference.titre = recordWithReference.titre;
              this.bookRecordWithReference.lieu_edition = recordWithReference.lieu_edition;
              this.bookRecordWithReference.editeur = recordWithReference.editeur;
              this.bookRecordWithReference.editeur_normalise = recordWithReference.editeur_normalise || "";
              this.bookRecordWithReference.publication_annee = recordWithReference.publication_annee;
              this.bookRecordWithReference.nb_page = recordWithReference.nb_page;
              this.bookRecordWithReference.valide = recordWithReference.valide;
              this.bookRecordWithReference.reference_description = recordWithReference.reference_description;
              this.bookRecordWithReference.reference_ark_name = recordWithReference.reference_ark_name;

              this.bookRecordWithReference.cote = recordWithReference.cote;
              this.bookRecordWithReference.annee_entree = recordWithReference.annee_entree;
              this.bookRecordWithReference.provenance = recordWithReference.provenance;
              this.bookRecordWithReference.aide_a_la_recherche = recordWithReference.aide_a_la_recherche;
              this.bookRecordWithReference.nb_exemplaire_supp = recordWithReference.nb_exemplaire_supp ?? 0;
              this.bookRecordWithReference.observations = recordWithReference.observations;
              this.bookRecordWithReference.record_ark_name = recordWithReference.record_ark_name;
            }
          }
      );
    },
    update() {
      const data = {
        id: this.recordId,
        id_reference: this.referenceId,
        authors: this.bookRecordWithReference.authors,
        authors_form: this.bookRecordWithReference.authorsForm,
        titre: this.bookRecordWithReference.titre,
        lieu_edition: this.bookRecordWithReference.lieu_edition,
        editeur: this.bookRecordWithReference.editeur,
        editeur_normalise: this.bookRecordWithReference.editeur_normalise,
        publication_annee: this.bookRecordWithReference.publication_annee,
        nb_page: this.bookRecordWithReference.nb_page,
        reference_description: this.bookRecordWithReference.reference_description,
        reference_ark_name: this.bookRecordWithReference.reference_ark_name,
        cote: this.bookRecordWithReference.cote,
        annee_entree: this.bookRecordWithReference.annee_entree,
        provenance: this.bookRecordWithReference.provenance,
        observations: this.bookRecordWithReference.observations,
        aide_a_la_recherche: this.bookRecordWithReference.aide_a_la_recherche,
        record_ark_name: this.bookRecordWithReference.record_ark_name,
        nb_exemplaire_supp: this.bookRecordWithReference.nb_exemplaire_supp ?? 0,

        valide: true,
      };
      updateBookRecordWithReference(this.recordId, data, this.$store.state.connectionInfo.token).then(
          (response) => {
            if(response.data.success) {
              if(response.data.success) {
                  this.message = "Bien mis à jour.";
                } else {
                  this.message = "Echec de la mise à jour .";
                }
            }
          }
      )
    },
  },
  watch: {
    bookRecordWithReference: {
      deep: true,
      handler(newValue) {
        this.reference.selectedAuthors = newValue.authors;
        this.reference.authorsForm = newValue.authorsForm;
        this.reference.titre = newValue.titre;
        this.reference.editeur = newValue.editeur;
        this.reference.lieu_edition = newValue.lieu_edition;
        this.reference.annee = newValue.publication_annee;

      }
    }
  },
  computed: {
      ...mapState(["connected", "connectionInfo"]),
      canManage() {
        return this.$store.getters.canManage;
      },
      canContribute() {
        return this.connected && this.$store.getters.canContribute;
      },
      canModify: function() {
        return this.connected && canEdit(this.connectionInfo.right);
      },

    }
}
</script>

<style scoped>

</style>