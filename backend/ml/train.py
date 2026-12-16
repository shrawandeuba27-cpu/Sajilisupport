"""Train the SajiloSupport classifier on labeled messages.

    python -m ml.train --data data/synthetic_seed_dataset.csv
    python -m ml.train --data data/labeled.csv data/corrections_export.csv --gold data/gold.csv

What it does
  1. Reads and checks the labeled CSV file(s). Identical messages are kept once;
     identical messages with different labels are dropped and reported.
  2. Sets aside a test set the model never trains on: your --gold file if you give one,
     otherwise a random 20% of the messages (split so each category is represented).
  3. Trains two models, one for the category and one for the urgency
     (TF-IDF over characters and words, then a linear SVM with calibrated probabilities).
     If the CSV also has a ui_category column (the product's own 13 categories), a third
     model is trained for it. Without that column the product category comes from the
     support label through the mapping in app/services/ui.py and the company's own mapping.
     This is the "ship the baseline first" model: fast, runs on a laptop CPU, honest numbers.
  4. Prints and saves the scores on the test set, with warnings when the numbers should
     not be trusted (too little data, only synthetic data, suspiciously perfect scores).
  5. Refits on all the non-gold data and saves the model to models/sajilo_baseline.joblib.
     The API (/classify) picks it up the next time it starts.

The scores come from the model trained WITHOUT the test set; the saved model also saw it.
Never show a score from synthetic data to a partner company.
"""

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

from ml.data import DataError, Row, file_sha256, is_synthetic, load_labeled

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = BACKEND_ROOT / "models" / "sajilo_baseline.joblib"

RECOMMENDED_FIRST_RUN = 1000
RECOMMENDED_TRUSTED = 1500


def build_pipeline(min_class_count: int) -> Pipeline:
    features = FeatureUnion(
        [
            # character n-grams cope with the many spellings of the same romanized word
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)),
            ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"(?u)\b\w+\b")),
        ]
    )
    folds = min(3, min_class_count)
    classifier = CalibratedClassifierCV(LinearSVC(C=1.0, class_weight="balanced"), cv=folds, method="sigmoid")
    return Pipeline([("features", features), ("classifier", classifier)])


def _fit(texts: list[str], labels: list[str], what: str) -> Pipeline:
    counts = Counter(labels)
    rarest_label, rarest = min(counts.items(), key=lambda kv: kv[1])
    if rarest < 2:
        raise DataError(
            f"Not enough examples to train the {what} model: '{rarest_label}' has only {rarest}. "
            "Each label needs at least 2 distinct messages in the training data (10+ is a sensible minimum)."
        )
    model = build_pipeline(rarest)
    model.fit(texts, labels)
    return model


def _report(model: Pipeline, texts: list[str], truth: list[str]) -> dict:
    predicted = list(model.predict(texts))
    labels = sorted(set(truth) | set(predicted))
    per_class = classification_report(truth, predicted, labels=labels, output_dict=True, zero_division=0)
    return {
        "accuracy": round(accuracy_score(truth, predicted), 4),
        "macro_f1": round(f1_score(truth, predicted, average="macro", zero_division=0), 4),
        "per_class": {
            label: {k: round(v, 4) if isinstance(v, float) else v for k, v in per_class[label].items()}
            for label in labels
        },
        "confusion_matrix": {"labels": labels, "rows_are_true_cols_are_predicted": confusion_matrix(truth, predicted, labels=labels).tolist()},
    }


