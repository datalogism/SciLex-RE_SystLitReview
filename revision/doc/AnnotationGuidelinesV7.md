# SciLEx RE SLR — Annotation Guideline V7 (retrieval edition)

Source: *SciLEx RE SLR — Annotation Guidelines V7* (12 Nov 2026) and the companion grid
*SciLEx RE Annotation Grid V7*. This edition is written for automatic annotation:

- Everything before the first `## <TAG>` heading is the **general part**, sent with every
  question. It is kept short.
- Each `## <TAG>` section is **self-contained**, sent only with that TAG. It repeats the
  special values and bins it needs, so it never relies on another section.
- Human process parts of the original guide (workflow, Zotero conventions, changelog,
  V6→V7 migration) are left out. They do not help to read a paper.

## General conventions

**Paper types.** S = survey, D = dataset paper, M = model paper. A paper presenting both a
model and a dataset is annotated twice, once as D and once as M. Each TAG section starts
with *Applies to*. If the paper type is not listed there, the answer is `NA`.

**What a dimension describes, per type.**
- D: the released resource (gold labels, text, splits).
- M: what the model is evaluated on and what it outputs (not what is only in its training data).
- S: the scope the survey reviews (the tasks, languages, domains, models and datasets it
  covers). *This reading of S for the common dimensions is an interpretation added for
  automatic annotation, to be confirmed by the team.*

**Values.**
- Use only the values listed under *Allowed values*. Write them exactly as listed
  (UpperCamelCase, no spaces: `LabelLinked`, `SciBERT`, `ReTACRED`).
- *Multi* = give every value that applies. *Single* = exactly one value.
- *Binary* = `1` or `0`. *Graded* = one of the ordered levels given.
- If a needed value is not in the list, answer `Other` only where it is allowed. Otherwise
  give the closest value and say in the justification that a new value is proposed.

**Special values.**
| Value | Meaning | Use when |
|---|---|---|
| `NSP` | Not specified | The dimension applies, but the paper and its released material do not say. |
| `NA` | Not applicable | The dimension does not apply to this paper or paper type. |
| default | The dimension's *Default* | The rule says the default holds (e.g. `0` = nothing reported). |

Never answer `NSP` when the paper states the answer. Never answer `NA` just because the
answer is hard to find. `NSP` and `NA` are counted separately.

**Order-of-magnitude bins** (all `NB_*` dimensions except `NB_DATASET`). Half-open bins on
the exact count n: `1e0` = 1 ≤ n < 10, `1e1` = 10 ≤ n < 100, `1e2` = 100 ≤ n < 1,000,
`1e3` = 1,000 ≤ n < 10,000, and so on. Give the exact count in the justification when the
paper states it; the bin is derived from it.

**Evidence.** Every value other than the default needs a verbatim quote from the paper
and its location (section, table, page, or the URL of the released data or code). The
justification is one short sentence.

**Where to look, in order.** (1) The paper: abstract, introduction, data and experiment
sections, appendix. (2) The released data, data card or repository README. (3) The
PapersWithCode record. A value found only in (2) or (3) is valid; say where it came from.

---

## SCREEN

**Group:** Screening · **Applies to:** S, D, M · **Cardinality:** Single · **Default:** none
**Allowed values:** `Auto`, `Manual`

How the inclusion or exclusion decision for this paper was made: by a SciLEx rule (`Auto`)
or by a person (`Manual`).

**Not answerable from the paper text.** This is review process metadata recorded by the
review team. Answer `NSP` with the justification "screening metadata, not in the paper".

## EXCLUSION

**Group:** Screening · **Applies to:** S, D, M · **Cardinality:** Single · **Default:** `NA`
**Allowed values:** `C1-Period`, `C2-Coherence`, `C3-Language`, `C4-Access`,
`C5-NotPeerReviewed`, `C6-NoDOI`, `C7-Duplicate`, `IF-Venue`, `IF-Citation`,
`IF-DatasetReuse`, `IF-SurveyImpact`
**V6 name:** `EXCLUDED` (with no reason)

Reason code of an excluded paper; always paired with the tag `EXCLUDED`. Criteria C1–C7 are
the eligibility criteria of the review (period, topic coherence, language, access, peer
review, DOI, duplicate); IF-* are the impact filters.

**Mostly not answerable from the paper text.** It is a screening decision. Answer `NA` for
a paper that is being annotated (it was included). Only flag `C3-Language` (not in English)
or `C4-Access` (full text not available) if the text you were given shows it.

## INCLUSION_EXCEPTION

**Group:** Screening · **Applies to:** S, D, M · **Cardinality:** Multi · **Default:** `NA`
**Allowed values:** `C1` … `C7`, `IF1` … `IF5`

A criterion that was overridden to keep the paper, e.g. a dataset published before 2019
kept because it is still widely reused. Needs a one-line justification.

**Not answerable from the paper text.** Screening metadata. Answer `NA` unless told otherwise.

## TASK

**Group:** Common · **Applies to:** S, D, M · **Cardinality:** Multi · **Default:** none
**V6 values replaced:** RelExtract, EndToEndRE → `RE`; RelClassif → `RC`;
RelationIdentification → `RI`; EntityLinking → `EL`; EntityTyping → `ET`; Coref → `CR`;
NLU retired.

**Question.** D: which tasks have gold labels in the release? M: on which tasks is the
model evaluated? (Tasks present only in the training data are not tagged.) S: which tasks
does the survey cover?

