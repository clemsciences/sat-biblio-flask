<template>
  <li class="noeud" role="treeitem" :aria-expanded="aDesEnfants ? estOuvert : undefined"
      :aria-selected="noeud.id === selection">
    <div class="ligne" :class="{selectionne: noeud.id === selection}">
      <button v-if="aDesEnfants" type="button" class="bascule"
              :aria-label="estOuvert ? 'Replier' : 'Déplier'"
              @click="$emit('basculer', noeud.id)">
        {{ estOuvert ? "▾" : "▸" }}
      </button>
      <span v-else class="bascule vide" aria-hidden="true"></span>
      <!-- Modification de l'intitulé sur place -->
      <form v-if="enEdition" class="edition" @submit.prevent="enregistrer">
        <span class="code">{{ noeud.code }}</span>
        <input ref="champ" v-model="brouillon" class="form-control form-control-sm" maxlength="500"
               :disabled="enCours" :aria-label="`Intitulé de ${noeud.cote}`"
               :placeholder="noeud.niveau_libelle" @keydown.esc.prevent="annuler"/>
        <button type="submit" class="action" title="Enregistrer" aria-label="Enregistrer" :disabled="enCours">
          <IBiCheckLg/>
        </button>
        <button type="button" class="action" title="Annuler" aria-label="Annuler" :disabled="enCours"
                @click="annuler">
          <IBiXLg/>
        </button>
      </form>
      <template v-else>
        <a href="#" class="intitule" :class="{'sans-intitule': !aUnIntitule(noeud)}"
           :title="noeud.cote" @click.prevent="$emit('choisir', noeud.id)">
          <span class="code">{{ noeud.code }}</span>
          {{ aUnIntitule(noeud) ? noeud.intitule : noeud.niveau_libelle }}
        </a>
        <span class="actions">
          <button v-if="renommer" type="button" class="action" title="Modifier l'intitulé"
                  :aria-label="`Modifier l'intitulé de ${noeud.cote}`" @click="editer">
            <IBiPencil/>
          </button>
          <button type="button" class="action" :class="{'a-des-notes': noeud.n_notes > 0}"
                  :title="noeud.n_notes > 0 ? `${noeud.n_notes} note(s) — commenter` : 'Commenter'"
                  :aria-label="`Commenter ${noeud.cote}`" @click="$emit('commenter', noeud.id)">
            <IBiChatLeftText/><span v-if="noeud.n_notes > 0" class="n-notes">{{ noeud.n_notes }}</span>
          </button>
        </span>
        <span v-if="aDesEnfants" class="compte">{{ noeud.enfants.length }}</span>
      </template>
    </div>
    <div v-if="enEdition && erreur" class="erreur small text-danger">{{ erreur }}</div>
    <ul v-if="aDesEnfants && estOuvert" role="group">
      <NoeudArbre v-for="enfant in noeud.enfants" :key="enfant.id"
                  :noeud="enfant" :selection="selection" :ouverts="ouverts" :renommer="renommer"
                  @basculer="$emit('basculer', $event)" @choisir="$emit('choisir', $event)"
                  @commenter="$emit('commenter', $event)"/>
    </ul>
  </li>
</template>

<script>
import {aUnIntitule} from "@/components/fonds_prives/libelles";

// Un nœud de l'arbre de classement. Les enfants ne sont rendus que si le nœud
// est ouvert : le plus gros fonds compte près de 2 000 éléments.
//
// Si `renommer` est fourni (droit d'édition), un crayon permet de modifier
// l'intitulé sur place : Entrée enregistre, Échap annule. `renommer(id, intitule)`
// renvoie une promesse ; le champ reste ouvert si elle échoue.
export default {
  name: "NoeudArbre",
  props: {
    noeud: {type: Object, required: true},
    selection: {type: Number, default: null},
    // Ensemble des identifiants des nœuds ouverts, partagé par tout l'arbre.
    ouverts: {type: Object, required: true},
    renommer: {type: Function, default: null},
  },
  emits: ["basculer", "choisir", "commenter"],
  data() {
    return {enEdition: false, brouillon: "", enCours: false, erreur: ""};
  },
  computed: {
    aDesEnfants() {
      return this.noeud.enfants && this.noeud.enfants.length > 0;
    },
    estOuvert() {
      return this.ouverts.has(this.noeud.id);
    },
  },
  methods: {
    aUnIntitule,
    editer() {
      this.brouillon = this.noeud.intitule || "";
      this.erreur = "";
      this.enEdition = true;
      this.$nextTick(() => this.$refs.champ?.focus());
    },
    annuler() {
      this.enEdition = false;
      this.erreur = "";
    },
    enregistrer() {
      const intitule = this.brouillon.trim();
      if (intitule === (this.noeud.intitule || "").trim()) {
        this.annuler();
        return;
      }
      this.enCours = true;
      Promise.resolve(this.renommer(this.noeud.id, intitule))
        .then(() => {
          this.enEdition = false;
          this.erreur = "";
        })
        .catch((e) => {
          this.erreur = e?.response?.data?.message || "L'enregistrement a échoué.";
        })
        .finally(() => {
          this.enCours = false;
        });
    },
  },
};
</script>

<style scoped>
ul {
  list-style: none;
  padding-left: 1.1rem;
  margin: 0;
}
.ligne {
  display: flex;
  align-items: baseline;
  gap: .25rem;
  padding: .1rem .25rem;
  border-radius: .25rem;
}
.ligne.selectionne {
  background-color: var(--bs-primary-bg-subtle, #cfe2ff);
}
.bascule {
  flex: 0 0 1.1rem;
  border: 0;
  background: none;
  padding: 0;
  line-height: 1;
  color: var(--bs-secondary-color, #6c757d);
  cursor: pointer;
}
.bascule.vide {
  cursor: default;
}
.intitule {
  text-decoration: none;
  color: inherit;
  overflow-wrap: anywhere;
}
.intitule:hover {
  text-decoration: underline;
}
.sans-intitule {
  font-style: italic;
  color: var(--bs-secondary-color, #6c757d);
}
.code {
  font-variant-numeric: tabular-nums;
  color: var(--bs-secondary-color, #6c757d);
  margin-right: .25rem;
}
.actions {
  display: inline-flex;
  gap: .1rem;
}
.action {
  border: 0;
  background: none;
  padding: 0 .15rem;
  line-height: 1;
  font-size: .8rem;
  color: var(--bs-secondary-color, #6c757d);
  cursor: pointer;
}
.action:hover, .action:focus-visible {
  color: var(--bs-primary, #0d6efd);
}
/* Les actions n'apparaissent qu'au survol ou au focus, sauf la bulle d'un nœud qui a des notes. */
.actions .action:not(.a-des-notes) {
  opacity: 0;
}
.ligne:hover .actions .action, .ligne:focus-within .actions .action, .ligne.selectionne .actions .action {
  opacity: 1;
}
.a-des-notes {
  color: var(--bs-primary, #0d6efd);
}
.n-notes {
  margin-left: .1rem;
  font-size: .7rem;
}
.edition {
  display: flex;
  align-items: center;
  gap: .25rem;
  flex: 1 1 auto;
}
.edition input {
  flex: 1 1 auto;
  min-width: 0;
}
.erreur {
  padding-left: 1.35rem;
}
.compte {
  margin-left: auto;
  font-size: .75rem;
  color: var(--bs-secondary-color, #6c757d);
}
</style>
