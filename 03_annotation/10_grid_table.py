"""Annotation grid V7 as printed in the article (Table AnnotGrid), in the layout of the first
version's grid: dimension, question, datatype, applicability (S/D/M) and agreement per
contribution type, with the V6 dimension each V7 dimension comes from.

Agreement = Krippendorff's alpha (MASI) of DeepSeek V4.1 Flash, run blind, against the
expert (outputs/model_vs_expert_by_dim_type.csv, written by 02_model_vs_expert.py), shown
with the star scale of the first version. Run 02 first.

Inputs: data/grid_v7.csv, outputs/model_vs_expert_by_dim_type.csv
Output: outputs/tab_annotation_grid.tex
"""

from __future__ import annotations

import csv

from agreement import interpret
from common import DATA, OUT

AGREEMENT_MODEL = "DeepSeek V4.1 Flash"
MIN_CELLS = 10  # below this, alpha is not reported for a (dimension, type) pair

STARS = {
    "good": r"$\bigstar\bigstar\bigstar\bigstar$",
    "tentative": r"$\bigstar\bigstar\bigstar$",
    "moderate": r"$\bigstar\bigstar$",
    "fair": r"$\bigstar$",
    "poor": r"$\times$",
}

GROUPS = {
    "Screening": "Screening",
    "Common": "Common to all contribution types",
    "Dataset": "Dataset construction and statistics",
    "Model": "Model design and training",
    "Evaluation": "Evaluation and reproducibility",
    "Survey": "Surveys",
}

DATATYPE = {
    "Binary": "Bin",
    "Single": "Cat",
    "Single (highest level)": "Cat",
    "Multi": "Multi",
    "Multi (max 2)": "Multi",
    "Integer": "Quanti",
    "Scaled": "Quanti",
    "Year": "Year",
    "Free text": "Text",
}

# Question asked to the annotator (short form; decision rules are in the guideline).
QUESTION = {
    "SCREEN": "Was the inclusion decision made by a SciLEx rule or by a person?",
    "EXCLUSION": "Which criterion excluded the paper?",
    "INCLUSION_EXCEPTION": "Which criterion was overridden to keep the paper?",
    "TASK": "Which tasks are annotated (D) or evaluated (M)?",
    "LANG": "In which languages is the annotated (D) or evaluation (M) text written?",
    "LANG_ORIGIN": "Is the non-English text native or translated from English?",
    "DOMAIN": "To which domain does the text belong? (News, Biomedical, Encyclopedic\\ldots)",
    "TEXT_SOURCE": "Where does the text come from? (Wikipedia, NYT, PubMed\\ldots)",
    "KB_SOURCE": "Which knowledge base provides or aligns the gold triples?",
    "DERIVED_FROM": "Which dataset(s) does this one extend, correct or translate?",
    "GRANULARITY": "In which span can the evidence of a relation lie? (Sentence, Document\\ldots)",
    "MANUAL_ANNOTATION": "Were the gold labels produced or verified by humans, fully or partly?",
    "SUPERVISION_SOURCE": "How were the gold labels obtained? (Manual, Distant, Synthetic\\ldots)",
    "NB_DATASET": "How many distinct datasets are evaluated on (M) or reviewed (S)?",
    "NB_MODEL": "How many distinct models are compared or reviewed?",
    "OBJECT_GROUNDING": "How are the entities of the triples identified? (IRI, KB id, label, string)",
    "RELATION_GROUNDING": "How are the relation labels identified? (IRI, KB id, label, string)",
    "DATATYPE_PROP": "Which datatypes do the literal objects of triples have? (String, Date\\ldots)",
    "NEGATIVE_EXAMPLES": "Are negative examples labelled explicitly or implied by unlabelled pairs?",
    "DATASET_SPLIT": "How were train/dev/test separated? (Random, Temporal, ByRelation\\ldots)",
    "SELECTION_METHOD": "How did documents or sentences enter the dataset?",
    "NER_TOOL": "Which tool detected the entities during dataset construction?",
    "TAGGING_SCHEME": "How are entity mentions encoded in the release? (BIO, Span\\ldots)",
    "NESTED_ENTITIES": "Are nested or overlapping mentions annotated?",
    "ENTITY_OFFSETS": "Are entity positions given (character or token offsets)?",
    "DATASET_CREATED": "Which dataset does the paper introduce?",
    "NB_DOC": "How many documents are there in all splits?",
    "NB_SENT": "How many sentences or instances are there in all splits?",
    "NB_TRIPLES": "How many gold relation instances are there (excluding no\\_relation)?",
    "NB_ENTITY": "How many unique entities are there?",
    "NB_ENTITY_TYPE": "How many entity classes does the annotation scheme define?",
    "NB_REL_TYPE": "How many relation types are there (excluding no\\_relation)?",
    "BACKBONE_FAMILY": "Which family is the extraction model? (Encoder, Encoder-Decoder, Decoder\\ldots)",
    "ARCHI_COMPONENT": "Which task-specific layers are added to the backbone? (CRF, GCN\\ldots)",
    "PTM": "Which pre-trained weights are reused?",
    "BASE_SYSTEM": "Which existing IE system is reused as a component or starting point?",
    "MODEL": "Which RE systems are compared against or reviewed?",
    "INPUT": "What does the model take as input at inference? (Text, gold entities, graph\\ldots)",
    "TRAINING_REGIME": "How are the weights updated? (Fine-tuning, PEFT, no training\\ldots)",
    "EVAL_SETTING": "Under which test-time conditions is the model evaluated? (Few-shot\\ldots)",
    "LLM_ROLE": "Which role does a large generative model play? (Extractor, generator\\ldots)",
    "LOSS_UPDATE": "Does the training objective differ from the backbone's standard loss?",
    "LINEARISATION": "Which template serialises the triples as target text?",
    "LINEARISATION_FACTORISED": "Does the linearisation avoid repeating shared subjects or predicates?",
    "DECODING": "Which decoding method is stated? (Greedy, beam, constrained\\ldots)",
    "COST_REPORT": "What cost information is reported? (GPU hours, hardware, parameters\\ldots)",
    "DATASET_TRAIN": "On which datasets is the reported model trained?",
    "DATASET_EVAL": "On which datasets (and versions) are scores reported?",
    "VERSION_UNSTATED": "Does the paper leave the version of a dataset family unstated?",
    "EVAL_METRIC": "Which metrics are reported?",
    "NOREL_EXCLUDED": "Is no\\_relation excluded from micro-F1?",
    "MATCH_CRITERION": "What counts as a correct triple? (Strict, boundaries, string set\\ldots)",
    "HUMAN_BASELINE": "Is human performance on the benchmark reported?",
    "PRETRAIN_OVERLAP_RISK": "Could the evaluation text be in the backbone's pre-training data?",
    "ARTEFACT_AVAILABILITY": "What is publicly released and still reachable? (Code, weights, data)",
    "LICENSE": "Under which licence is the data released?",
    "SURVEY_TYPE": "Does the survey classify approaches, compile results, or run experiments?",
    "SURVEY_METHODOLOGY": "Does the survey follow and report a systematic review protocol?",
    "COVERAGE_START": "What is the first year of the works surveyed?",
    "COVERAGE_END": "What is the last year of the works surveyed?",
    "SW_COVERAGE": "How much are Semantic Web technologies covered? (Central, section, mention)",
    "DATASET_MODEL_INTERACTION": "Does the survey analyse how dataset properties affect models?",
    "REPORTS": "Which additional aspects does the survey cover? (Cost, reproducibility\\ldots)",
    "KEY_FINDINGS": "What are the survey's main conclusions?",
}