**Allowed values** (definitions from the article, Sec. 2.2):
| Value | Task | Input → output |
|---|---|---|
| `MD` | Mention detection | text → spans |
| `ET` | Entity typing | text + span → class |
| `NER` | Named entity recognition = MD + ET | text → typed spans |
| `ED` | Entity disambiguation | text + span → KG entity or NIL |
| `EL` | Entity linking, end-to-end = MD + ED | text → (span, KG entity) |
| `CR` | Coreference resolution | text → mention clusters |
| `RI` | Relation identification | text + ordered mention pair → yes/no |
| `RC` | Relation classification | text + mention pair → relation type (incl. no_relation) |
| `RE` | End-to-end relation extraction = MD + RI + RC | text → triples |
| `OpenRE` | Open relation extraction | text → triples with textual predicates |
| `NaryRE` | Hyper-relational / n-ary extraction | text → triples + qualifiers |
| `SlotFilling` | Subject and relation given, object extracted | text + (s, r) → o |
| `G2T` | Graph-to-text (inverse task) | triples → text |
| `EventExtraction` | Event triggers and arguments | text → events |
| `EvidenceExtraction` | Sentences supporting a predicted relation | text + triple → sentence ids |
| `QA`, `MRC`, `Other` | Related tasks; `Other` needs a justification | — |

**Subsumption rule** (tag the implied subtasks too):
- `RE` ⇒ also tag `RC` and `RI`. Also tag `MD` (or `NER` if entity types are annotated)
  when gold entity spans are released.
- `RC` ⇒ also tag `RI` when negative pairs (no_relation, NOTA) are present.
- `NER` ⇒ `MD` and `ET` are implied and **not** tagged separately.
- `EL` ⇒ `ED` is implied and **not** tagged separately.

For a dataset the test is "does the release contain gold labels for this task?" (REBEL
releases entity mentions → `MD`; REDFm releases entity types → `NER`).

**Decision tree: RC or RE?**
1. At evaluation time, are the gold entity mentions given to the system as input?
   - Yes, a single pair is given → `RC` (TACRED, TACREV, Re-TACRED, SemEval-2010 Task 8, FewRel).
   - Yes, all mentions of the document are given and the system must find the related
     pairs → `RC` + `RI` (DocRED in its standard setting).
   - No, the system must find the mentions → `RE` (CoNLL04, ACE05 joint, NYT, WebNLG, REBEL).
2. Is the predicate a free text span rather than a label from a fixed inventory? → add `OpenRE`.
3. Are qualifiers (time, place, role) extracted with the triple? → add `NaryRE` (HyperRED).

A dataset supporting several settings gets the union (DocRED is used both with gold
entities and end-to-end). A model paper records only the setting it evaluates.

**Borderline examples.**
- FewRel → `RC`; FewRel 2.0 → `RC` + `RI` (it has NOTA). Neither is `RE`.
- WebNLG → `RE` and `G2T` (dual dataset).
- TACRED → `RC` + `RI` (no_relation is a label). Not `RE`, even though its title says
  "relation extraction".
- A model tested on DocRED (gold entities) and on an end-to-end variant → `RC`, `RI`, `RE`.

## LANG

**Group:** Common · **Applies to:** S, D, M · **Cardinality:** Multi · **Default:** none
**Allowed values:** `English`, `Chinese`, `Arabic`, `Spanish`, `French`, `German`,
`Italian`, `Russian`, `Dutch`, `Portuguese`, … (any language name in English,
UpperCamelCase); `Multi` (only above 5 languages)

Every natural language of the annotated text (D) or of the evaluation data (M). For S, the
languages of the resources the survey covers.

- List each language as its own value.
- `Multi` only when **more than 5** languages are covered; give the exact count in the
  justification.
- Translated data counts as its target language (also see LANG_ORIGIN).
- Not the language the paper is written in.

## LANG_ORIGIN

**Group:** Common · **Applies to:** D, M · **Cardinality:** Single · **Default:** `Native`
**Allowed values:** `Native`, `Translated`

`Translated` = non-English text produced by (machine) translation of an English resource
(e.g. MultiCrossRE). Otherwise `Native`. For S: `NA`.

## DOMAIN

**Group:** Common · **Applies to:** S, D, M · **Cardinality:** Multi, **at most 2 values**
· **Default:** none
**Allowed values:** `Encyclopedic`, `News`, `Biomedical`, `Scientific`, `Legal`, `Finance`,
`Cybersecurity`, `Conversational`, `Web`, `General`

The domain of the **text content**, not of the knowledge base it is aligned with.

- `General` = the paper claims domain independence **and** evaluates on 3 or more domains.
  `General` is used alone, not with other domain values.
- A resource covering exactly 2 domains gets both values. Never more than 2 values.
- Biology, chemistry, clinical and drug texts → `Biomedical` (V6 Bio, Medical, BioMedical
  merged). Computer-science and other research articles → `Scientific`.
- Borderline: Wikipedia biographies → `Encyclopedic`; NYT aligned with Freebase → `News`;
  ACE (newswire + broadcast + conversational) → `News`, `Conversational`.

## TEXT_SOURCE

**Group:** Common · **Applies to:** S, D · **Cardinality:** Multi · **Default:** none
**Allowed values:** `Wikipedia`, `NYT`, `PubMed`, `Reuters`, `DeutscheWelle`, `LDC`,
`ScholarlyPapers`, `Web`, `Twitter`, `TextBook`, `Other`
**V6 name:** `SOURCE` (split into TEXT_SOURCE and KB_SOURCE)

Where the text of the dataset comes from. For S, tag only when the survey focuses on one
source. For M: `NA`. A knowledge base (Wikidata, Freebase…) is never a text source; see
KB_SOURCE.
`ScholarlyPapers` (added 2026-11-19): abstracts or full texts of scientific articles outside
PubMed (e.g. ACL Anthology, AI conference proceedings, Papers with Code); biomedical abstracts
stay `PubMed`.

## KB_SOURCE

**Group:** Common · **Applies to:** S, D · **Cardinality:** Multi · **Default:** `None`
**Allowed values:** `Wikidata`, `DBpedia`, `Freebase`, `YAGO`, `UMLS`, `MeSH`,
`DiffbotKG`, `None`
**V6 name:** `SOURCE` (split)

