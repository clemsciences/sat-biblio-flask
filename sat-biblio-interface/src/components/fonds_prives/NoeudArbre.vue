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
      <a href="#" class="intitule" :class="{'sans-intitule': !aUnIntitule(noeud)}"
         :title="noeud.cote" @click.prevent="$emit('choisir', noeud.id)">
        <span class="code">{{ noeud.code }}</span>
        {{ aUnIntitule(noeud) ? noeud.intitule : noeud.niveau_libelle }}
      </a>
      <span v-if="aDesEnfants" class="compte">{{ noeud.enfants.length }}</span>
    </div>
    <ul v-if="aDesEnfants && estOuvert" role="group">
      <NoeudArbre v-for="enfant in noeud.enfants" :key="enfant.id"
                  :noeud="enfant" :selection="selection" :ouverts="ouverts"
                  @basculer="$emit('basculer', $event)" @choisir="$emit('choisir', $event)"/>
    </ul>
  </li>
</template>

<script>
import {aUnIntitule} from "@/components/fonds_prives/libelles";

// Un nœud de l'arbre de classement. Les enfants ne sont rendus que si le nœud
// est ouvert : le plus gros fonds compte près de 2 000 éléments.
export default {
  name: "NoeudArbre",
  props: {
    noeud: {type: Object, required: true},
    selection: {type: Number, default: null},
    // Ensemble des identifiants des nœuds ouverts, partagé par tout l'arbre.
    ouverts: {type: Object, required: true},
  },
  emits: ["basculer", "choisir"],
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
.compte {
  margin-left: auto;
  font-size: .75rem;
  color: var(--bs-secondary-color, #6c757d);
}
</style>