# V6 dimension(s) each V7 dimension comes from, with the names of the first version's grid.
V6_ORIGIN = {
    "TASK": "Task", "LANG": "Lang", "DOMAIN": "Domain", "TEXT_SOURCE": "Source",
    "KB_SOURCE": "Source", "GRANULARITY": "Granularity",
    "MANUAL_ANNOTATION": "ManualAnnotation", "SUPERVISION_SOURCE": "SynthGeneration\\_Bin",
    "NB_DATASET": "NbDataset", "NB_MODEL": "NbModel",
    "OBJECT_GROUNDING": "ObjectProperties\\_Bin", "DATATYPE_PROP": "DatatypeProp",
    "NEGATIVE_EXAMPLES": "UseNegativeExample\\_Bin", "DATASET_SPLIT": "DatasetSplit",
    "SELECTION_METHOD": "SelectionMethod", "NER_TOOL": "UseNER",
    "DATASET_CREATED": "DatasetCreated", "NB_DOC": "NbDoc", "NB_SENT": "NbSent",
    "NB_TRIPLES": "NbTriples", "NB_ENTITY": "NbEntity", "NB_ENTITY_TYPE": "NbTypeEntity",
    "NB_REL_TYPE": "NbTypeRel", "BACKBONE_FAMILY": "Archi", "ARCHI_COMPONENT": "Archi",
    "PTM": "PTM", "BASE_SYSTEM": "PTM", "MODEL": "Model", "INPUT": "Input",
    "TRAINING_REGIME": "LearningMethod", "EVAL_SETTING": "LearningMethod",
    "LOSS_UPDATE": "LossUpdate\\_Bin", "LINEARISATION": "LinearizedGraph\\_Bin",
    "DECODING": "DecodingMethod\\_Bin", "COST_REPORT": "CostEval\\_Bin",
    "DATASET_TRAIN": "Dataset", "DATASET_EVAL": "Dataset",
    "SURVEY_TYPE": "BenchmarkType", "SURVEY_METHODOLOGY": "SurveyMethodo",
    "SW_COVERAGE": "SemanticWebTechno",
}
STATUS_MARK = {"Kept": "=", "Renamed": "R", "Revised": "$\\sim$", "Split": "S", "Replaced": "B", "New": "N"}

ACRONYMS = {"KB", "PTM", "LLM", "SW", "NER"}
SPECIAL = {"NOREL": "NoRel"}