The knowledge base that provides or aligns the gold triples. `None` when the triples were
annotated without a KB. For S, tag only when the survey focuses on one source. For M: `NA`.
A KB used for alignment is a KB_SOURCE, not a dataset.

## DERIVED_FROM

**Group:** Common · **Applies to:** D · **Cardinality:** Multi · **Default:** `NA`
**Allowed values:** canonical, version-explicit dataset names (e.g. `TACRED`, `TACREV`,
`ReTACRED`, `DocRED`, `ReDocRED`, `NYT10`, `WebNLG2017`)

The dataset(s) this dataset extends, corrects or translates. Example: Re-TACRED →
`TACRED`. Feeds the dataset family trees. `NA` for a dataset built from scratch, and for S, M.

## GRANULARITY

**Group:** Common · **Applies to:** S, D, M · **Cardinality:** Single · **Default:** none
**Allowed values:** `Sentence`, `Document`, `CrossDocument`, `Both`
**V6 values:** Sentences → `Sentence`

The span of text in which the evidence for one relation may lie.
- `Sentence`: every relation is supported within one sentence, **even if whole documents
  are supplied**.
- `Document`: relations may need evidence spanning sentences (cross-sentence, multi-hop).
- `CrossDocument`: evidence spans several documents (e.g. CodRED).
- `Both`: the resource explicitly provides separate sentence-level and document-level
  splits or settings.

Borderline: HyperRED → `Sentence` (n-ary, but within one sentence). REBEL ships Wikipedia
abstracts but its triples are sentence-aligned → `Sentence`.

## MANUAL_ANNOTATION

**Group:** Common · **Applies to:** D, M · **Cardinality:** Single · **Default:** `0`
**Allowed values:** `Full`, `Partial`, `0`
**V6 name:** `MANUALANNOTATION` (1 → `Full`)

- `Full`: every gold label was produced or verified by humans.
- `Partial`: humans annotated or corrected a subset (typically the test set, or a sample
  used to estimate noise).
- `0`: no manual annotation.

For M, tag only when the model paper itself annotated data. For S: `NA`.

## SUPERVISION_SOURCE

**Group:** Common · **Applies to:** D, M · **Cardinality:** Multi · **Default:** none
**Allowed values:** `Manual`, `DistantSupervision`, `Synthetic`, `Crowdsourced`,
`ModelPredicted`
**V6 names:** `SYNTHGENERATION_BIN`, `LEARNINGMETHOD:Distant`

How the gold labels were obtained.
- `Synthetic` = text generated from triples or templates.
- `ModelPredicted` = silver labels from a tool or model.
- Distant supervision is a label source, not synthesis: NYT10 → `DistantSupervision`;
  SynthIE, WDV → `Synthetic`.

For S: `NA`.

## NB_DATASET

**Group:** Common · **Applies to:** S, M · **Cardinality:** Single · **Type:** exact integer
· **Default:** none
**Allowed values:** `1`, `2`, `3`, … (an exact integer, **not** a bin), `NSP`
**V6 name:** `NBDATASET` (V6 used bins such as 10^1)

The number of distinct datasets evaluated on (M) or reviewed (S). Dataset versions count
separately (TACRED and Re-TACRED are 2). For S, count the datasets the survey describes or
lists (e.g. rows of its dataset table). Give the list or its source table in the
justification. For D: `NA`.

## NB_MODEL

**Group:** Common · **Applies to:** S · **Cardinality:** Single · **Type:** order-of-magnitude
bin · **Default:** `NSP`
**Allowed values:** `1e0`, `1e1`, `1e2`, `1e3`, `NA`, `NSP`
**V6 name:** `NBMODEL`

The number of distinct models compared or reviewed by the survey. Half-open bins on the
exact count n: `1e0` = 1 ≤ n < 10, `1e1` = 10 ≤ n < 100, `1e2` = 100 ≤ n < 1,000,
`1e3` = 1,000 ≤ n < 10,000. Give the exact count (or how it was counted) in the
justification. For D, M: `NA`.

## OBJECT_GROUNDING

**Group:** Dataset · **Applies to:** D, M · **Cardinality:** Single (the highest level
reached) · **Default:** none
**Allowed values** (highest to lowest): `IRI`, `KBID`, `LabelLinked`, `String`
**V6 name:** `OBJECTPROPERTIES_BIN` (agreement was poor in V6)

How the entities in the gold triples (D) or in the model output (M) are identified. Check
the **released data or example outputs**, not the paper's wording.
| Value | Rule | Example (verify against each release) |
|---|---|---|
| `IRI` | Full IRIs in the data (`http://www.wikidata.org/entity/Q90`) | T-REx |
| `KBID` | KB identifiers without namespace (`Q90`, `m.05qtj`) | REBEL release (Wikidata QIDs) |
| `LabelLinked` | Surface labels that map one-to-one to KB entities (canonical names or a mapping file) | GenIE output (canonical Wikidata names) |
| `String` | Surface strings only, no KB mapping | CoNLL04, SemEval-2010 Task 8, TACRED |

For S: `NA`. Relations are graded on the same scale in RELATION_GROUNDING.

## RELATION_GROUNDING

**Group:** Dataset · **Applies to:** D, M · **Cardinality:** Single (highest level) ·
**Default:** none
**Allowed values:** `IRI`, `KBID`, `LabelLinked`, `String`

How relation labels are identified, on the same scale as OBJECT_GROUNDING:
- `wdt:P19` → `IRI`
- `P19` → `KBID`
- `place_of_birth` with a published mapping to a KB property → `LabelLinked`
- `per:city_of_birth` (no mapping) → `String`

Check the released data, not the paper's wording. For S: `NA`.