def train(
    data_paths: list[Path],
    out_path: Path = DEFAULT_OUT,
    gold_path: Path | None = None,
    test_size: float = 0.2,
    seed: int = 42,
) -> dict:
    rows, stats = load_labeled([Path(p) for p in data_paths])
    warnings: list[str] = []

    if gold_path:
        gold_rows, _ = load_labeled([Path(gold_path)])
        gold_texts = {r.text for r in gold_rows}
        leaked = [r for r in rows if r.text in gold_texts]
        rows = [r for r in rows if r.text not in gold_texts]
        if leaked:
            warnings.append(f"{len(leaked)} message(s) in the training files also appear in the gold file; they were removed from training.")
        train_rows, test_rows = rows, gold_rows
        test_source = "gold file"
    else:
        category_counts = Counter(r.category for r in rows)
        rarest_label, rarest = min(category_counts.items(), key=lambda kv: kv[1]) if category_counts else ("-", 0)
        if len(category_counts) < 2 or rarest < 3:
            raise DataError(
                f"Not enough distinct examples to train and test: category '{rarest_label}' has {rarest}. "
                "Each category needs at least 3 distinct messages."
            )
        train_rows, test_rows = train_test_split(
            rows, test_size=test_size, random_state=seed, stratify=[r.category for r in rows]
        )
        test_source = f"random {int(test_size * 100)}% of the data"

    if not train_rows or not test_rows:
        raise DataError("The training set or the test set is empty.")

    def split(rs: list[Row]):
        return [r.text for r in rs], [r.category for r in rs], [r.urgency for r in rs]

    x_train, c_train, u_train = split(train_rows)
    x_test, c_test, u_test = split(test_rows)

    category_eval = _fit(x_train, c_train, "category")
    urgency_eval = _fit(x_train, u_train, "urgency")
    metrics = {
        "category": _report(category_eval, x_test, c_test),
        "urgency": _report(urgency_eval, x_test, u_test),
    }

    # optional third model: the product's own categories, from the rows that carry that label
    ui_train = [(r.text, r.ui_category) for r in train_rows if r.ui_category]
    ui_test = [(r.text, r.ui_category) for r in test_rows if r.ui_category]
    ui_counts = Counter(label for _, label in ui_train)
    train_ui = len(ui_counts) >= 2 and min(ui_counts.values()) >= 2 and bool(ui_test)
    if train_ui:
        ui_eval = _fit([t for t, _ in ui_train], [l for _, l in ui_train], "product category")
        metrics["ui_category"] = _report(ui_eval, [t for t, _ in ui_test], [l for _, l in ui_test])
    elif ui_counts or ui_test:
        warnings.append(
            "Some messages have a ui_category but not enough to train on (every product category used needs at least 2 training messages, "
            "at least 2 categories, and some in the test set). The product category will come from the support label mapping instead."
        )

    # ---- warnings: when the numbers above should not be trusted -------------------
    total = len(rows) + (len(test_rows) if gold_path else 0)
    synthetic = sum(is_synthetic(r) for r in rows + (test_rows if gold_path else []))
    if total < RECOMMENDED_FIRST_RUN:
        warnings.append(
            f"Only {total} distinct labeled messages. Aim for {RECOMMENDED_FIRST_RUN}+ before a first real training run and "
            f"{RECOMMENDED_FIRST_RUN * 3 // 2}-{RECOMMENDED_TRUSTED * 2}+ before trusting any score you show a company."
        )
    if synthetic == total:
        warnings.append("Every message is synthetic. The scores measure how easy your templates are to tell apart, not how the model handles real customers.")
    elif synthetic:
        warnings.append(f"{synthetic} of {total} messages are synthetic. Keep the gold/test set made of real messages only.")
    if len(test_rows) < 200:
        warnings.append(f"The test set has only {len(test_rows)} messages, so per-category scores are noisy.")
    if metrics["category"]["macro_f1"] >= 0.98:
        warnings.append("Near-perfect category score. With few or template-made messages this usually means the test messages are almost copies of the training ones.")
    thin = sorted(label for label, n in Counter(r.category for r in train_rows + (test_rows if not gold_path else [])).items() if n < 10)
    if len(thin) > 4:
        warnings.append(f"{len(thin)} categories have fewer than 10 messages each.")
    elif thin:
        warnings.append(f"Fewer than 10 messages for: {', '.join(thin)}.")
    if stats.duplicates_removed:
        warnings.append(f"{stats.duplicates_removed} duplicate message(s) were collapsed into one each.")
    if stats.conflicting_texts_dropped:
        warnings.append(
            f"{stats.conflicting_texts_dropped} message text(s) had two different labels and were dropped, "
            f"e.g. {stats.conflict_examples[0]}. Resolve these in the data."
        )
    if stats.skipped_unclear:
        warnings.append(f"{stats.skipped_unclear} row(s) marked 'unclear' in notes were skipped.")

    # ---- refit on everything except the gold set, and save --------------------------
    x_all, c_all, u_all = split(rows if gold_path else train_rows + test_rows)
    all_rows = rows if gold_path else train_rows + test_rows
    bundle = {
        "category_model": _fit(x_all, c_all, "category"),
        "urgency_model": _fit(x_all, u_all, "urgency"),
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "trained_on_messages": len(x_all),
        "data_files": {Path(p).name: file_sha256(Path(p)) for p in data_paths},
    }
    if train_ui:
        ui_all = [(r.text, r.ui_category) for r in all_rows if r.ui_category]
        bundle["ui_category_model"] = _fit([t for t, _ in ui_all], [l for _, l in ui_all], "product category")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, out_path, compress=3)

    summary = {
        "trained_at": bundle["trained_at"],
        "test_set": test_source,
        "test_messages": len(test_rows),
        "trained_on_messages": len(x_all),
        "metrics": metrics,
        "warnings": warnings,
        "data": {
            "rows_read": stats.rows_read,
            "distinct_messages": total,
            "synthetic_messages": synthetic,
            "files": stats.files,
        },
    }
    (out_path.parent / "metrics.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def print_summary(summary: dict, out_path: Path) -> None:
    d, m = summary["data"], summary["metrics"]
    print(f"\nData: {d['rows_read']} rows read, {d['distinct_messages']} distinct messages ({d['synthetic_messages']} synthetic).")
    print(f"Test set: {summary['test_messages']} messages ({summary['test_set']}).")
    for name in [n for n in ("category", "urgency", "ui_category") if n in m]:
        print(f"\n{name.upper()}  accuracy {m[name]['accuracy']:.3f}   macro F1 {m[name]['macro_f1']:.3f}")
        for label, scores in m[name]["per_class"].items():
            if label in ("accuracy", "macro avg", "weighted avg"):
                continue
            print(f"   {label:<20} precision {scores['precision']:.2f}  recall {scores['recall']:.2f}  f1 {scores['f1-score']:.2f}  (n={int(scores['support'])})")
    if summary["warnings"]:
        print("\nREAD BEFORE TRUSTING THESE NUMBERS")
        for w in summary["warnings"]:
            print(f"  ! {w}")
    print(f"\nSaved model:   {out_path}")
    print(f"Saved metrics: {Path(out_path).parent / 'metrics.json'}")
    print("Restart the API to use it (GET /health should say classifier: trained_model).")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train the SajiloSupport category + urgency classifier.")
    parser.add_argument("--data", nargs="+", required=True, type=Path, help="one or more labeled CSV files")
    parser.add_argument("--gold", type=Path, help="CSV of real, carefully labeled messages used ONLY for testing")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="where to save the model")
    parser.add_argument("--test-size", type=float, default=0.2, help="share held out for testing when there is no --gold file")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    try:
        summary = train(args.data, args.out, args.gold, args.test_size, args.seed)
    except DataError as exc:
        print(f"\nCannot train: {exc}", file=sys.stderr)
        return 1
    print_summary(summary, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
