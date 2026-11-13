import { describe, it, expect } from 'vitest'
import { surlignerExtrait, citerExtrait, libelleSiecle, echapperHtml } from '../bulletins.js'

describe('surlignerExtrait', () => {
  it('convertit les balises neutres en <mark>', () => {
    expect(surlignerExtrait('une «««poterne»»» de Tours'))
      .toBe('une <mark>poterne</mark> de Tours')
  })

  it("échappe le HTML du texte océrisé avant de surligner", () => {
    expect(surlignerExtrait('<script>alert(1)</script> «««x»»»'))
      .toBe('&lt;script&gt;alert(1)&lt;/script&gt; <mark>x</mark>')
  })

  it('accepte un extrait vide', () => {
    expect(surlignerExtrait(undefined)).toBe('')
  })
})

describe('citerExtrait', () => {
  const citation = 'Bulletin de la Société archéologique de Touraine, t. XX, 1915, p. 39.'

  it('encadre le passage de guillemets et le fait suivre de la référence', () => {
    expect(citerExtrait('  une poterne\n de Cæsarodunum ', citation))
      .toBe(`« une poterne de Cæsarodunum », ${citation}`)
  })

  it('retire les guillemets déjà présents dans la sélection', () => {
    expect(citerExtrait('« déjà cité »', citation)).toBe(`« déjà cité », ${citation}`)
  })

  it('renvoie la citation seule si la sélection est vide', () => {
    expect(citerExtrait('   ', citation)).toBe(citation)
  })
})

describe('libelleSiecle', () => {
  it('rend le siècle en chiffres romains', () => {
    expect(libelleSiecle(17)).toBe('XVIIe siècle')
    expect(libelleSiecle(1)).toBe('Ier siècle')
  })
})

describe('echapperHtml', () => {
  it('échappe les caractères sensibles', () => {
    expect(echapperHtml('a & b < c')).toBe('a &amp; b &lt; c')
  })
})