## DATATYPE_PROP

**Group:** Dataset · **Applies to:** D, M · **Cardinality:** Multi · **Default:** none
**Allowed values:** `String`, `Date`, `Number`, `Quantity`, `Boolean`, `None`
**V6 name:** `DATATYPEPROP` (V6 `Values` → `Number`)

The datatypes of literal objects. Tag a datatype only if at least one relation has an object
of that type. `Quantity` = number + unit. A date stored as a Wikidata item is still `Date`.
`None` = object properties only (every object is an entity). For S: `NA`.

## NEGATIVE_EXAMPLES

**Group:** Dataset · **Applies to:** D, M · **Cardinality:** Single · **Default:** `0`
**Allowed values:** `ExplicitLabel`, `ImplicitPairs`, `0`
**V6 name:** `USENEGATIVEEXAMPLE_BIN`

- `ExplicitLabel`: a no_relation / NOTA label is annotated (TACRED, FewRel 2.0).
- `ImplicitPairs`: unlabelled entity pairs are treated as negatives.
- `0`: no negatives.

For S: `NA`.

## DATASET_SPLIT

**Group:** Dataset · **Applies to:** D, M · **Cardinality:** Single · **Default:** `NSP`
**Allowed values:** `Random`, `Temporal`, `ByDocument`, `ByRelation`, `ByDomain`,
`Stratified`, `ManualTest`, `Predefined`
**V6 name:** `DATASETSPLIT` (AnnotatedData → `ManualTest`; TimeSelection → `Temporal`)

How train/dev/test were separated.
- `ByRelation` = disjoint relation sets between splits (zero-shot setting).
- `ManualTest` = test set manually annotated, training set distantly supervised.
- `Predefined` = **M only**: the model uses the official split of the dataset.

For S: `NA`.

## SELECTION_METHOD

**Group:** Dataset · **Applies to:** D · **Cardinality:** Multi · **Default:** `NSP`
**Allowed values:** `Random`, `KBAlignment`, `QualityFilter`, `TopicFilter`, `TimeWindow`,
`ChallengeSampling`
**V6 name:** `SELECTIONMETHOD` (V6 Automatic/Manual values were inconsistent)

How documents or sentences entered the dataset. For S, M: `NA`.

## NER_TOOL

**Group:** Dataset · **Applies to:** D · **Cardinality:** Multi · **Default:** `None`
**Allowed values:** `SpaCy`, `StanfordNER`, `CoreNLP`, `Stanza`, `DBpediaSpotlight`,
`Wikilinks`, `TexSmart`, `Manual`, `None`
**V6 name:** `USE_NER`

The tool used to detect entities while building the dataset. `Manual` = humans marked the
entities. For S, M: `NA`.

## TAGGING_SCHEME

**Group:** Dataset · **Applies to:** D · **Cardinality:** Single · **Default:** `NSP`
**Allowed values:** `BIO`, `BIOES`, `Span`, `TokenIndex`, `None`

How entity mentions are encoded in the release. `Span` = start/end offsets. `None` = no
mention annotation. If mentions overlap or nest, also see NESTED_ENTITIES. For S, M: `NA`.

## NESTED_ENTITIES

**Group:** Dataset · **Applies to:** D · **Cardinality:** Binary · **Default:** `0`
**Allowed values:** `1`, `0`

`1` when overlapping or nested entity mentions are annotated (not possible with plain BIO).
For S, M: `NA`.

## ENTITY_OFFSETS

**Group:** Dataset · **Applies to:** D · **Cardinality:** Single · **Default:** `0`
**Allowed values:** `Char`, `Token`, `0`

Whether entity positions are given: `Char` = character offsets; `Token` = token indices;
`0` = entities given only as strings, so they must be searched for in the text.
For S, M: `NA`.

## DATASET_CREATED

**Group:** Dataset · **Applies to:** D, M · **Cardinality:** Multi · **Default:** `NA`
**Allowed values:** canonical, version-explicit dataset names (e.g. `TACRED`, `ReTACRED`,
`DocRED`, `ReDocRED`, `WebNLG2020`)

A dataset introduced by this paper, also when a model paper releases one. Use the name the
paper gives it, written in the canonical style. `NA` if the paper introduces no dataset.
For S: `NA` (a survey that only lists datasets creates none).

## NB_DOC

**Group:** Dataset · **Applies to:** D (mandatory), M (optional) · **Cardinality:** Single
· **Type:** order-of-magnitude bin · **Default:** `NSP`
**Allowed values:** `1e0` … `1e9`, `NA`, `NSP`
**V6 name:** `NBDOC`

Number of documents in all splits. `NA` if the dataset has no document unit. Half-open bins
on the exact count n: `1e0` = 1 ≤ n < 10, `1e1` = 10 ≤ n < 100, `1e2` = 100 ≤ n < 1,000,
and so on. Give the exact count in the justification. For S: `NA`.

## NB_SENT

**Group:** Dataset · **Applies to:** D (mandatory), M (optional) · **Cardinality:** Single
· **Type:** order-of-magnitude bin · **Default:** `NSP`
**Allowed values:** `1e0` … `1e9`, `NA`, `NSP`
**V6 name:** `NBSENT`

Number of sentences (or instances) in all splits. For sentence-level instance datasets
(TACRED), count the instances. Half-open bins on the exact count n: `1e0` = 1 ≤ n < 10,
`1e1` = 10 ≤ n < 100, `1e2` = 100 ≤ n < 1,000, and so on. `NA` when there is no sentence
count for a document-level dataset. For S: `NA`.

## NB_TRIPLES

**Group:** Dataset · **Applies to:** D (mandatory), M (optional) · **Cardinality:** Single
· **Type:** order-of-magnitude bin · **Default:** `NSP`
**Allowed values:** `1e0` … `1e9`, `NA`, `NSP`
**V6 name:** `NBTRIPLES`

