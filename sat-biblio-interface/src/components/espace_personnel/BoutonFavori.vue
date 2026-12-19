<template>
  <div class="bouton-favori text-start">
    <BButton :variant="favori ? 'warning' : 'outline-warning'" size="sm" :disabled="enCours"
             :aria-pressed="favori ? 'true' : 'false'" @click="basculer">
      <IBiStarFill v-if="favori" aria-hidden="true"/>
      <IBiStar v-else aria-hidden="true"/>
      {{ favori ? "Dans mes favoris" : "Ajouter à mes favoris" }}
    </BButton>
    <BButton v-if="favori" size="sm" variant="link" @click="ouvert = !ouvert">
      {{ ouvert ? "Masquer" : "Note et listes" }}
    </BButton>
    <router-link v-if="favori" :to="{name: 'mes-favoris'}" class="small ms-1">Mes favoris</router-link>

    <div v-if="favori && ouvert" class="card card-body mt-2">
      <BFormGroup label="Note personnelle (facultative)" label-for="favori-note">
        <BFormTextarea id="favori-note" v-model="note" rows="2" max-rows="8" maxlength="10000"/>
      </BFormGroup>
      <BFormGroup v-if="listes.length" label="Listes" class="mt-2">
        <BFormCheckboxGroup v-model="listesChoisies" :options="listes.map((l) => ({value: l.id, text: l.nom}))"
                            :disabled="enCours" @change="enregistrer"/>
      </BFormGroup>
      <form class="d-flex gap-2 mt-2" @submit.prevent="nouvelleListe">
        <BFormInput v-model="nomNouvelleListe" size="sm" maxlength="200" placeholder="Nouvelle liste (ex. un projet)"
                    aria-label="Nom de la nouvelle liste"/>
        <BButton type="submit" size="sm" variant="outline-secondary" :disabled="enCours || !nomNouvelleListe.trim()">
          Créer la liste
        </BButton>
      </form>
      <div class="mt-2">
        <BButton size="sm" variant="primary" :disabled="enCours" @click="enregistrer">Enregistrer la note</BButton>
        <span v-if="message" class="small text-success ms-2">{{ message }}</span>
      </div>
    </div>
    <p v-if="erreur" class="small text-danger mt-1 mb-0">{{ erreur }}</p>
  </div>
</template>

<script>
import {BButton, BFormCheckboxGroup, BFormGroup, BFormInput, BFormTextarea} from "bootstrap-vue-next";
import {
  addFavori, createListeFavoris, deleteFavori, retrieveFavoriEnregistrement, retrieveListesFavoris, updateFavori
} from "@/services/api";
import {messageErreur} from "@/components/thematiques/formats";

// Bouton « favori » de la fiche d'un ouvrage (enregistrement), pour un utilisateur connecté.
export default {
  name: "BoutonFavori",
  components: {BButton, BFormCheckboxGroup, BFormGroup, BFormInput, BFormTextarea},
  props: {
    idEnregistrement: {type: Number, required: true},
  },
  data() {
    return {
      favori: null,
      listes: [],
      note: "",
      listesChoisies: [],
      nomNouvelleListe: "",
      ouvert: false,
      enCours: false,
      erreur: "",
      message: "",
    };
  },
  computed: {
    token() {
      return this.$store.state.connectionInfo.token;
    },
  },
  watch: {
    idEnregistrement: {
      handler() {
        this.charger();
      },
      immediate: true,
    },
  },
  methods: {
    remplir(favori) {
      this.favori = favori;
      this.note = favori ? favori.note : "";
      this.listesChoisies = favori ? favori.listes.map((l) => l.id) : [];
    },
    charger() {
      retrieveFavoriEnregistrement(this.idEnregistrement, this.token)
        .then((r) => this.remplir(r.data.favori))
        .catch(() => {});
      retrieveListesFavoris(this.token)
        .then((r) => {
          this.listes = r.data.listes;
        })
        .catch(() => {});
    },
    executer(promesse, defaut) {
      this.enCours = true;
      this.erreur = "";
      this.message = "";
      return promesse
        .catch((e) => {
          this.erreur = messageErreur(e, defaut);
        })
        .finally(() => {
          this.enCours = false;
        });
    },
    basculer() {
      if (this.favori) {
        this.executer(deleteFavori(this.favori.id, this.token).then(() => {
          this.remplir(null);
          this.ouvert = false;
        }), "Le favori n'a pas pu être retiré.");
      } else {
        this.executer(addFavori({id_enregistrement: this.idEnregistrement}, this.token).then((r) => {
          this.remplir(r.data.favori);
        }), "Le favori n'a pas pu être ajouté.");
      }
    },
    enregistrer() {
      this.executer(updateFavori(this.favori.id, {note: this.note, listes: this.listesChoisies}, this.token)
        .then((r) => {
          this.remplir(r.data.favori);
          this.message = "Enregistré.";
        }), "Le favori n'a pas pu être enregistré.");
    },
    nouvelleListe() {
      this.executer(createListeFavoris(this.nomNouvelleListe.trim(), this.token).then((r) => {
        this.listes.push(r.data.liste);
        this.listesChoisies.push(r.data.liste.id);
        this.nomNouvelleListe = "";
      }), "La liste n'a pas pu être créée.").then(() => {
        // La nouvelle liste est cochée : on l'enregistre tout de suite.
        if (this.listesChoisies.length) this.enregistrer();
      });
    },
  },
};
</script>
