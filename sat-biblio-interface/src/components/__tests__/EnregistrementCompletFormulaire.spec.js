import {describe, expect, it, vi} from 'vitest'
import {shallowMount} from '@vue/test-utils'
import {createStore} from 'vuex'
import EnregistrementCompletFormulaire from '@/components/enregistrement_complet/EnregistrementCompletFormulaire.vue'
import {BookRecordWithReference} from '@/services/objectManager'
import {rights} from '@/services/rights'

const LIBELLE = "Voir la fiche de l'enregistrement"

function monter({right, connected = true, recordId = 42}) {
  const push = vi.fn()
  const store = createStore({
    state: {connected},
    getters: {isAdmin: () => right === rights.administrateur.index},
  })
  const conteneur = {template: '<div><slot/></div>'}
  const wrapper = shallowMount(EnregistrementCompletFormulaire, {
    props: {recordWithReference: new BookRecordWithReference(), referenceId: 7, recordId, disabled: true},
    global: {
      plugins: [store],
      mocks: {$router: {push}},
      stubs: {
        BContainer: conteneur, BForm: conteneur, BCard: conteneur, BCardHeader: conteneur,
        BCardBody: conteneur, BFormGroup: conteneur, BButton: {template: '<button><slot/></button>'},
      },
    },
  })
  const bouton = wrapper.findAll('button').find((b) => b.text() === LIBELLE)
  return {bouton, push}
}

describe("EnregistrementCompletFormulaire — lien vers la fiche de l'enregistrement", () => {
  it("mène un administrateur à la fiche de l'enregistrement", async () => {
    const {bouton, push} = monter({right: rights.administrateur.index})
    await bouton.trigger('click')
    expect(push).toHaveBeenCalledWith('/enregistrement/lire/42')
  })

  it('est masqué pour un gestionnaire', () => {
    expect(monter({right: rights.gestionnaire.index}).bouton).toBeUndefined()
  })

  it('est masqué hors connexion', () => {
    expect(monter({right: rights.administrateur.index, connected: false}).bouton).toBeUndefined()
  })

  it("est masqué à la création, faute d'enregistrement", () => {
    expect(monter({right: rights.administrateur.index, recordId: null}).bouton).toBeUndefined()
  })
})
