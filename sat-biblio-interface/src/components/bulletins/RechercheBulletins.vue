<template>
  <BContainer fluid>
    <AppTitle info="Recherche plein texte dans les bulletins et mémoires de la SAT numérisés par Gallica, océrisés puis corrigés."
              id="id-recherche-bulletins">
      Rechercher dans les bulletins
    </AppTitle>

    <BForm @submit.prevent="rechercher(1)" class="mb-3">
      <BInputGroup>
        <BFormInput v-model="requete" placeholder="Toponyme, personne, mot du texte…"
                    aria-label="Termes recherchés"/>
        <BButton type="submit" variant="primary">Rechercher</BButton>
      </BInputGroup>
      <div class="d-flex flex-wrap gap-3 mt-2 align-items-center">
        <BFormCheckbox v-model="strict" @change="rechercher(1)">
          Tous les mots
        </BFormCheckbox>
        <span class="text-muted small">
          Le texte étant océrisé, la recherche tolère les coquilles
          (« Sainl-Martin » trouve « Saint-Martin »).
        </span>
      </div>
    </BForm>

    <div v-if="filtresActifs.length" class="mb-3">
      <BBadge v-for="filtre in filtresActifs" :key="`${filtre.type}-${filtre.valeur}`"
              variant="primary" class="me-2 mb-1 fs-6">
        {{ filtre.libelle }}
        <BButton size="sm" variant="link" class="text-white p-0 ms-1"
                 @click="retirerFiltre(filtre)" aria-label="Retirer le filtre">×</BButton>
      </BBadge>
      <BButton size="sm" variant="outline-secondary" @click="viderFiltres">
        Tout effacer
      </BButton>
    </div>

    <BRow>
      <BCol md="3">
        <BCard class="mb-3">
          <BCardHeader class="fw-bold bg-primary-subtle">Période</BCardHeader>
          <BCardBody>
            <label class="form-label small mb-1">Époque évoquée dans la page</label>
            <BInputGroup size="sm" class="mb-2">
              <BFormInput v-model="periodeMin" type="number" placeholder="de (ex. 1500)"/>
              <BFormInput v-model="periodeMax" type="number" placeholder="à (ex. 1600)"/>
            </BInputGroup>
            <label class="form-label small mb-1">Année de publication</label>
            <BInputGroup size="sm" class="mb-2">
              <BFormInput v-model="anneeMin" type="number" placeholder="de"/>
              <BFormInput v-model="anneeMax" type="number" placeholder="à"/>
            </BInputGroup>
            <BButton size="sm" variant="outline-primary" @click="rechercher(1)">
              Appliquer
            </BButton>
          </BCardBody>
        </BCard>

        <BCard v-for="groupe in groupesFacettes" :key="groupe.cle" class="mb-3">
          <BCardHeader class="fw-bold bg-primary-subtle">{{ groupe.titre }}</BCardHeader>
          <BCardBody class="facettes">
            <div v-if="!groupe.valeurs.length" class="text-muted fst-italic small">
              Aucune valeur.
            </div>
            <BButton v-for="valeur in groupe.valeurs" :key="valeur.valeur"
                     size="sm" variant="outline-secondary"
                     class="me-1 mb-1 text-start"
                     @click="ajouterFiltre(groupe.filtre, valeur.valeur)">
              {{ valeur.libelle }} <BBadge variant="light">{{ valeur.nombre }}</BBadge>
            </BButton>
          </BCardBody>
        </BCard>
      </BCol>

      <BCol md="9">
        <div v-if="chargement" class="text-center my-5">
          <BSpinner label="Chargement..."/>
        </div>

        <BAlert :model-value="erreur !== ''" variant="danger">{{ erreur }}</BAlert>

        <template v-if="!chargement && erreur === ''">
          <p class="text-muted small" v-if="recherchee">
            {{ total }} page{{ total > 1 ? 's' : '' }} trouvée{{ total > 1 ? 's' : '' }}
            <span v-if="dureeMs !== null">en {{ dureeMs }} ms</span>
          </p>

          <BCard v-for="resultat in resultats" :key="resultat.id" class="mb-3">
            <BCardBody>
              <div class="d-flex justify-content-between flex-wrap gap-2">
                <router-link :to="lienPage(resultat)" class="fw-bold">{{ resultat.titre_fascicule
                  }}<span v-if="resultat.numero_page">, p. {{ resultat.numero_page }}</span></router-link>
                <a :href="resultat.liens.vue || resultat.liens.document"
                   target="_blank" rel="noopener" class="small">
                  Voir sur Gallica{{ resultat.liens.vue_exacte ? '' : ' (fascicule)' }}
                </a>
              </div>
              <p class="mt-2 mb-2 extrait" v-html="surligner(resultat.extrait)"></p>
              <div>
                <BBadge v-for="lieu in resultat.lieux.slice(0, 6)" :key="`l-${lieu}`"
                        variant="success" class="me-1 mb-1"
                        role="button" @click="ajouterFiltre('lieu', lieu)">{{ lieu }}</BBadge>
                <BBadge v-for="personne in resultat.personnes.slice(0, 6)" :key="`p-${personne}`"
                        variant="info" class="me-1 mb-1"
                        role="button" @click="ajouterFiltre('personne', personne)">{{ personne }}</BBadge>
                <BBadge v-for="siecle in resultat.siecles" :key="`s-${siecle}`"
                        variant="secondary" class="me-1 mb-1"
                        role="button" @click="ajouterFiltre('siecle', String(siecle))">
                  {{ libelleSiecle(siecle) }}
                </BBadge>
              </div>
            </BCardBody>
          </BCard>

          <p v-if="recherchee && !resultats.length" class="text-muted fst-italic">
            Aucune page ne correspond à cette recherche.
          </p>

          <BPagination v-if="total > taille" v-model="page" :total-rows="total"
                       :per-page="taille" @update:model-value="rechercher($event)"/>
        </template>
      </BCol>
    </BRow>
  </BContainer>