Number of gold relation instances in all splits. Count occurrences, not unique facts.
Exclude no_relation. Half-open bins on the exact count n: `1e0` = 1 ≤ n < 10,
`1e1` = 10 ≤ n < 100, `1e2` = 100 ≤ n < 1,000, and so on. For S: `NA`.

## NB_ENTITY

**Group:** Dataset · **Applies to:** D (mandatory), M (optional) · **Cardinality:** Single
· **Type:** order-of-magnitude bin · **Default:** `NSP`
**Allowed values:** `1e0` … `1e9`, `NA`, `NSP`
**V6 name:** `NBENTITY`

Number of **unique entities**, not mentions. `NSP` if only mention counts are given; put
the mention count in the justification. Half-open bins on the exact count n:
`1e0` = 1 ≤ n < 10, `1e1` = 10 ≤ n < 100, `1e2` = 100 ≤ n < 1,000, and so on. For S: `NA`.

## NB_ENTITY_TYPE

**Group:** Dataset · **Applies to:** D (mandatory), M (optional) · **Cardinality:** Single
· **Type:** order-of-magnitude bin · **Default:** `NSP`
**Allowed values:** `1e0` … `1e9`, `NA`, `NSP`
**V6 name:** `NBTYPEENTITY` (agreement was poor in V6)

Number of entity classes in the dataset's **annotation scheme**, not the classes of the
underlying KB. Half-open bins on the exact count n: `1e0` = 1 ≤ n < 10,
`1e1` = 10 ≤ n < 100, `1e2` = 100 ≤ n < 1,000. For S: `NA`.

## NB_REL_TYPE

**Group:** Dataset · **Applies to:** D (mandatory), M (optional) · **Cardinality:** Single
· **Type:** order-of-magnitude bin · **Default:** `NSP`
**Allowed values:** `1e0` … `1e9`, `NA`, `NSP`
**V6 name:** `NBTYPEREL`

Number of relation types, **excluding** no_relation and NOTA (TACRED has 41 relation types
+ no_relation → 41 → `1e1`). Half-open bins on the exact count n: `1e0` = 1 ≤ n < 10,
`1e1` = 10 ≤ n < 100, `1e2` = 100 ≤ n < 1,000. For S: `NA`.

## BACKBONE_FAMILY

**Group:** Model · **Applies to:** S, M · **Cardinality:** Multi · **Default:** none
**Allowed values:** `EncoderOnly`, `EncoderDecoder`, `DecoderOnly`, `NonTransformer`
**V6 name:** `ARCHI` values Encoder, Encoder-Decoder, Decoder, Transformer

The family of the model **doing the extraction**, not of auxiliary models (a GPT used only
to generate training data goes to LLM_ROLE).
- `EncoderOnly`: BERT, RoBERTa, SpanBERT, LUKE…
- `EncoderDecoder`: BART, T5, FlanT5…
- `DecoderOnly`: GPT, LLaMA, Vicuna…
- `NonTransformer`: embeddings + RNN/CNN/GNN, with no pre-trained Transformer.

Encoder-only models can do full extraction (span-based joint models such as PURE or
SpERT); do not infer `RC` from `EncoderOnly`. "Transformer" alone is not a value: decide
which family. For S, tag the families of the approaches the survey reviews. For D: `NA`.

## ARCHI_COMPONENT

**Group:** Model · **Applies to:** S, M · **Cardinality:** Multi · **Default:** none
**V6 name:** `ARCHI` (other values; EntittyEmbed → `EntityEmbedding`, CharacterEmbed →
`CharEmbedding`)
**Allowed values**, grouped:
- Text sequence: `CNN`, `PCNN`, `RNN`, `LSTM`, `BiLSTM`, `GRU`, `Attention`, `CRF`,
  `PointerNetwork`, `UNet`, `MLPHead`
- Graph: `GCN`, `RGCN`, `GAT`, `GraphTransformer`
- Representation: `EntityMarkers`, `EntityEmbedding`, `RelationEmbedding`,
  `CharEmbedding`, `PositionEmbedding`
- Other: `GAN`, `SiameseNetwork`, `PrototypeNetwork`, `RuleSystem`, `SVM`, `KNN`

Task-specific components added on top of, or instead of, a backbone. Do **not** tag
Transformer, Encoder or Encoder-Decoder here: that is BACKBONE_FAMILY. A generic "GNN"
must be resolved to the specific graph component (`GCN`, `RGCN`, `GAT`,
`GraphTransformer`). For S, tag the components of the approaches reviewed. For D: `NA`.

## PTM

**Group:** Model · **Applies to:** S, D, M · **Cardinality:** Multi · **Default:** `None`
**Allowed values:** `BERT`, `RoBERTa`, `SciBERT`, `BioBERT`, `PubMedBERT`, `SpanBERT`,
`LUKE`, `ALBERT`, `DeBERTa`, `ERNIE`, `BART`, `mBART`, `T5`, `mT5`, `FlanT5`, `GLM`,
`GPT2`, `GPT3`, `GPT3.5`, `GPT4`, `LLaMA`, `Vicuna`, `GloVe`, `Word2Vec`, `ELMo`,
`TransE`, … (case variants merged: Scibert → `SciBERT`)

Pre-trained models or static embeddings whose weights are reused.
- D: the model used to build the dataset (e.g. T5 in WDV).
- M: the pre-trained weights the model starts from.
- S: the pre-trained models the survey reviews or evaluates.
- A **fine-tuned system** reused as a starting point (e.g. REBEL as initialisation) goes
  to BASE_SYSTEM, not PTM.
- Rule-based or classical IE systems (OpenIE, OLLIE, ClausIE) go to BASE_SYSTEM.
- CharacterBERT only when the paper actually uses it (released 2020).

