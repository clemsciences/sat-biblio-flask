<template>
  <BContainer>
    <AppTitle info="Cette page permet de modifier un mot-clef, ou d'en fusionner plusieurs, dans toutes les notices.
Rien n'est modifié sans votre confirmation."
              id="id-merge-keywords">
      Modifier ou fusionner des mots-clefs
    </AppTitle>

    <BAlert v-if="message" :variant="messageVariant" :model-value="true" class="mb-3" dismissible
            @dismissed="message = ''">
      {{ message }}
    </BAlert>

    <BRow>
      <BCol lg="7">
        <BCard title="Rechercher un mot-clef" class="mb-3">
          <BFormInput v-model="recherche" placeholder="Début d'un mot" aria-label="Rechercher un mot-clef" class="mb-2"/>
          <div v-for="mot in resultats" :key="mot.text" class="d-flex align-items-center">
            <BFormCheckbox :model-value="estSelectionne(mot.text)" @update:model-value="basculer(mot, $event)">
              {{ mot.text }}
            </BFormCheckbox>
            <span class="ms-2 small text-muted">({{ mot.count }})</span>
          </div>
          <p v-if="recherche.trim() && motsClefs && resultats.length === 0" class="text-muted mb-0">Aucun mot-clef.</p>
          <p v-if="resultats.length === MAX_RESULTATS" class="small text-muted mb-0">
            Seuls les {{ MAX_RESULTATS }} premiers sont affichés : précisez la recherche.
          </p>
        </BCard>

        <BCard title="Mots-clefs semblables" class="mb-3">
          <p class="small text-muted mb-2">
            Ils ne diffèrent que par la casse, les accents, la ponctuation ou un pluriel. Ce n'est pas toujours le
            même mot : cochez ceux qui le sont.
          </p>
          <p v-if="chargement"><BSpinner small/> Chargement…</p>
          <p v-else-if="groupes.length === 0" class="text-muted">Aucun mot-clef semblable.</p>
          <BListGroup v-else class="mb-2">
            <BListGroupItem v-for="groupe in groupesAffiches" :key="groupe.mots.map(m => m.text).join('|')"
                            class="groupe">
              <BBadge :variant="groupe.raison === 'graphie' ? 'warning' : 'secondary'" class="mb-1">
                {{ groupe.raison === 'graphie' ? 'Même graphie' : 'Singulier et pluriel' }}
              </BBadge>
              <div v-for="mot in groupe.mots" :key="mot.text" class="d-flex align-items-center">
                <BFormCheckbox :model-value="estSelectionne(mot.text)" @update:model-value="basculer(mot, $event)">
                  {{ mot.text }}
                </BFormCheckbox>
                <span class="ms-2 small text-muted">({{ mot.count }})</span>
              </div>
            </BListGroupItem>
          </BListGroup>
          <BPagination v-if="groupes.length > TAILLE_PAGE" v-model="page" :total-rows="groupes.length"
                       :per-page="TAILLE_PAGE" size="sm"/>
        </BCard>
      </BCol>

      <BCol lg="5">
        <BCard :title="seul ? 'Modification' : 'Fusion'" class="mb-3 fusion">
          <p v-if="selection.length === 0" class="text-muted">
            Sélectionnez un mot-clef pour le modifier, ou plusieurs pour les fusionner.
          </p>
          <template v-else>
            <template v-if="seul">
              <p class="mb-1">
                {{ seul.text }} <span class="small text-muted">({{ seul.count }})</span>
                <BButton size="sm" variant="link" class="py-0" @click="voirNotices(seul.text)">voir</BButton>
              </p>
              <BFormInput v-model="nouveau" aria-label="Nouvelle forme du mot-clef"/>
            </template>
            <p v-else class="small mb-1">Mot-clef à <strong>garder</strong> :</p>
            <BFormRadioGroup v-if="!seul" v-model="garder" stacked>
              <div v-for="mot in selection" :key="mot.text" class="d-flex align-items-start mb-1">
                <BFormRadio :value="mot.text">{{ mot.text }}
                  <span class="small text-muted">({{ mot.count }})</span>
                </BFormRadio>
                <BButton size="sm" variant="link" class="py-0" @click="voirNotices(mot.text)">voir</BButton>
                <BButton size="sm" variant="link" class="py-0 text-danger" @click="basculer(mot, false)">retirer</BButton>
              </div>
              <BFormRadio :value="AUTRE">Un autre mot-clef :</BFormRadio>
            </BFormRadioGroup>
            <BFormInput v-if="!seul && garder === AUTRE" v-model="autre" class="mt-1" placeholder="Mot-clef à garder"
                        aria-label="Autre mot-clef à garder"/>
            <p v-if="plusieurs" class="small text-danger mb-0">
              Une espace, une virgule ou un point-virgule sépare des mots-clefs : écrivez un mot composé avec des
              tirets (vie-quotidienne).
            </p>

            <p v-if="existant" class="small text-danger mb-0">
              « {{ existant.text }} » existe déjà ({{ existant.count }}) : les deux seront réunis.
            </p>

            <p class="small mt-3 mb-2">
              {{ nombreEmplois }} emploi(s) deviendront « <strong>{{ motGarde || '…' }}</strong> ».
            </p>
            <BButton variant="danger" :disabled="!fusionPossible || fusionEnCours" @click="confirmation = true">
              <BSpinner small v-if="fusionEnCours"/>
              {{ action }}
            </BButton>
            <BButton variant="link" @click="viderSelection">Tout désélectionner</BButton>
          </template>
        </BCard>
      </BCol>
    </BRow>

    <BModal v-model="confirmation" :title="seul ? 'Confirmer la modification' : 'Confirmer la fusion'" :ok-title="action" ok-variant="danger"
            cancel-title="Annuler" @ok="fusionner">
      <p>Dans toutes les notices, ces mots-clefs :</p>
      <ul>
        <li v-for="mot in aFusionner" :key="mot.text">{{ mot.text }} ({{ mot.count }})</li>
      </ul>
      <p>seront remplacés par « <strong>{{ motGarde }}</strong> ».</p>
      <p class="small text-muted">
        Les notices sont réellement modifiées. L'opération est inscrite dans le journal des événements, avec
        les mots-clefs d'avant.
      </p>
    </BModal>
  </BContainer>
