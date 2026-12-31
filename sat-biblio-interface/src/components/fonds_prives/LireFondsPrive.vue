<template>
  <BContainer fluid="lg">
    <BAlert v-if="erreur" :model-value="true" variant="danger" class="mt-3">{{ erreur }}</BAlert>

    <template v-if="fonds">
      <BBreadcrumb class="mt-3 mb-1">
        <BBreadcrumbItem :to="{name: 'liste-fonds-prives'}">Fonds privés</BBreadcrumbItem>
        <BBreadcrumbItem active>{{ fonds.code }}</BBreadcrumbItem>
      </BBreadcrumb>
      <h2 class="mb-0">{{ fonds.code }} — {{ fonds.donateur || "Donateur inconnu" }}</h2>
      <p class="text-muted mb-3">
        {{ fonds.n_elements }} éléments
        <template v-if="fonds.date_entree"> · entré le {{ fonds.date_entree }}</template>
      </p>

      <BRow>
        <!-- Arbre de classement -->
        <BCol lg="5" class="mb-3">
          <div class="panneau">
            <div class="d-flex flex-wrap gap-2 align-items-center mb-2">
              <BFormInput type="search" v-model="recherche" debounce="300" size="sm" class="flex-grow-1 w-auto"
                          placeholder="Rechercher dans ce fonds" aria-label="Rechercher dans ce fonds"/>
              <BButton size="sm" variant="outline-secondary" @click="toutDeplier" :disabled="enRecherche">
                Tout déplier
              </BButton>
              <BButton size="sm" variant="outline-secondary" @click="toutReplier" :disabled="enRecherche">
                Tout replier
              </BButton>
            </div>

            <div class="defilement">
              <template v-if="enRecherche">
                <p class="small text-muted mb-1">{{ resultats.length }} / {{ totalResultats }} résultats</p>
                <BListGroup>
                  <BListGroupItem v-for="r in resultats" :key="r.id" button
                                  :active="r.id === selection" @click="choisir(r.id)">
                    <div class="small text-muted">{{ r.cote }} · {{ r.niveau_libelle }}</div>
                    <div :class="{'fst-italic': !aUnIntitule(r)}">{{ libelle(r) }}</div>
                  </BListGroupItem>
                </BListGroup>
              </template>
              <ul v-else class="arbre" role="tree" :aria-label="`Classement du fonds ${fonds.code}`">
                <li class="racine" :class="{selectionne: selection === null}">
                  <a href="#" @click.prevent="choisir(null)">{{ fonds.code }} — présentation du fonds</a>
                </li>
                <NoeudArbre v-for="noeud in arbre" :key="noeud.id" :noeud="noeud"
                            :selection="selection" :ouverts="ouverts"
                            :renommer="peutEditer ? renommerElement : null"
                            @basculer="basculer" @choisir="choisir" @commenter="commenter"/>
              </ul>
              <p v-if="!enRecherche && arbre.length === 0 && !chargementArbre" class="text-muted small">
                Ce fonds n'a pas encore d'élément.
              </p>
            </div>
          </div>
        </BCol>

        <!-- Fiche -->
        <BCol lg="7">
          <div class="panneau">
            <!-- Présentation du fonds -->
            <template v-if="selection === null && edition === 'fonds'">
              <h3 class="h5">Modifier la présentation du fonds</h3>
              <BForm @submit.prevent="enregistrerFonds">
                <BFormGroup label="Donateur" label-for="fp-donateur" class="mb-2">
                  <BFormInput id="fp-donateur" v-model="formulaire.donateur" maxlength="300"/>
                </BFormGroup>
                <BFormGroup label="Entrée" label-for="fp-entree" class="mb-2">
                  <BFormInput id="fp-entree" v-model="formulaire.date_entree" maxlength="50"/>
                </BFormGroup>
                <BFormGroup label="Notice" label-for="fp-notice" class="mb-2">
                  <BFormTextarea id="fp-notice" v-model="formulaire.notice" rows="6" max-rows="20"/>
                </BFormGroup>
                <BFormGroup label="Conditions d'accès" label-for="fp-acces" class="mb-2">
                  <BFormTextarea id="fp-acces" v-model="formulaire.conditions_acces" rows="2" max-rows="10"/>
                </BFormGroup>
                <BAlert v-if="erreurEdition" :model-value="true" variant="danger" class="py-2 small">
                  {{ erreurEdition }}
                </BAlert>
                <div class="d-flex gap-2">
                  <BButton type="submit" variant="primary" size="sm" :disabled="enregistrement">Enregistrer</BButton>
                  <BButton variant="outline-secondary" size="sm" :disabled="enregistrement" @click="fermerEdition">
                    Annuler
                  </BButton>
                </div>
              </BForm>
            </template>
            <template v-else-if="selection === null">
              <div class="d-flex align-items-baseline">
                <h3 class="h5">Présentation du fonds</h3>
                <BButton v-if="peutEditer" size="sm" variant="outline-secondary" class="ms-auto"
                         @click="editerFonds">
                  <IBiPencil/> Modifier
                </BButton>
              </div>
              <dl class="row mb-0">
                <dt class="col-sm-4">Cote</dt>
                <dd class="col-sm-8">{{ fonds.code }}</dd>
                <dt class="col-sm-4">Donateur</dt>
                <dd class="col-sm-8">{{ fonds.donateur || "—" }}</dd>
                <template v-if="fonds.date_entree">
                  <dt class="col-sm-4">Entrée</dt>
                  <dd class="col-sm-8">{{ fonds.date_entree }}</dd>
                </template>
              </dl>
              <BAlert v-if="fonds.conditions_acces" :model-value="true" variant="warning" class="mt-3">
                <strong>Conditions d'accès :</strong>
                <span class="texte">{{ fonds.conditions_acces }}</span>
              </BAlert>
              <template v-if="fonds.notice">
                <h4 class="h6 mt-3">Notice</h4>
                <p class="texte">{{ fonds.notice }}</p>
              </template>
              <p v-else class="text-muted mt-3">Pas de notice pour ce fonds.</p>
            </template>

            <!-- Élément choisi -->
            <template v-else-if="element">
              <BBreadcrumb class="small mb-2 ariane">
                <BBreadcrumbItem href="#" @click.prevent="choisir(null)">{{ fonds.code }}</BBreadcrumbItem>
                <BBreadcrumbItem v-for="a in ariane" :key="a.id" href="#" @click.prevent="choisir(a.id)">
                  {{ a.code }} {{ aUnIntitule(a) ? a.intitule : "" }}
                </BBreadcrumbItem>
                <BBreadcrumbItem active>{{ element.code }}</BBreadcrumbItem>
              </BBreadcrumb>
              <p class="mb-1">
                <BBadge variant="secondary">{{ element.niveau_libelle }}</BBadge>
                <span class="ms-2 text-muted">Cote <strong class="text-body">{{ element.cote }}</strong></span>
              </p>
              <BForm v-if="edition === 'element'" @submit.prevent="enregistrerElement" class="mb-3">
                <BFormGroup label="Intitulé" label-for="fp-intitule" class="mb-2">
                  <BFormInput id="fp-intitule" v-model="formulaire.intitule" maxlength="500"
                              :placeholder="`${element.niveau_libelle} ${element.code}`"/>
                </BFormGroup>
                <BFormGroup label="Description" label-for="fp-description" class="mb-2">
                  <BFormTextarea id="fp-description" v-model="formulaire.description" rows="5" max-rows="20"/>
                </BFormGroup>
                <BAlert v-if="erreurEdition" :model-value="true" variant="danger" class="py-2 small">
                  {{ erreurEdition }}
                </BAlert>
                <div class="d-flex gap-2">
                  <BButton type="submit" variant="primary" size="sm" :disabled="enregistrement">Enregistrer</BButton>
                  <BButton variant="outline-secondary" size="sm" :disabled="enregistrement" @click="fermerEdition">
                    Annuler
                  </BButton>
                </div>
              </BForm>
              <template v-else>
                <div class="d-flex align-items-baseline gap-2">
                  <h3 class="h5" :class="{'fst-italic text-muted': !aUnIntitule(element)}">{{ libelle(element) }}</h3>
                  <BButton v-if="peutEditer" size="sm" variant="outline-secondary" class="ms-auto flex-shrink-0"
                           @click="editerElement">
                    <IBiPencil/> Modifier
                  </BButton>
                </div>
                <p v-if="element.description" class="texte">{{ element.description }}</p>
              </template>

              <template v-if="enfants.length > 0">
                <h4 class="h6 mt-3">Contenu ({{ enfants.length }})</h4>
                <BListGroup>
                  <BListGroupItem v-for="e in enfants" :key="e.id" button @click="choisir(e.id)">
                    <span class="text-muted me-2">{{ e.code }}</span>
                    <span :class="{'fst-italic text-muted': !aUnIntitule(e)}">{{ libelle(e) }}</span>
                  </BListGroupItem>
                </BListGroup>
              </template>
            </template>
            <p v-else class="text-muted">Chargement…</p>

            <NotesFondsPrive v-if="selection === null || element" ref="notes"
                             :cible="selection === null ? {fonds: idFonds} : {element: selection}"
                             @compte="majCompteNotes"/>
          </div>
        </BCol>
      </BRow>
    </template>
  </BContainer>