## BASE_SYSTEM

**Group:** Model · **Applies to:** D, M · **Cardinality:** Multi · **Default:** `None`
**Allowed values:** `OpenIE`, `OLLIE`, `ClausIE`, `REBEL`, `GenIE`, … (named systems)
**V6:** these values were under `PTM`

Fine-tuned or classical IE systems reused as a component or starting point (not raw
pre-trained models, which go to PTM). For S: `NA`.

## MODEL

**Group:** Model · **Applies to:** S, M · **Cardinality:** Multi · **Default:** none
**Allowed values:** names of RE systems (`REBEL`, `GenIE`, `PURE`, `DREEAM`, `SpERT`,
`ATLOP`, …)

Named RE systems the paper compares against (M) or reviews (S). Feeds the benchmark
consolidation. Not the backbone (BERT is a PTM, not a MODEL). For D: `NA`.

## INPUT

**Group:** Model · **Applies to:** M · **Cardinality:** Multi · **Default:** `Text`
**Allowed values:** `Text`, `GoldEntities`, `EntityTypes`, `POS`, `DependencyParse`,
`RelationDescriptions`, `KGSubgraph`, `Rules`, `Image`, `HTML`

The content fed to the model at inference. `GoldEntities` = mention spans are given (RC
setting). For S, D: `NA`.

## TRAINING_REGIME

**Group:** Model · **Applies to:** M · **Cardinality:** Multi · **Default:** none
**Allowed values:** `FromScratch`, `ContinuedPretraining`, `FineTuning`, `PEFT`,
`InstructionTuning`, `ContrastiveTraining`, `ReinforcementLearning`, `SelfTraining`,
`ContinualLearning`, `NoTraining`
**V6 name:** `LEARNINGMETHOD` (PromptTuning / PrompTuning → `PEFT`; Pretraining →
`ContinuedPretraining` or `FromScratch`)

How the weights are updated. `PEFT` = adapters, LoRA, prompt tuning. `NoTraining` =
prompting only. For test-time conditions see EVAL_SETTING. For S, D: `NA`.

## EVAL_SETTING

**Group:** Model · **Applies to:** M · **Cardinality:** Multi · **Default:** none
**Allowed values:** `Supervised`, `FewShot`, `ZeroShot`, `InContextLearning`,
`CrossDomain`, `CrossLingual`
**V6 name:** `LEARNINGMETHOD` (FewShot, ZeroShot, PromptBased)

Conditions at test time.
- `FewShot`: give the N-way K-shot setting or the number of examples per relation in the
  justification.
- `ZeroShot`: the test relation types were never seen in training. RelationPrompt's main
  triplet-extraction results are `ZeroShot`, not `FewShot`.
- `InContextLearning`: examples given in the prompt, no weight update.

For S, D: `NA`.

## LLM_ROLE

**Group:** Model · **Applies to:** M · **Cardinality:** Multi · **Default:** `None`
**Allowed values:** `Extractor`, `DataGenerator`, `Annotator`, `Evaluator`, `None`

The role of a large generative model (decoder-only, or 1B parameters or more) in the paper:
`Extractor` = produces the triples that are evaluated; `DataGenerator` = produces training
text or labels; `Annotator` = produces silver labels; `Evaluator` = judges outputs.
For S, D: `NA`.

## LOSS_UPDATE

**Group:** Model · **Applies to:** M · **Cardinality:** Binary · **Default:** `0`
**Allowed values:** `1`, `0`
**V6 name:** `LOSSUPDATE_BIN`

`1` if the training objective differs from the backbone's standard loss (cross-entropy / LM
loss), e.g. contrastive, adaptive-threshold or multi-task losses. Name the loss in the
justification. For S, D: `NA`.

## LINEARISATION

**Group:** Model · **Applies to:** M · **Cardinality:** Single · **Default:** `NA`
**Allowed values:** `(s,p,o)`, `<s,p,o>`, `REBELTags`, `SynthIETags`, `p(s,o)`, `JSON`,
`KeyValue`, `TypedNested` (UIE), `AugmentedNL` (TANL), `StructuredActions` (ASP),
`RDFSyntax` (Turtle, N-Triples), `Code` (Python/JSON code generation)
**V6 names:** `LINEARIZEDGRAPH_BIN` + `LINEARISATION` (any value other than `NA` means the
old binary = 1)

The template used to serialise triples as a target sequence for a generative model. `NA`
for non-generative (e.g. encoder-only classification) models. If shared subjects or
predicates are not repeated, see LINEARISATION_FACTORISED. For S, D: `NA`.

## LINEARISATION_FACTORISED

**Group:** Model · **Applies to:** M · **Cardinality:** Binary · **Default:** `0`
**Allowed values:** `1`, `0`

`1` when the linearised output does not repeat shared subjects or predicates (factorised
form). `NA` when LINEARISATION is `NA`, and for S, D.

## DECODING

**Group:** Model · **Applies to:** M · **Cardinality:** Multi · **Default:** `NA`
**Allowed values:** `Greedy`, `BeamSearch`, `Sampling`, `ConstrainedVocab`,
`ConstrainedKB`, `GrammarConstrained`, `NSP`
**V6 name:** `DECODINGMETHOD_BIN`

The decoding method of a generative model. `ConstrainedVocab` = token-level restriction;
`ConstrainedKB` = prefix trie or schema built from a KB (GenIE); `GrammarConstrained` =
output forced into a formal grammar. Tag only what the paper states: a generative model
whose decoding is not stated → `NSP`. Non-generative model → `NA`. For S, D: `NA`.

## COST_REPORT

**Group:** Model · **Applies to:** M · **Cardinality:** Multi · **Default:** `0`
**Allowed values:** `GPUHours`, `Hardware`, `TrainingSteps`, `Params`, `Carbon`,
`InferenceTime`, `0`
**V6 name:** `COSTEVAL_BIN`