</template>

<script>
import AppTitle from "@/components/visuel/AppTitle.vue";
import {rechercherBulletins} from "@/services/api.js";
import {libelleSiecle, surlignerExtrait} from "@/services/bulletins.js";

const FACETTES = [
  {cle: "lieux", filtre: "lieu", titre: "Lieux"},
  {cle: "personnes", filtre: "personne", titre: "Personnes"},
  {cle: "siecles", filtre: "siecle", titre: "Siècles"},
  {cle: "sujets", filtre: "sujet", titre: "Sujets"},
];

export default {
  name: "RechercheBulletins",
  components: {AppTitle},
  data() {
    return {
      requete: "",
      strict: false,
      periodeMin: "",
      periodeMax: "",
      anneeMin: "",
      anneeMax: "",
      filtres: {lieu: [], personne: [], sujet: [], siecle: []},
      resultats: [],
      facettes: {},
      total: 0,
      dureeMs: null,
      page: 1,
      taille: 20,
      chargement: false,
      recherchee: false,
      erreur: "",
    };
  },
  computed: {
    filtresActifs() {
      return Object.entries(this.filtres).flatMap(([type, valeurs]) =>
        valeurs.map((valeur) => ({
          type,
          valeur,
          libelle: type === "siecle" ? libelleSiecle(valeur) : valeur,
        })));
    },
    groupesFacettes() {
      return FACETTES.map((facette) => ({
        ...facette,
        valeurs: Object.entries(this.facettes[facette.cle] || {})
          .sort((a, b) => b[1] - a[1])
          .slice(0, 15)
          .map(([valeur, nombre]) => ({
            valeur,
            nombre,
            libelle: facette.filtre === "siecle" ? libelleSiecle(valeur) : valeur,
          })),
      }));
    },
  },
  mounted() {
    // La recherche est partageable : ses critères vivent dans l'URL.
    const query = this.$route.query;
    this.requete = query.q || "";
    this.strict = query.strict === "true";
    this.periodeMin = query.periode_min || "";
    this.periodeMax = query.periode_max || "";
    this.anneeMin = query.annee_min || "";
    this.anneeMax = query.annee_max || "";
    for (const type of Object.keys(this.filtres)) {
      const valeur = query[type];
      this.filtres[type] = valeur ? [].concat(valeur) : [];
    }
    if (this.requete || this.filtresActifs.length) {
      this.rechercher(Number(query.page) || 1);
    }
  },
  methods: {
    libelleSiecle,
    surligner: surlignerExtrait,
    lienPage(resultat) {
      return {name: "bulletins-page", params: {ark: resultat.ark, ordre: resultat.ordre_ocr}};
    },
    parametres() {
      const params = new URLSearchParams();
      params.set("q", this.requete);
      params.set("page", String(this.page));
      params.set("size", String(this.taille));
      if (this.strict) params.set("strict", "true");
      for (const [type, valeurs] of Object.entries(this.filtres)) {
        valeurs.forEach((valeur) => params.append(type, valeur));
      }
      for (const [nom, valeur] of Object.entries({
        periode_min: this.periodeMin, periode_max: this.periodeMax,
        annee_min: this.anneeMin, annee_max: this.anneeMax,
      })) {
        if (valeur !== "" && valeur !== null) params.set(nom, String(valeur));
      }
      return params;
    },
    rechercher(page) {
      this.page = Number(page) || 1;
      this.chargement = true;
      this.erreur = "";
      const params = this.parametres();
      this.$router.replace({query: Object.fromEntries(params)}).catch(() => {});
      rechercherBulletins(params.toString(), this.$store.state.connectionInfo.token).then((reponse) => {
        this.resultats = reponse.data.resultats;
        this.total = reponse.data.total;
        this.facettes = reponse.data.facettes || {};
        this.dureeMs = reponse.data.duree_ms;
        this.recherchee = true;
      }).catch((raison) => {
        console.error(raison);
        this.erreur = raison.response?.data?.message
          || "La recherche a échoué. Le moteur est peut-être indisponible.";
      }).finally(() => {
        this.chargement = false;
      });
    },
    ajouterFiltre(type, valeur) {
      if (!this.filtres[type].includes(valeur)) {
        this.filtres[type].push(valeur);
        this.rechercher(1);
      }
    },
    retirerFiltre(filtre) {
      this.filtres[filtre.type] = this.filtres[filtre.type].filter((v) => v !== filtre.valeur);
      this.rechercher(1);
    },
    viderFiltres() {
      Object.keys(this.filtres).forEach((type) => {
        this.filtres[type] = [];
      });
      this.periodeMin = this.periodeMax = this.anneeMin = this.anneeMax = "";
      this.rechercher(1);
    },
  },
};
</script>

<style scoped>
.extrait {
  line-height: 1.6;
}

.extrait :deep(mark) {
  padding: 0 0.1em;
}

.facettes {
  max-height: 18rem;
  overflow-y: auto;
}
</style>