</template>

<script>
import NoeudArbre from "@/components/fonds_prives/NoeudArbre.vue";
import NotesFondsPrive from "@/components/fonds_prives/NotesFondsPrive.vue";
import {canEdit} from "@/services/rights";
import {aUnIntitule, libelleElement} from "@/components/fonds_prives/libelles";
import {
  retrieveArbreFondsPrive, retrieveElementFondsPrive, retrieveFondsPrive, searchElementsFondsPrive,
  updateElementFondsPrive, updateFondsPrive
} from "@/services/api";
import {
  BAlert, BBadge, BBreadcrumb, BBreadcrumbItem, BButton, BCol, BContainer, BForm, BFormGroup, BFormInput,
  BFormTextarea, BListGroup, BListGroupItem, BRow
} from "bootstrap-vue-next";

export default {
  name: "LireFondsPrive",
  components: {
    NoeudArbre, NotesFondsPrive, BAlert, BBadge, BBreadcrumb, BBreadcrumbItem, BButton, BCol, BContainer, BForm,
    BFormGroup, BFormInput, BFormTextarea, BListGroup, BListGroupItem, BRow
  },
  data() {
    return {
      fonds: null,
      arbre: [],
      chargementArbre: true,
      ouverts: new Set(),
      element: null,
      ariane: [],
      enfants: [],
      recherche: "",
      resultats: [],
      totalResultats: 0,
      erreur: "",
      // Modification dans la fiche : null, « fonds » ou « element ».
      edition: null,
      formulaire: {},
      enregistrement: false,
      erreurEdition: "",
      // Après un clic sur la bulle d'un nœud, on place le curseur dans les notes.
      notesAOuvrir: false,
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
    idFonds() {
      return Number(this.$route.params.id);
    },
    selection() {
      const id = Number(this.$route.query.element);
      return Number.isInteger(id) && id > 0 ? id : null;
    },
    enRecherche() {
      return this.recherche.trim().length > 0;
    },
    peutEditer() {
      return canEdit(this.$store.getters.getUserRight);
    },
  },
  watch: {
    idFonds: {
      handler() {
        this.chargerFonds();
      },
      immediate: true,
    },
    selection: {
      handler() {
        this.fermerEdition();
        this.chargerElement();
      },
      immediate: true,
    },
    recherche() {
      this.rechercher();
    },
  },
  methods: {
    aUnIntitule,
    libelle: libelleElement,
    chargerFonds() {
      this.erreur = "";
      this.chargementArbre = true;
      retrieveFondsPrive(this.idFonds, this.token)
        .then((r) => {
          this.fonds = r.data.fonds;
        })
        .catch((e) => {
          this.erreur = e.response?.status === 404 ? "Ce fonds n'existe pas." : "Impossible de charger le fonds.";
        });
      retrieveArbreFondsPrive(this.idFonds, this.token)
        .then((r) => {
          this.arbre = r.data.arbre;
          this.montrerSelection();
        })
        .catch(() => {})
        .finally(() => {
          this.chargementArbre = false;
        });
    },
    chargerElement() {
      if (this.selection === null) {
        this.element = null;
        return;
      }
      retrieveElementFondsPrive(this.selection, this.token)
        .then((r) => {
          // Un lien vers un élément d'un autre fonds : on suit le bon fonds.
          if (r.data.element.id_fonds !== this.idFonds) {
            this.$router.replace({params: {id: r.data.element.id_fonds}, query: {element: this.selection}});
          }
          this.element = r.data.element;
          this.ariane = r.data.ariane;
          this.enfants = r.data.enfants;
          // L'élément choisi doit être visible dans l'arbre.
          this.ariane.forEach((a) => this.ouverts.add(a.id));
          this.montrerSelection();
          this.ouvrirNotesSiDemande();
        })
        .catch((e) => {
          this.element = null;
          this.erreur = e.response?.status === 404 ? "Cet élément n'existe pas." : "Impossible de charger l'élément.";
        });
    },
    // Fait défiler l'arbre (et lui seul) jusqu'à l'élément choisi.
    montrerSelection() {
      this.$nextTick(() => {
        const zone = this.$el.querySelector?.(".defilement");
        const ligne = zone?.querySelector(".ligne.selectionne");
        if (!zone || !ligne) return;
        const haut = ligne.getBoundingClientRect().top - zone.getBoundingClientRect().top + zone.scrollTop;
        if (haut < zone.scrollTop || haut > zone.scrollTop + zone.clientHeight - ligne.offsetHeight) {
          zone.scrollTop = haut - zone.clientHeight / 3;
        }
      });
    },
    choisir(id) {
      this.$router.push({query: id === null ? {} : {element: id}});
    },
    // Bulle d'un nœud de l'arbre : on ouvre sa fiche, curseur dans les notes.
    commenter(id) {
      this.notesAOuvrir = true;
      if (id === this.selection) {
        this.ouvrirNotesSiDemande();
      } else {
        this.choisir(id);
      }
    },
    ouvrirNotesSiDemande() {
      if (!this.notesAOuvrir) return;
      this.notesAOuvrir = false;
      this.$nextTick(() => this.$refs.notes?.focus());
    },
    trouverNoeud(id, noeuds = this.arbre) {
      for (const n of noeuds) {
        if (n.id === id) return n;
        const trouve = this.trouverNoeud(id, n.enfants);
        if (trouve) return trouve;
      }
      return null;
    },
    majCompteNotes(n) {
      const noeud = this.selection === null ? null : this.trouverNoeud(this.selection);
      if (noeud) noeud.n_notes = n;
    },
    // Reporte un élément modifié partout où il est affiché.
    majElementAffiche(element) {
      const noeud = this.trouverNoeud(element.id);
      if (noeud) noeud.intitule = element.intitule;
      if (this.element?.id === element.id) Object.assign(this.element, element);
      [...this.ariane, ...this.enfants, ...this.resultats]
        .filter((e) => e.id === element.id)
        .forEach((e) => {
          e.intitule = element.intitule;
        });
    },
    // Modification sur place depuis l'arbre ; la promesse est rendue au nœud.
    renommerElement(id, intitule) {
      return updateElementFondsPrive(id, {intitule}, this.token)
        .then((r) => this.majElementAffiche(r.data.element));
    },
    fermerEdition() {
      this.edition = null;
      this.erreurEdition = "";
    },
    editerFonds() {
      const {donateur, date_entree, notice, conditions_acces} = this.fonds;
      this.formulaire = {donateur, date_entree, notice, conditions_acces};
      this.erreurEdition = "";
      this.edition = "fonds";
    },
    editerElement() {
      this.formulaire = {intitule: this.element.intitule, description: this.element.description};
      this.erreurEdition = "";
      this.edition = "element";
    },
    enregistrer(requete, apres) {
      this.enregistrement = true;
      this.erreurEdition = "";
      requete
        .then((r) => {
          apres(r.data);
          this.fermerEdition();
        })
        .catch((e) => {
          this.erreurEdition = e.response?.data?.message || "L'enregistrement a échoué.";
        })
        .finally(() => {
          this.enregistrement = false;
        });
    },
    enregistrerFonds() {
      this.enregistrer(updateFondsPrive(this.idFonds, this.formulaire, this.token), (d) => {
        this.fonds = d.fonds;
      });
    },
    enregistrerElement() {
      this.enregistrer(updateElementFondsPrive(this.element.id, this.formulaire, this.token),
        (d) => this.majElementAffiche(d.element));
    },
    basculer(id) {
      if (this.ouverts.has(id)) {
        this.ouverts.delete(id);
      } else {
        this.ouverts.add(id);
      }
    },
    toutDeplier() {
      const parcourir = (noeuds) => noeuds.forEach((n) => {
        if (n.enfants.length > 0) {
          this.ouverts.add(n.id);
          parcourir(n.enfants);
        }
      });
      parcourir(this.arbre);
    },
    toutReplier() {
      this.ouverts.clear();
    },
    rechercher() {
      const q = this.recherche.trim();
      if (!q) {
        this.resultats = [];
        return;
      }
      searchElementsFondsPrive({q, id_fonds: this.idFonds, size: 200}, this.token)
        .then((r) => {
          if (this.recherche.trim() !== q) return;
          this.resultats = r.data.elements;
          this.totalResultats = r.data.total;
        })
        .catch(() => {
          this.erreur = "La recherche a échoué.";
        });
    },
  },
};
</script>

<style scoped>
.panneau {
  border: 1px solid var(--bs-border-color, #dee2e6);
  border-radius: .375rem;
  padding: .75rem;
}
.defilement {
  max-height: 70vh;
  overflow-y: auto;
}
.arbre {
  list-style: none;
  padding-left: 0;
  margin: 0;
}
.racine {
  padding: .1rem .25rem;
  border-radius: .25rem;
  margin-bottom: .25rem;
}
.racine a {
  text-decoration: none;
  font-weight: 600;
}
.racine.selectionne {
  background-color: var(--bs-primary-bg-subtle, #cfe2ff);
}
.texte {
  white-space: pre-line;
  text-align: left;
}
.ariane :deep(.breadcrumb) {
  margin-bottom: 0;
}
</style>