What cost information the paper reports. `0` = none. (A paper is "cost-comparable" when it
reports `GPUHours` + `Hardware` + `Params`.) For S, D: `NA`.


## COST_* (cost values)

**Group:** Model · **Applies to:** M · **Cardinality:** Single · **Default:** none
**Dimensions:** `COST_HARDWARE`, `COST_GPU_HOURS`, `COST_PHASE`, `COST_PARAMS`, `COST_FLOPS`,
`COST_ENERGY_KWH`, `COST_ENERGY_REPORTED` · **New in V7.1** (reviewer comment R1 ANA6)

Coded only when the paper documents at least the training (or inference) time and the hardware,
or the energy consumed; otherwise leave them empty (`COST_REPORT` says what is reported). Values come
from the paper's own text; keep the source passage in the evidence note.

- `COST_HARDWARE`: `<count>x<device>` (e.g. `8xV100`); several configurations separated by `/`.
- `COST_GPU_HOURS`: device-hours of the costed phase = wall-clock hours x number of devices;
  a range `a-b` when several models or settings are reported.
- `COST_PHASE`: `FineTuning`, `PreTraining`, `PreTraining+FineTuning`, or `Inference` (prompted models).
- `COST_PARAMS`: parameters of the costed model(s) (e.g. `406M`, `220M-3B`).
- `COST_FLOPS` (derived): GPU-hours x 3600 x peak dense mixed-precision FLOP/s of the device
  x utilisation 0.3-0.5; order of magnitude of the geometric mean (`1e19`).
- `COST_ENERGY_KWH` (derived): GPU-hours x device board power x PUE 1.5.
- `COST_ENERGY_REPORTED`: energy or carbon as reported by the paper, with its unit.

The derived values are computed by `supplementary_files/snapshot/05_cost_estimates.py`.

## DATASET_TRAIN

**Group:** Evaluation · **Applies to:** M · **Cardinality:** Multi · **Default:** none
**Allowed values:** canonical, version-explicit dataset names
**V6 name:** `DATASET` (split into DATASET_TRAIN and DATASET_EVAL)

The datasets used to train the reported model. A dataset used for training and evaluation
gets both tags. Use version-explicit names: `TACRED`, `TACREV`, `ReTACRED`; `DocRED`,
`ReDocRED`, `DocREDFE`; `NYT10`, `NYTMulti`, `NYT11HRL`, `NYTH`; `WebNLG2017`,
`WebNLG2020`. If the version is not stated, give the family name and see
VERSION_UNSTATED. Pre-training corpora count only if the paper builds them for RE (REBEL's
pre-training data). A KB is a KB_SOURCE, not a dataset. For S, D: `NA`.

## DATASET_EVAL

**Group:** Evaluation · **Applies to:** S, M · **Cardinality:** Multi · **Default:** none
**Allowed values:** canonical, version-explicit dataset names
**V6 name:** `DATASET`

The datasets on which scores are reported (M), or the datasets the survey reviews or
reports results on (S). Versions are distinct datasets: TACRED ≠ TACREV ≠ ReTACRED;
DocRED ≠ ReDocRED. Canonical names: `TACRED`, `TACREV`, `ReTACRED`; `DocRED`, `ReDocRED`,
`DocREDFE`; `NYT10`, `NYTMulti`, `NYT11HRL`, `NYTH`; `WebNLG2017`, `WebNLG2020`;
`ACE2005`, `BioRED`, `CDR`, `GDA`, `DWIE`, `SciREx`, `RAMS`, `WikiEvents`, `MUC`…
(UpperCamelCase, no hyphens or spaces). A KB is not a dataset. For D: `NA`.

## VERSION_UNSTATED

**Group:** Evaluation · **Applies to:** M · **Cardinality:** Binary · **Default:** `0`
**Allowed values:** `1`, `0`

`1` when the paper uses a dataset family (TACRED, DocRED, NYT, WebNLG) without saying which
version. The family name is then used in DATASET_TRAIN / DATASET_EVAL. For S, D: `NA`.

## EVAL_METRIC

**Group:** Evaluation · **Applies to:** S, M · **Cardinality:** Multi · **Default:** none
**Allowed values:** `MicroF1`, `MacroF1`, `IgnF1`, `Precision`, `Recall`, `Accuracy`,
`AUCPR`, `PAtN`, `BLEU`, `ROUGE`, `HitsAtK`, `MRR`, `HumanEval`

The metrics reported (M) or used in the results the survey compiles or discusses (S).
`Accuracy` is the usual metric for FewRel N-way K-shot. `PAtN` = precision at top N
(distant supervision). `IgnF1` = F1 ignoring triples seen in training (DocRED). Plain "F1"
in RE is usually micro-F1: answer `MicroF1` and say so in the justification. For D: `NA`.

## NOREL_EXCLUDED

**Group:** Evaluation · **Applies to:** M · **Cardinality:** Binary · **Default:** `NSP`
**Allowed values:** `1`, `0`, `NSP`

`1` when no_relation is excluded from micro-F1 (the TACRED convention). `0` when it is
included. `NSP` when not stated. For S, D: `NA`.

## MATCH_CRITERION

**Group:** Evaluation · **Applies to:** M · **Cardinality:** Single · **Default:** `NSP`
**Allowed values:** `Strict`, `Boundaries`, `HeadOnly`, `SetOfStrings`, `KBID`, `NA`

What counts as a correct triple in end-to-end RE:
| Value | Correct when |
|---|---|
| `Strict` | Subject and object boundaries, their entity types and the relation are all correct |
| `Boundaries` | Boundaries and relation correct; entity types ignored |
| `HeadOnly` | Only the last token (head) of each mention must match |
| `SetOfStrings` | Triples compared as sets of strings, no positions (repeated mentions collapse) |
| `KBID` | Entities compared by KB identifier, not by text |
| `NA` | RC setting: entities are given, only the relation is scored |

