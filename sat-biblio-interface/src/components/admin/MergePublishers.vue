<template>
  <BContainer>
    <AppTitle info="Cette page permet de regrouper sous un même éditeur normalisé les différentes graphies d'un éditeur.
L'éditeur tel qu'imprimé dans chaque livre n'est jamais modifié : il sert toujours à citer l'ouvrage."
              id="id-merge-publishers">
      Fusionner des éditeurs
    </AppTitle>

    <BAlert v-if="message" :variant="messageVariant" :model-value="true" class="mb-3" dismissible
            @dismissed="message = ''">
      {{ message }}
    </BAlert>

    <BRow>
      <BCol lg="7">
        <BCard title="Doublons probables" class="mb-3">
          <p class="small text-muted mb-2">
            Éditeurs normalisés qui ne diffèrent que par la graphie, ou dont l'un contient tous les mots de l'autre.
            Cochez ceux qui désignent le même éditeur.
          </p>
          <BFormInput v-model="filtreDoublons" size="sm" class="mb-2"
                      placeholder="Restreindre aux groupes contenant…" debounce="400"/>
          <p v-if="chargementDoublons"><BSpinner small/> Recherche des doublons…</p>
          <p v-else-if="groupes.length === 0" class="text-muted">Aucun doublon probable.</p>
          <BListGroup v-else class="mb-2">
            <BListGroupItem v-for="groupe in groupes" :key="groupe.editeurs.map(e => e.nom).join('|')">
              <BBadge :variant="groupe.raison === 'graphie' ? 'warning' : 'secondary'" class="mb-1">
                {{ groupe.raison === 'graphie' ? 'Même graphie' : 'Mots en commun' }}
              </BBadge>
              <div v-for="editeur in groupe.editeurs" :key="editeur.nom" class="d-flex align-items-center">
                <BFormCheckbox :model-value="estSelectionne(editeur.nom)"
                               @update:model-value="basculer(editeur, $event)">
                  {{ editeur.nom }}
                </BFormCheckbox>
                <span class="ms-2 small text-muted">({{ editeur.n_references }})</span>
              </div>
            </BListGroupItem>
          </BListGroup>
          <BPagination v-if="totalGroupes > taillePage" v-model="pageDoublons" :total-rows="totalGroupes"
                       :per-page="taillePage" size="sm"/>
        </BCard>

        <BCard title="Rechercher un éditeur" class="mb-3">
          <BFormInput v-model="recherche" placeholder="Nom de l'éditeur" debounce="300" class="mb-2"/>
          <BTable v-if="resultats.length" small hover :items="resultats" :fields="champsResultats">
            <template #cell(actions)="data">
              <BButton size="sm" variant="outline-primary" :disabled="estSelectionne(data.item.nom)"
                       @click="basculer(data.item, true)">Ajouter</BButton>
            </template>
          </BTable>
        </BCard>
      </BCol>

      <BCol lg="5">
        <BCard title="Fusion" class="mb-3">
          <p v-if="selection.length === 0" class="text-muted">
            Sélectionnez au moins deux éditeurs (ou un seul pour le renommer).
          </p>
          <template v-else>
            <p class="small mb-1">Éditeur normalisé à <strong>garder</strong> :</p>
            <BFormRadioGroup v-model="garder" stacked>
              <div v-for="editeur in selection" :key="editeur.nom" class="d-flex align-items-start mb-1">
                <BFormRadio :value="editeur.nom">{{ editeur.nom }}
                  <span class="small text-muted">({{ editeur.n_references }})</span>
                </BFormRadio>
                <BButton size="sm" variant="link" class="py-0" @click="voirReferences(editeur.nom)">voir</BButton>
                <BButton size="sm" variant="link" class="py-0 text-danger" @click="basculer(editeur, false)">retirer</BButton>
              </div>
              <BFormRadio :value="AUTRE">Une autre graphie :</BFormRadio>
            </BFormRadioGroup>
            <BFormInput v-if="garder === AUTRE" v-model="autreGraphie" class="mt-1"
                        placeholder="Nouvel éditeur normalisé"/>

            <p class="small mt-3 mb-2">
              {{ nombreReferencesModifiees }} référence(s) passeront à
              « <strong>{{ nomGarde || '…' }}</strong> ».
            </p>
            <BButton variant="danger" :disabled="!fusionPossible || fusionEnCours" @click="confirmation = true">
              <BSpinner small v-if="fusionEnCours"/>
              Fusionner
            </BButton>
            <BButton variant="link" @click="viderSelection">Tout désélectionner</BButton>
          </template>
        </BCard>

        <BCard v-if="apercu.nom" :title="`Références de « ${apercu.nom} »`" class="mb-3">
          <p class="small mb-1">Graphies imprimées :</p>
          <ul class="small">
            <li v-for="g in apercu.graphies" :key="g.editeur">{{ g.editeur }} ({{ g.n_references }})</li>
          </ul>
          <ul class="small">
            <li v-for="ref in apercu.references" :key="ref.id">
              <a href="#" @click.prevent="voirReference(ref.id)">{{ ref.titre }}</a>
              <span class="text-muted"> – {{ ref.lieu_edition }}, {{ ref.annee }}</span>
            </li>
          </ul>
          <p v-if="apercu.total > apercu.references.length" class="small text-muted">
            … et {{ apercu.total - apercu.references.length }} autre(s).
          </p>
        </BCard>
      </BCol>
    </BRow>

    <BModal v-model="confirmation" title="Confirmer la fusion" ok-title="Fusionner" ok-variant="danger"
            cancel-title="Annuler" @ok="fusionner">
      <p>Les références de ces éditeurs normalisés :</p>
      <ul>
        <li v-for="nom in aFusionner" :key="nom">{{ nom }}</li>
      </ul>
      <p>auront pour éditeur normalisé « <strong>{{ nomGarde }}</strong> ».</p>
      <p class="small text-muted">
        L'éditeur tel qu'imprimé de chaque livre n'est pas modifié. La fusion est inscrite dans le journal des événements.
      </p>
    </BModal>
  </BContainer>
