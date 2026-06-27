# Exploitation des bulletins et mémoires de la SAT par traitement automatique du langage

## 1. Contexte et présentation du corpus

### 1.1 La Société Archéologique de Touraine

La Société Archéologique de Touraine (SAT) est une société savante fondée en 1840 à Tours. Sa mission est l'analyse, la conservation et la valorisation du patrimoine historique et archéologique de la Touraine. Elle publie deux types de documents périodiques :

- **Les bulletins** : publication annuelle reprenant les comptes rendus des conférences mensuelles.
- **Les mémoires** : publication monographique consacrée à un thème patrimonial spécifique.

Ces publications constituent un corpus primaire de premier ordre pour l'histoire locale et régionale de la Touraine sur près de deux siècles.

### 1.2 Le corpus numérisé sur Gallica

Les bulletins et mémoires de la SAT ont été numérisés par la Bibliothèque nationale de France (BnF) et mis en ligne sur Gallica, la bibliothèque numérique de la BnF :

- **Collection Gallica** : <https://gallica.bnf.fr/ark:/12148/cb34429572f/date.item>
- **Couverture temporelle numérisée** : à préciser (les éditions disponibles sur Gallica couvrent approximativement le XIXe siècle et une partie du XXe siècle jusqu'en 2010).
- **Volume estimé** : à quantifier (nombre d'éditions, nombre de pages totales, nombre de tokens estimés après océrisation).

> **Note** : La description précise du corpus (plage temporelle exacte, nombre d'éditions, volume en pages et en tokens) est un préalable indispensable à tout travail rigoureux. Ces données doivent être collectées lors de la phase d'acquisition.

Les documents numérisés sont mis à disposition sous deux formes sur Gallica :
- **Images haute résolution** (JPEG, TIFF), accessibles via le protocole IIIF.
- **Textes océrisés** (format ALTO XML), produits automatiquement par la BnF.

---

## 2. Questions de recherche

Ce projet s'articule autour de trois questions de recherche indépendantes mais complémentaires :

1. **QR1 — Post-correction OCR** : Dans quelle mesure un grand modèle de langue (LLM) peut-il améliorer la qualité des transcriptions OCR automatiques produites par la BnF pour les bulletins de la SAT, comparativement à une transcription humaine de référence ?

2. **QR2 — Recherche d'information** : Un système RAG (*Retrieval-Augmented Generation*) appliqué à ce corpus permet-il de répondre à des requêtes en langue naturelle de façon précise et citée, et comment évaluer objectivement la qualité de ces réponses ?

3. **QR3 — Entités nommées** : Les techniques de reconnaissance et de liaison d'entités nommées (NER + EL) permettent-elles de reconstruire automatiquement des tables de publication comparables à celles publiées manuellement par la SAT ?

---

## 3. Pipeline de traitement

### 3.1 Notation

| Symbole | Description |
|---------|-------------|
| **X** | Image d'une page issue de Gallica (source primaire) |
| **A** | Texte océrisé produit automatiquement par Gallica (ALTO XML) |
| **B** | Texte A post-corrigé par un LLM |
| **C** | Texte retranscrit manuellement par un annotateur humain (vérité terrain) |

### 3.2 Acquisition des données (IIIF / ALTO XML)

Les données sources sont récupérées via les API de la BnF :

- **Manifestes IIIF** : chaque document Gallica expose un manifeste IIIF permettant de récupérer les images page par page de façon standardisée et citée.
- **API OCR Gallica** : la BnF met à disposition les textes océrisés (A) au format ALTO XML via <https://api.bnf.fr/fr/node/222>.

L'exploitation de ces API doit être documentée (version, date de collecte, identifiants ARK des documents retenus) afin de garantir la **reproductibilité** du corpus.

### 3.3 Post-correction OCR par LLM (QR1)

Un LLM reçoit en entrée le texte A (extrait de l'ALTO XML) et produit en sortie le texte B post-corrigé. Les paramètres expérimentaux à fixer et documenter sont :

- Le modèle utilisé (nom, version, fournisseur).
- La stratégie de *prompting* (*zero-shot*, *few-shot*, *chain-of-thought*).
- Le découpage du texte en unités de traitement (page, paragraphe) et la gestion des chevauchements.
- Les gardes-fous contre les hallucinations (vérification que B ne contient pas de tokens absents de A).

### 3.4 Recherche d'information par RAG (QR2)

L'architecture RAG envisagée comporte les étapes suivantes :

1. **Indexation** : chunking du corpus (A ou B), vectorisation par un modèle d'embeddings, stockage dans une base vectorielle.
2. **Retrieval** : recherche des passages les plus pertinents par similarité sémantique pour une requête donnée.
3. **Génération** : un LLM produit une réponse ancrée dans les passages récupérés, avec citations des sources (numéro d'édition, page, ARK Gallica).

Le choix du texte en entrée (A vs B) est une variable expérimentale : le bruit OCR peut dégrader les embeddings, ce qui justifie d'évaluer les deux configurations.

### 3.5 Reconnaissance et liaison des entités nommées (QR3)

Le pipeline NER+EL comprend :

1. **NER** : identification dans le corpus des mentions de personnes, lieux et organisations à l'aide d'un modèle pré-entraîné adapté au français historique.
2. **Entity Linking** : liaison des mentions identifiées à des référentiels stables :
   - **data.bnf.fr** (autorités BnF, alignées avec IdRef et VIAF) pour les personnes.
   - **Wikidata** / **GeoNames** pour les lieux.
3. **Validation** : comparaison avec les tables de publication historiques de la SAT (disponibles dans le dépôt [`sat-biblio-referencement`](https://github.com/clemsciences/sat-biblio-referencement)).

---

## 4. Protocole d'évaluation

### 4.1 Évaluation de la post-correction OCR (QR1)

**Constitution du jeu de test :**
- Sélectionner un échantillon stratifié de pages : au minimum **5 pages par édition** tirées aléatoirement (graine fixée et documentée), représentant différentes décennies, types de contenu (texte courant, tableaux, notes de bas de page) et états de conservation.
- La transcription humaine de référence (C) doit être réalisée par au moins **deux annotateurs indépendants** afin de mesurer la variabilité inter-annotateurs (coefficient kappa de Cohen ou accord inter-annotateurs sur le CER).

**Métriques :**
- **CER** (*Character Error Rate*) : taux d'erreur au niveau du caractère, calculé comme la distance de Levenshtein normalisée entre le texte évalué et la vérité terrain. C'est la métrique principale pour l'OCR.
- **WER** (*Word Error Rate*) : taux d'erreur au niveau du mot.
- Les trois comparaisons à mener : CER(A, C), CER(B, C) et CER(A, B).

**Hypothèse à tester** : CER(B, C) < CER(A, C), c'est-à-dire que la post-correction améliore significativement la fidélité au texte de référence.

**Mise en garde** : des travaux récents montrent que les LLM peuvent *dégrader* la qualité de transcription en introduisant des corrections hallucinations, notamment sur des termes rares ou des noms propres historiques. Il est donc indispensable de vérifier que CER(B, C) ≤ CER(A, C) avant tout déploiement.

### 4.2 Évaluation du système RAG (QR2)

**Évaluation automatique :**
- **Faithfulness** : les passages de la réponse sont-ils factuellement ancrés dans les documents récupérés ? (métrique RAGAS)
- **Answer Relevance** : la réponse répond-elle à la question posée ?
- **Context Recall** : les documents pertinents ont-ils été récupérés ?

**Évaluation humaine :**
- Protocole de satisfaction utilisateur sur un jeu de questions de référence constitué en amont par des experts de la SAT, couvrant différents types de requêtes (factuelles, exploratoires, comparatives).

### 4.3 Évaluation NER + Entity Linking (QR3)

- **NER** : précision, rappel et F1-score par type d'entité (PER, LOC, ORG), calculés sur un sous-ensemble annoté manuellement.
- **EL** : taux de liaison correcte vers les référentiels (data.bnf.fr, Wikidata), en distinguant les entités bien liées, non liées (absence dans le référentiel) et mal liées.
- **Comparaison avec les tables historiques** : analyse qualitative des entités présentes dans les tables publiées par la SAT et absentes du résultat automatique, et vice-versa.

---

## 5. Standards et formats

| Standard | Rôle dans le projet |
|----------|---------------------|
| **IIIF** (*International Image Interoperability Framework*) | Accès standardisé aux images Gallica ; chaque page est identifiable et citée via son URI IIIF. |
| **ALTO XML** (*Analyzed Layout and Text Object*) | Format de sortie de l'OCR Gallica ; structure les textes (A) avec la géométrie de la page (blocs, lignes, mots, coordonnées). |
| **TEI-XML** (*Text Encoding Initiative*) | Format cible recommandé pour encoder les transcriptions finales (C, voire B) avec leurs métadonnées éditoriales. |
| **ARK** (*Archival Resource Key*) | Identifiants pérennes BnF à utiliser pour citer les sources primaires dans toute publication ou jeu de données. |

---

## 6. Cadre juridique et éthique

**Droits sur les textes Gallica :**
Les documents numérisés de la SAT dont la date de création est antérieure à 1925 sont dans le domaine public en France. Leur réutilisation non commerciale est libre sous réserve de mention de la source (BnF / Gallica).

**Usage pour l'IA générative :**
La BnF a précisé dans ses [conditions d'utilisation](https://gallica.bnf.fr/accueil/fr/html/conditions-dutilisation-de-gallica) que **l'utilisation des documents et données Gallica dans des projets d'IA impliquant du machine learning ou de l'IA générative est payante et soumise à autorisation**. Avant tout entraînement ou usage systématique de l'OCR Gallica pour *fine-tuner* ou *promter* un LLM, il convient de contacter la BnF : `prestations.numeriques[at]bnf.fr`.

**Données produites :**
Les transcriptions humaines (C) et les annotations NER produites dans ce projet constituent des données de recherche originales. Elles doivent être publiées sous une licence ouverte (par exemple Licence Ouverte / CC-BY 4.0) et déposées dans un entrepôt pérenne (Zenodo, Nakala) avec un DOI.

---

## 7. Travaux connexes

### 7.1 Post-correction OCR par LLM

**Gille et al. (2025) — "Using LLMs for post-OCR correction on historical French texts: A case study using synthetic data"**
*HAL hal-04987584*
Évalue le modèle Llama-3.2-Instruct sur des textes français du XIXe siècle issus de l'ICDAR 2017, en introduisant des erreurs OCR synthétiques via le module *ScrambledText*. Les auteurs montrent que le *fine-tuning* peut paradoxalement augmenter le CER, illustrant la difficulté des corrections au niveau du caractère. Référence méthodologique directe pour QR1.

**Arxiv 2502.01205 — "OCR Error Post-Correction with LLMs in Historical Documents: No Free Lunches"**
Méta-analyse montrant que les LLM ne corrigent pas uniformément l'OCR : ils peuvent corriger des erreurs fréquentes tout en introduisant des hallucinations sur des termes rares. Met en garde contre une adoption naïve sans protocole d'évaluation rigoureux.

**Arxiv 2504.00414 — "Multimodal LLMs for OCR, OCR Post-Correction, and Named Entity Recognition in Historical Documents"**
Évalue des LLM multimodaux (Gemini, Qwen) sur des documents patrimoniaux. Constate que ces modèles surpassent l'OCR traditionnel mais exhibent un phénomène d'*over-historicisation* (introduction de formes archaïques inexistantes). La post-correction par LLM texte-seul a dégradé les performances dans leurs expériences.

**ACL 2024 — "Leveraging LLMs for Post-OCR Correction of Historical Newspapers"**
*ACL Anthology lt4hala-1.14*
Applique la post-correction LLM à des journaux historiques multilingues (français, anglais, allemand, italien). Montre que la prise en compte du contexte global (modèles de type Transformer) permet des substitutions de mots de qualité comparable à un lecteur humain.

**Arxiv 2510.06743 — "Evaluating LLMs for Historical Document OCR: A Methodological Framework for Digital Humanities"**
Propose un cadre méthodologique complet pour évaluer les LLM sur des tâches OCR en contexte de sciences humaines et sociales. Décrit les protocoles d'échantillonnage, le calcul du CER/WER et les limites de ces métriques pour les documents de mise en page complexe. Lecture recommandée avant de concevoir le protocole d'évaluation de QR1.

### 7.2 Transcription automatique et vérité terrain

**HTR-United / CREMMA**
*<https://github.com/HTR-United>*
Initiative fédérant des corpus de vérité terrain pour l'entraînement de modèles HTR (*Handwritten Text Recognition*) sur des manuscrits français médiévaux, modernes et du XIXe siècle. Le projet CREMMA fournit des données segmentées et transcrites (format ALTO, eScriptorium/Kraken) qui constituent un référentiel de bonnes pratiques pour la constitution de vérité terrain (C dans notre protocole). Le dépôt *cremma-medieval* couvre les XIIe–XVe siècles ; *CREMMA Manuscrits du 19e* est plus directement comparable à notre corpus.

### 7.3 Reconnaissance des entités nommées

**Ardanuy et al. (2022) — "A Benchmark of Named Entity Recognition Approaches in Historical Documents: Application to 19th Century French Directories"**
*Springer / Document Analysis Systems 2022*
Compare CRF, spaCy, CamemBERT et Flair sur des annuaires français du XIXe siècle — typologiquement proches des bulletins de la SAT. Montre que les modèles Transformer surpassent les approches classiques même sur des textes bruités par l'OCR. Référence méthodologique directe pour QR3.

**Arxiv 2506.02872 — "Token and Span Classification for Entity Recognition in French Historical Encyclopedias"**
Applique la NER à l'*Encyclopédie* de Diderot et d'Alembert à l'aide de CamemBERT. Traite des défis spécifiques au français du XVIIIe siècle (orthographe non normalisée, entités imbriquées). Illustre les adaptations nécessaires pour un corpus patrimonial français.

**Modèle `camembert-classical-fr-ner` (HuggingFace)**
*<https://huggingface.co/pjox/camembert-classical-fr-ner>*
Modèle CamemBERT *fine-tuné* sur le corpus FreEMNER (français de l'époque moderne). Point de départ technique recommandé pour l'étape NER du projet.

### 7.4 Liaison des entités nommées (Entity Linking)

**Arxiv 2505.03473 — "Evaluation of LLMs on Long-tail Entity Linking in Historical Documents"**
Évalue la capacité des LLM à lier des entités rares (longue traîne) à Wikidata dans des textes historiques. Montre des limites importantes sur les entités peu représentées dans les données d'entraînement du LLM — cas fréquent pour les personnalités locales tourangelles.

**Arxiv — "Linking Named Entities in Diderot's Encyclopédie to Wikidata"**
Lie plus de 10 300 entrées de l'*Encyclopédie* à des identifiants Wikidata, créant un graphe de connaissances patrimonial. Démontre la faisabilité du liage pour un corpus encyclopédique français du XVIIIe siècle.

### 7.5 Recherche d'information par RAG

**Ehrmann et al. (2024) — "Topic-RAG for historical newspapers: Enhancing information retrieval in humanities research"**
*Computational Humanities Research, Cambridge Core*
Applique un RAG thématique au corpus *Impresso* de presse historique suisse (1971-1986). Montre que le RAG permet aux chercheurs d'obtenir des réponses précises et contextualisées, mais que les questions larges conduisent à des réponses incomplètes. Référence méthodologique directe pour QR2.

**ACM/IEEE JCDL 2024 — "Retrieval Augmented Generation for Historical Newspapers"**
Évalue des architectures RAG sur des collections patrimoniales numérisées. Souligne que les performances sont critiquement dépendantes de la qualité du texte en entrée : le bruit OCR dégrade le *retrieval* sémantique, ce qui plaide pour utiliser le texte post-corrigé (B) comme base d'indexation.

### 7.6 Métriques d'évaluation OCR

**Arxiv 2603.25761 — "A Survey of OCR Evaluation Methods and Metrics and the Invisibility of Historical Documents"**
Revue systématique des métriques d'évaluation OCR. Montre que le CER et le WER (basés sur la distance de Levenshtein) sont quasi universellement utilisés mais réduisent la fidélité documentaire à une simple distance de chaîne, ignorant la structure de la page. Recommande des métriques complémentaires pour les documents de mise en page complexe.

**OCR-D Quality Assurance**
*<https://ocr-d.de/en/spec/ocrd_eval.html>*
Spécifications du consortium allemand OCR-D pour l'assurance qualité des pipelines OCR sur des imprimés historiques. Propose un protocole de calcul CER/WER standardisé utilisé comme référence dans plusieurs projets patrimoniaux européens.

---

## 8. Glossaire

| Terme | Définition |
|-------|-----------|
| **ALTO XML** | Format XML décrivant la mise en page et le contenu textuel d'une page numérisée, produit par les logiciels d'OCR. |
| **ARK** | *Archival Resource Key* : schéma d'identifiant pérenne utilisé par la BnF pour identifier ses documents. |
| **CER** | *Character Error Rate* : taux d'erreur au niveau du caractère, calculé par distance de Levenshtein normalisée. |
| **EL** | *Entity Linking* : tâche consistant à lier une mention textuelle à une entrée d'un référentiel (Wikidata, IdRef…). |
| **HTR** | *Handwritten Text Recognition* : reconnaissance automatique de l'écriture manuscrite. |
| **IIIF** | *International Image Interoperability Framework* : protocole standardisé pour diffuser et citer des images patrimoniales. |
| **LLM** | *Large Language Model* : grand modèle de langue entraîné sur de vastes corpus textuels. |
| **NER** | *Named Entity Recognition* : tâche d'identification et de classification des entités nommées (personnes, lieux, organisations) dans un texte. |
| **OCR** | *Optical Character Recognition* : océrisation — reconnaissance automatique du texte dans une image. |
| **RAG** | *Retrieval-Augmented Generation* : architecture combinant une recherche documentaire et un LLM génératif pour répondre à des requêtes ancrées dans un corpus. |
| **TEI** | *Text Encoding Initiative* : standard XML pour l'encodage scientifique des textes patrimoniaux. |
| **WER** | *Word Error Rate* : taux d'erreur au niveau du mot, calculé par distance de Levenshtein normalisée sur les séquences de mots. |