def camel(tag: str) -> str:
    """NB_REL_TYPE -> NbRelType, KB_SOURCE -> KBSource (names used in the article text)."""
    parts = []
    for p in tag.split("_"):
        parts.append(p if p in ACRONYMS else SPECIAL.get(p, p.capitalize()))
    return "".join(parts)


def load_alpha() -> dict[tuple[str, str], tuple[float, int]]:
    out = {}
    with (OUT / "model_vs_expert_by_dim_type.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["model"] == AGREEMENT_MODEL and r["alpha"]:
                out[(r["dimension"], r["paper_type"])] = (float(r["alpha"]), int(r["cells"]))
    return out


def agreement_cell(alpha, dim: str, ptype: str, applies: bool) -> str:
    if not applies:
        return ""
    a = alpha.get((dim, ptype))
    if a is None or a[1] < MIN_CELLS:
        return "--"
    return STARS[interpret(a[0])]


def main() -> None:
    with (DATA / "grid_v7.csv").open(encoding="utf-8") as f:
        grid = list(csv.DictReader(f))
    missing = [r["tag"] for r in grid if r["tag"] not in QUESTION]
    assert not missing, f"no question for {missing}"
    alpha = load_alpha()

    head = (r"\multirow{2}{*}{\textbf{Dimension}} & \multirow{2}{*}{\textbf{Description}} & "
            r"\multirow{2}{*}{\textbf{Datatype}} & \multicolumn{3}{c|}{\textbf{Applicable to}} & "
            r"\multicolumn{2}{c|}{\textbf{Agreement ($\alpha$)}} & \multirow{2}{*}{\textbf{V6 origin}} \\"
            "\n\\cline{4-8}\n"
            r" & & & Surveys & Datasets & Models & Datasets & Models & \\")
    lines = [
        "% Generated by supplementary_files/annotation_metrics/10_grid_table.py -- do not edit by hand.",
        r"\begin{landscape}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{4pt}",
        r"\begin{longtable}{|l|p{6.5cm}|l|ccc|cc|l|}",
        r"\caption{\textcolor{green!50!black}{Annotation grid V7: 64 dimensions in six groups. Datatype: Bin = binary, "
        r"Cat = one value from a closed list, Multi = several values, Quanti = count or order of "
        r"magnitude ($10^k \leq n < 10^{k+1}$), Year, Text = free text. "
        r"Agreement between DeepSeek V4.1 Flash, run blind, and the expert, measured with "
        r"Krippendorff's $\alpha$ with MASI distance on the 97 papers of the gold set (no survey in "
        r"this set): $\bigstar\bigstar\bigstar\bigstar$~Good ($\geq .80$), "
        r"$\bigstar\bigstar\bigstar$~Tentative ($\geq .67$), $\bigstar\bigstar$~Moderate ($\geq .40$), "
        r"$\bigstar$~Fair ($\geq .20$), $\times$~Poor, --~fewer than "
        f"{MIN_CELLS}"
        r" scored cells. V6 origin: dimension of the first version's grid, kept (=), renamed (R), "
        r"revised ($\sim$), split (S), replaced by a graded scale (B), or absorbed by a new dimension (N); blank = new dimension. "
        r"Values and decision rules are given in the annotation guideline.}}\label{tab:AnnotGrid}\\",
        r"\hline", head, r"\hline", r"\endfirsthead",
        r"\multicolumn{9}{l}{\textit{Table~\thetable{} (continued)}} \\", r"\hline", head, r"\hline",
        r"\endhead",
        r"\hline", r"\multicolumn{9}{r}{\textit{continued on next page}} \\", r"\endfoot",
        r"\hline", r"\endlastfoot",
    ]
    group = None
    for r in grid:
        if r["Group"] != group:
            group = r["Group"]
            if lines[-1] != r"\endlastfoot":
                lines.append(r"\hline")
            lines.append(r"\multicolumn{9}{|l|}{\textbf{" + GROUPS[group] + r"}} \\ \hline")
        tag = r["tag"]
        app = {t: bool(r[t].strip()) for t in ("surveys", "datasets", "models")}
        origin = V6_ORIGIN.get(tag, "")
        if origin:
            origin = f"{origin} ({STATUS_MARK.get(r['Status vs V6'], '')})"
        cells = [
            camel(tag).replace("_", r"\_"),
            QUESTION[tag],
            DATATYPE[r["Type"]],
            *(r"\checkmark" if app[t] else "" for t in ("surveys", "datasets", "models")),
            agreement_cell(alpha, tag, "datasets", app["datasets"]),
            agreement_cell(alpha, tag, "models", app["models"]),
            origin,
        ]
        lines.append(" & ".join(cells) + r" \\")
    lines += [r"\end{longtable}", r"\end{landscape}", ""]
    (OUT / "tab_annotation_grid.tex").write_text("\n".join(lines), encoding="utf-8")
    shown = sum(1 for l in lines if r"\bigstar" in l or r"$\times$" in l) - 1
    print(f"wrote {OUT / 'tab_annotation_grid.tex'} ({len(grid)} dimensions, {shown} rows with an alpha)")


if __name__ == "__main__":
    main()