</template>

<script>
import AppTitle from "@/components/visuel/AppTitle.vue";
import {getPublisherDuplicates, getPublisherReferences, mergePublishers, searchPublishers} from "@/services/api";
import {
  BAlert, BBadge, BButton, BCard, BCol, BContainer, BFormCheckbox, BFormInput, BFormRadio, BFormRadioGroup,
  BListGroup, BListGroupItem, BModal, BPagination, BRow, BSpinner, BTable
} from "bootstrap-vue-next";

const AUTRE = "__autre__";

export default {
  name: "MergePublishers",
  components: {
    AppTitle, BAlert, BBadge, BButton, BCard, BCol, BContainer, BFormCheckbox, BFormInput, BFormRadio,
    BFormRadioGroup, BListGroup, BListGroupItem, BModal, BPagination, BRow, BSpinner, BTable
  },
  data() {
    return {
      AUTRE,
      groupes: [],
      totalGroupes: 0,
      pageDoublons: 1,
      taillePage: 10,
      filtreDoublons: "",
      chargementDoublons: false,
      recherche: "",
      resultats: [],
      champsResultats: [
        {key: "nom", label: "Éditeur normalisé"},
        {key: "n_references", label: "Références"},
        {key: "n_graphies", label: "Graphies imprimées"},
        {key: "actions", label: ""},
      ],
      selection: [],
      garder: null,
      autreGraphie: "",
      apercu: {nom: "", total: 0, graphies: [], references: []},
      confirmation: false,
      fusionEnCours: false,
      message: "",
      messageVariant: "success",
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    nomGarde() {
      return (this.garder === AUTRE ? this.autreGraphie : this.garder || "").trim();
    },
    aFusionner() {
      return this.selection.map(e => e.nom).filter(nom => nom !== this.nomGarde);
    },
    nombreReferencesModifiees() {
      return this.selection.filter(e => e.nom !== this.nomGarde).reduce((s, e) => s + e.n_references, 0);
    },
    fusionPossible() {
      return this.nomGarde.length > 0 && this.aFusionner.length > 0;
    },
  },
  watch: {
    pageDoublons() {
      this.chargerDoublons();
    },
    filtreDoublons() {
      this.pageDoublons = 1;
      this.chargerDoublons();
    },
    recherche(valeur) {
      this.chercher(valeur);
    },
  },
  mounted() {
    this.chargerDoublons();
  },
  methods: {
    afficher(message, variant) {
      this.message = message;
      this.messageVariant = variant;
    },
    chargerDoublons() {
      this.chargementDoublons = true;
      const params = new URLSearchParams({page: this.pageDoublons, size: this.taillePage, q: this.filtreDoublons});
      getPublisherDuplicates(params.toString(), this.token)
        .then(response => {
          this.groupes = response.data.groupes;
          this.totalGroupes = response.data.total;
        })
        .catch(() => this.afficher("Impossible de charger les doublons probables.", "danger"))
        .finally(() => {
          this.chargementDoublons = false;
        });
    },
    chercher(valeur) {
      if (!valeur || valeur.trim().length < 2) {
        this.resultats = [];
        return;
      }
      const params = new URLSearchParams({q: valeur.trim(), size: "30", sortBy: "n_references", sortDesc: "true"});
      searchPublishers(params.toString(), this.token)
        .then(response => {
          this.resultats = response.data.editeurs;
        })
        .catch(() => this.afficher("La recherche a échoué.", "danger"));
    },
    estSelectionne(nom) {
      return this.selection.some(e => e.nom === nom);
    },
    basculer(editeur, coche) {
      if (coche && !this.estSelectionne(editeur.nom)) {
        this.selection.push({nom: editeur.nom, n_references: editeur.n_references});
        if (!this.garder) {
          this.garder = editeur.nom;
        }
      } else if (!coche) {
        this.selection = this.selection.filter(e => e.nom !== editeur.nom);
        if (this.garder === editeur.nom) {
          this.garder = this.selection.length ? this.selection[0].nom : null;
        }
      }
    },
    viderSelection() {
      this.selection = [];
      this.garder = null;
      this.autreGraphie = "";
    },
    voirReferences(nom) {
      getPublisherReferences(nom, this.token)
        .then(response => {
          this.apercu = {nom, total: response.data.total, graphies: response.data.graphies,
            references: response.data.references.slice(0, 30)};
        })
        .catch(() => this.afficher("Impossible de charger les références.", "danger"));
    },
    voirReference(id) {
      window.open(this.$router.resolve({path: `/reference-livre/lire/${id}`}).href, "_blank");
    },
    fusionner() {
      this.fusionEnCours = true;
      mergePublishers(this.nomGarde, this.aFusionner, this.token)
        .then(response => {
          this.afficher(response.data.message, "success");
          this.viderSelection();
          this.apercu = {nom: "", total: 0, graphies: [], references: []};
          this.chargerDoublons();
          this.chercher(this.recherche);
        })
        .catch(error => {
          const message = error.response && error.response.data && error.response.data.message;
          this.afficher(message || "La fusion a échoué.", "danger");
        })
        .finally(() => {
          this.fusionEnCours = false;
        });
    },
  },
};
</script>