</template>

<script>
import AppTitle from "@/components/visuel/AppTitle.vue";
import {mergeKeywords} from "@/services/api";
import {chargerMotsClefs, decouper, groupesSemblables, routeCatalogue, suggerer} from "@/services/motsClefs";
import {
  BAlert, BBadge, BButton, BCard, BCol, BContainer, BFormCheckbox, BFormInput, BFormRadio, BFormRadioGroup,
  BListGroup, BListGroupItem, BModal, BPagination, BRow, BSpinner
} from "bootstrap-vue-next";

const AUTRE = "__autre__";
const MAX_RESULTATS = 50;
const TAILLE_PAGE = 10;

export default {
  name: "MergeKeywords",
  components: {
    AppTitle, BAlert, BBadge, BButton, BCard, BCol, BContainer, BFormCheckbox, BFormInput, BFormRadio,
    BFormRadioGroup, BListGroup, BListGroupItem, BModal, BPagination, BRow, BSpinner
  },
  data() {
    return {
      AUTRE, MAX_RESULTATS, TAILLE_PAGE,
      motsClefs: null,
      chargement: false,
      recherche: "",
      page: 1,
      selection: [],
      garder: null,
      autre: "",
      nouveau: "",
      confirmation: false,
      fusionEnCours: false,
      message: "",
      messageVariant: "success",
    };
  },
  computed: {
    resultats() {
      return suggerer(this.motsClefs, this.recherche, {maximum: MAX_RESULTATS});
    },
    groupes() {
      return groupesSemblables(this.motsClefs);
    },
    groupesAffiches() {
      return this.groupes.slice((this.page - 1) * TAILLE_PAGE, this.page * TAILLE_PAGE);
    },
    // le mot-clef à modifier, quand un seul est sélectionné
    seul() {
      return this.selection.length === 1 ? this.selection[0] : null;
    },
    action() {
      return this.seul ? "Modifier" : "Fusionner";
    },
    // mot-clef déjà employé, hors sélection, que la forme saisie rejoindrait
    existant() {
      return this.estSelectionne(this.motGarde) ? undefined
        : (this.motsClefs || []).find((mot) => mot.text === this.motGarde);
    },
    motGarde() {
      if (this.seul) return this.nouveau.trim();
      return (this.garder === AUTRE ? this.autre : this.garder || "").trim();
    },
    plusieurs() {
      return this.motGarde !== "" && decouper(this.motGarde)[0] !== this.motGarde;
    },
    aFusionner() {
      return this.selection.filter((mot) => mot.text !== this.motGarde);
    },
    nombreEmplois() {
      return this.aFusionner.reduce((somme, mot) => somme + mot.count, 0);
    },
    fusionPossible() {
      return this.motGarde !== "" && !this.plusieurs && this.aFusionner.length > 0;
    },
  },
  watch: {
    seul(mot) {
      this.nouveau = mot ? mot.text : "";
    },
  },
  mounted() {
    this.charger();
  },
  methods: {
    afficher(message, variant) {
      this.message = message;
      this.messageVariant = variant;
    },
    async charger() {
      this.chargement = true;
      const motsClefs = await chargerMotsClefs();
      this.chargement = false;
      if (motsClefs) {
        this.motsClefs = motsClefs;
        // la dernière page peut disparaître après une fusion
        this.page = Math.max(1, Math.min(this.page, Math.ceil(this.groupes.length / TAILLE_PAGE)));
      } else {
        this.afficher("Impossible de charger les mots-clefs.", "danger");
      }
    },
    estSelectionne(texte) {
      return this.selection.some((mot) => mot.text === texte);
    },
    basculer(mot, coche) {
      if (coche && !this.estSelectionne(mot.text)) {
        this.selection.push(mot);
        if (!this.garder) this.garder = mot.text;
      } else if (!coche) {
        this.selection = this.selection.filter((m) => m.text !== mot.text);
        if (this.garder === mot.text || this.selection.length === 0) this.garder = this.selection[0]?.text ?? null;
      }
    },
    viderSelection() {
      this.selection = [];
      this.garder = null;
      this.autre = "";
    },
    voirNotices(texte) {
      window.open(this.$router.resolve(routeCatalogue(texte)).href, "_blank");
    },
    async fusionner() {
      this.fusionEnCours = true;
      try {
        const response = await mergeKeywords(this.motGarde, this.aFusionner.map((mot) => mot.text),
                                             this.$store.state.connectionInfo.token);
        this.afficher(response.data.message, "success");
        this.viderSelection();
        await this.charger();
      } catch (erreur) {
        this.afficher(erreur.response?.data?.message || "L'opération a échoué.", "danger");
      } finally {
        this.fusionEnCours = false;
      }
    },
  },
};
</script>