For S, D: `NA`.

## HUMAN_BASELINE

**Group:** Evaluation · **Applies to:** D, M · **Cardinality:** Binary · **Default:** `0`
**Allowed values:** `1`, `0`

`1` if the paper reports human performance on the benchmark. Give the figure and the metric
in the justification. For S: `NA`.

## PRETRAIN_OVERLAP_RISK

**Group:** Evaluation · **Applies to:** D, M · **Cardinality:** Single · **Default:** `NSP`
**Allowed values:** `High`, `Low`, `Checked`, `NSP`

Whether the evaluation text is likely to be in the backbone's pre-training data.
- `High`: the evaluation text is Wikipedia, Common Crawl or another standard pre-training
  source, and the backbone was pre-trained on it (e.g. BERT × DocRED). For D, `High` when
  the text source is Wikipedia or a web crawl.
- `Low`: private, licensed or post-cutoff text (e.g. LDC corpora for older backbones).
- `Checked`: the paper measures or controls the overlap.
- `NSP`: cannot be judged.

For S: `NA`.

## ARTEFACT_AVAILABILITY

**Group:** Evaluation · **Applies to:** D, M · **Cardinality:** Multi · **Default:** `0`
**Allowed values:** `Code`, `Weights`, `Data`, `Predictions`, `0`

What is publicly released and still reachable (give the URL in the justification). `0` =
nothing released. For data licences see LICENSE. For S: `NA`.

## LICENSE

**Group:** Evaluation · **Applies to:** D · **Cardinality:** Single · **Default:** `NSP`
**Allowed values:** an SPDX identifier (`CC-BY-4.0`, `CC-BY-SA-3.0`, `MIT`, …) or `LDC`

The licence of the released data, when stated in the paper or the release. For S, M: `NA`.

## SURVEY_TYPE

**Group:** Survey · **Applies to:** S · **Cardinality:** Multi · **Default:** none
**Allowed values:** `Qualitative`, `ResultsCompilation`, `Experimental`
**V6 name:** `BENCHMARKTYPE` (Quali → `Qualitative`; Quanti → `ResultsCompilation` or
`Experimental`; agreement was poor in V6)

- `Qualitative`: describes and classifies approaches.
- `ResultsCompilation`: reports scores **taken from other papers** (e.g. a leaderboard table).
- `Experimental`: **runs its own experiments** (e.g. Bassignana & Plank 2022), including
  re-running published systems or its own error analysis on model outputs.

A survey can carry several values. For D, M: `NA`.

## SURVEY_METHODOLOGY

**Group:** Survey · **Applies to:** S · **Cardinality:** Single (graded) · **Default:** `None`
**Allowed values:** `FullSLR`, `PartialSLR`, `None`
**V6 name:** `SURVEY_METHODO_BIN` (0 → `None`; 1 → `FullSLR` or `PartialSLR`)

Whether the survey follows systematic literature review principles:
- `FullSLR`: search protocol, queries, sources, inclusion/exclusion criteria **and** a
  selection flow (PRISMA or equivalent) are all reported.
- `PartialSLR`: some of these are reported (e.g. queries but no criteria).
- `None`: none of them.

For D, M: `NA`.

## COVERAGE_START

**Group:** Survey · **Applies to:** S · **Cardinality:** Single · **Type:** year ·
**Default:** `NSP`
**Allowed values:** `YYYY`

The first year of the works surveyed. Take it from the survey's method section; if absent,
from its reference list (the earliest surveyed work). Say which in the justification.
For D, M: `NA`.

## COVERAGE_END

**Group:** Survey · **Applies to:** S · **Cardinality:** Single · **Type:** year ·
**Default:** `NSP`
**Allowed values:** `YYYY`

The last year of the works surveyed. Take it from the method section; if absent, from the
reference list (the most recent surveyed work). Say which in the justification.
For D, M: `NA`.

## SW_COVERAGE

**Group:** Survey · **Applies to:** S · **Cardinality:** Single · **Default:** `None`
**Allowed values:** `Central`, `Section`, `Mention`, `None`
**V6 name:** `SEMANTICWEBTECHNO`

How much the survey covers Semantic Web standards and KG grounding:
- `Central`: RE framed as KG population, with RDF/OWL/IRIs throughout.
- `Section`: a dedicated section on SW standards or KG grounding.
- `Mention`: only passing mentions.
- `None`.

For D, M: `NA`.

## DATASET_MODEL_INTERACTION

**Group:** Survey · **Applies to:** S · **Cardinality:** Single · **Default:** `None`
**Allowed values:** `Experimental`, `Analytical`, `Mention`, `None`

Whether the survey analyses how dataset properties affect models:
- `Experimental`: cross-dataset or cross-domain experiments.
- `Analytical`: a systematic discussion with evidence.
- `Mention`: passing remarks only.
- `None`.

For D, M: `NA`.

## REPORTS

**Group:** Survey · **Applies to:** S · **Cardinality:** Multi · **Default:** `0`
**Allowed values:** `Cost`, `Reproducibility`, `CodeAvailability`, `LLMExtraction`,
`EvaluationCritique`, `0`

Additional aspects the survey covers. `LLMExtraction` = decoder-only models are evaluated
as extractors. `EvaluationCritique` = discusses flaws of metrics or benchmarks. `0` = none.
For D, M: `NA`.

## KEY_FINDINGS

**Group:** Survey · **Applies to:** S · **Type:** free text, 1–3 sentences · **Default:** none

The survey's main conclusions in your own words (not a copy of the abstract). Used to
compare its findings with this review's conclusions. Quote the passages they come from as
evidence (typically the conclusion or discussion section). For D, M: `NA`.
