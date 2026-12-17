"""Training pipeline: data checks, honest warnings, saving, and the API using the model."""

import csv
import json
import uuid

import joblib
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.main import app
from app.services import classifier
from app.services.safety_rules import apply_safety_override
from app.taxonomy import Category, Urgency
from ml.data import DataError, load_labeled
from ml.export_corrections import export
from ml.train import train

PHRASES = {
    "payment_failure": "payment failed paisa katyo",
    "refund_request": "refund chahiyo paisa firta",
    "delivery_delay": "delivery late bho kahile aaucha",
    "order_cancellation": "order cancel garnu paryo",
    "account_problem": "account block bhayo login",
    "password_reset": "password bhulyo reset link",
    "technical_issue": "app crash hunchha hang",
    "product_complaint": "product kharab aayo damaged",
    "fraud_alert": "bina meri jankari paisa nikalyo",
    "subscription_issue": "subscription renew charge",
    "pricing_question": "price kati discount cha",
    "wheres_my_order": "order kaha pugyo tracking",
    "general_question": "namaste ek question thiyo",
}
URGENCY_CYCLE = ["low", "medium", "high", "critical"]


def write_csv(path, rows, columns=("message_id", "raw_text", "category", "urgency", "source")):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for i, row in enumerate(rows):
            writer.writerow([f"R{i}", *row])


def make_rows(per_category=14, source="real"):
    rows = []
    for index, (category, phrase) in enumerate(PHRASES.items()):
        urgency = URGENCY_CYCLE[index % 4]
        for n in range(per_category):
            rows.append((f"{phrase} {['ji', 'hajur', 'please', 'sir', 'dai', 'didi'][n % 6]} order {1000 + n * 7 + index}", category, urgency, source))
    return rows


@pytest.fixture
def trained(tmp_path):
    data = tmp_path / "labeled.csv"
    write_csv(data, make_rows())
    out = tmp_path / "models" / "m.joblib"
    summary = train([data], out)
    return data, out, summary


def test_training_saves_a_model_and_metrics(trained):
    _, out, summary = trained
    assert out.exists() and (out.parent / "metrics.json").exists()
    bundle = joblib.load(out)
    assert {"category_model", "urgency_model", "trained_at", "sklearn_version", "data_files"} <= set(bundle)
    assert summary["metrics"]["category"]["accuracy"] > 0.8  # distinct phrases are easy to separate
    saved = json.loads((out.parent / "metrics.json").read_text(encoding="utf-8"))
    assert saved["test_messages"] == summary["test_messages"] > 0


def test_a_small_dataset_gets_loud_warnings(trained):
    warnings = " | ".join(trained[2]["warnings"])
    assert "Only 182 distinct labeled messages" in warnings
    assert "test set has only" in warnings


def test_all_synthetic_data_is_called_out(tmp_path):
    data = tmp_path / "syn.csv"
    write_csv(data, make_rows(source="synthetic_template"))
    warnings = " | ".join(train([data], tmp_path / "m.joblib")["warnings"])
    assert "Every message is synthetic" in warnings


def test_the_api_uses_the_trained_model_and_keeps_the_safety_override(trained, monkeypatch, tmp_path):
    _, out, _ = trained
    monkeypatch.setattr(settings, "model_path", str(out))
    classifier.load_model.cache_clear()

    assert classifier.classifier_kind() == "trained_model"
    result = classifier.classify_message("refund chahiyo paisa firta please order 1234")
    assert result["category"] == Category.REFUND_REQUEST
    assert 0 < result["confidence_score"] <= 1
    assert result["routed_team"] == "Billing"

    # a danger word wins over whatever the model said
    text_with_scam = "refund chahiyo this is a scam"
    modelled = classifier.classify_message(text_with_scam)
    assert apply_safety_override(text_with_scam, modelled["category"], modelled["urgency"])[2] is True

    with TestClient(app) as test_client:
        assert test_client.get("/health").json()["classifier"] == "trained_model"


def test_a_broken_model_file_stops_startup_instead_of_silently_using_the_stub(tmp_path, monkeypatch):
    bad = tmp_path / "bad.joblib"
    joblib.dump({"something": "else"}, bad)
    monkeypatch.setattr(settings, "model_path", str(bad))
    classifier.load_model.cache_clear()
    with pytest.raises(RuntimeError, match="not a SajiloSupport model"):
        classifier.load_model()


def test_a_model_with_labels_outside_the_taxonomy_is_refused(trained, monkeypatch, tmp_path):
    # pretend the taxonomy later lost a category that an old model file still predicts
    _, out, _ = trained
    bundle = joblib.load(out)
    final_step = bundle["category_model"].steps[-1][1]
    final_step.classes_ = final_step.classes_.astype(object)
    final_step.classes_[0] = "retired_category"
    bad = tmp_path / "retired.joblib"
    joblib.dump(bundle, bad)
    monkeypatch.setattr(settings, "model_path", str(bad))
    classifier.load_model.cache_clear()
    with pytest.raises(RuntimeError, match="retired_category"):
        classifier.load_model()


# ---- data checks ------------------------------------------------------------------------

def test_unknown_labels_stop_training_and_say_where(tmp_path):
    data = tmp_path / "bad.csv"
    write_csv(data, [("hello there", "greeting", "low", "real"), ("my order", "wheres_my_order", "urgent", "real")])
    with pytest.raises(DataError, match=r"line 2.*unknown category 'greeting'"):
        load_labeled([data])


def test_missing_columns_are_reported(tmp_path):
    data = tmp_path / "bad.csv"
    data.write_text("text,label\nhi,x\n", encoding="utf-8")
    with pytest.raises(DataError, match="missing column"):
        load_labeled([data])


def test_duplicates_collapse_and_conflicting_labels_are_dropped(tmp_path):
    data = tmp_path / "d.csv"
    write_csv(
        data,
        [
            ("Refund chahiyo", "refund_request", "high", "real"),
            ("refund   chahiyo", "refund_request", "high", "real"),  # same text after cleanup
            ("order kaha", "wheres_my_order", "medium", "real"),
            ("order kaha", "delivery_delay", "medium", "real"),  # same text, other label
            ("not sure what this is", "general_question", "low", "real"),
        ],
        columns=("message_id", "raw_text", "category", "urgency", "source"),
    )
    rows, stats = load_labeled([data])
    assert sorted(r.text for r in rows) == ["not sure what this is", "refund chahiyo"]
    assert stats.duplicates_removed == 1 and stats.conflicting_texts_dropped == 1


def test_rows_marked_unclear_are_skipped(tmp_path):
    data = tmp_path / "u.csv"
    data.write_text("raw_text,category,urgency,notes\nmaybe this,general_question,low,unclear\nrefund please,refund_request,high,\n", encoding="utf-8")
    rows, stats = load_labeled([data])
    assert [r.text for r in rows] == ["refund please"] and stats.skipped_unclear == 1


def test_too_few_examples_per_category_is_a_clear_error(tmp_path):
    data = tmp_path / "tiny.csv"
    write_csv(data, [("a one", "refund_request", "high", "real"), ("b two", "refund_request", "high", "real"), ("c three", "wheres_my_order", "low", "real")])
    with pytest.raises(DataError, match="at least 3"):
        train([data], tmp_path / "m.joblib")


def test_gold_file_is_never_trained_on(tmp_path):
    train_csv, gold_csv = tmp_path / "train.csv", tmp_path / "gold.csv"
    rows = make_rows()
    gold_rows = rows[::14]  # one message from each category
    write_csv(train_csv, rows)
    write_csv(gold_csv, gold_rows)
    summary = train([train_csv], tmp_path / "m.joblib", gold_path=gold_csv)
    assert summary["test_set"] == "gold file"
    assert summary["test_messages"] == len(gold_rows)
    assert summary["trained_on_messages"] == len(rows) - len(gold_rows)
    assert any("also appear in the gold file" in w for w in summary["warnings"])


# ---- exporting agent corrections from the database ----------------------------------------

def test_export_only_includes_messages_with_both_labels_set_by_a_human(database, db_clean, make_user, tmp_path):
    user = make_user()
    company, other_company = uuid.uuid4(), uuid.uuid4()
    both, only_category, untouched, other = (uuid.uuid4() for _ in range(4))
    with engine.begin() as conn:
        conn.exec_driver_sql("insert into companies (id, name, slug) values (%s, 'A', 'a'), (%s, 'B', 'b')", (company, other_company))
        conn.exec_driver_sql(
            "insert into messages (id, company_id, raw_text, predicted_category, predicted_urgency) values "
            "(%s, %s, 'both labels', 'general_question', 'low'), (%s, %s, 'only category', 'general_question', 'low'), "
            "(%s, %s, 'never corrected', 'general_question', 'low'), (%s, %s, 'other company', 'general_question', 'low')",
            (both, company, only_category, company, untouched, company, other, other_company),
        )
        conn.exec_driver_sql(
            "insert into corrections (message_id, company_id, original_category, corrected_category, original_urgency, corrected_urgency, corrected_by, created_at) values "
            "(%s, %s, 'general_question', 'refund_request', 'low', null, %s, now() - interval '2 minutes'),"
            "(%s, %s, 'general_question', 'wheres_my_order', 'low', 'high', %s, now() - interval '1 minute'),"
            "(%s, %s, 'general_question', 'payment_failure', 'low', null, %s, now()),"
            "(%s, %s, 'general_question', 'fraud_alert', 'low', 'critical', %s, now())",
            (both, company, user, both, company, user, only_category, company, user, other, other_company, user),
        )

    out = tmp_path / "export.csv"
    exported, skipped = export(out)
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    by_text = {r["raw_text"]: r for r in rows}
    assert exported == 2 and skipped == 1  # 'only category' has no human urgency
    assert (by_text["both labels"]["category"], by_text["both labels"]["urgency"]) == ("wheres_my_order", "high")  # latest wins
    assert by_text["both labels"]["source"] == "agent_correction"
    assert "only category" not in by_text and "never corrected" not in by_text

    only_company, _ = export(tmp_path / "company.csv", company_id=company)
    assert only_company == 1
    assert load_labeled([out])[0]  # the export is a valid training file


# ---- the optional product-category model -----------------------------------------------------

UI_FOR = {"payment_failure": "Payment", "refund_request": "Refund", "delivery_delay": "Delivery", "order_cancellation": "Cancellation",
          "account_problem": "Account", "password_reset": "Account", "technical_issue": "Technical-Platform", "product_complaint": "Product",
          "fraud_alert": "Fraud-Safety", "subscription_issue": "Payment", "pricing_question": "Pricing-Promotion", "wheres_my_order": "Order",
          "general_question": "Other"}


def test_a_product_category_column_trains_a_third_model_the_api_uses(tmp_path, monkeypatch):
    data = tmp_path / "labeled.csv"
    write_csv(data, [(*r, UI_FOR[r[1]]) for r in make_rows()], columns=("message_id", "raw_text", "category", "urgency", "source", "ui_category"))
    out = tmp_path / "m.joblib"
    summary = train([data], out)
    assert summary["metrics"]["ui_category"]["accuracy"] > 0.8
    assert "ui_category_model" in joblib.load(out)

    monkeypatch.setattr(settings, "model_path", str(out))
    classifier.load_model.cache_clear()
    assert classifier.classify_message("refund chahiyo paisa firta please order 1234")["ui_category"] == "Refund"
    classifier.load_model.cache_clear()


def test_without_a_product_category_column_there_is_no_third_model(trained):
    _, out, summary = trained
    assert "ui_category" not in summary["metrics"] and "ui_category_model" not in joblib.load(out)


def test_an_unknown_product_category_is_reported(tmp_path):
    data = tmp_path / "bad.csv"
    write_csv(data, [("hello", "general_question", "low", "real", "Spaceships")], columns=("message_id", "raw_text", "category", "urgency", "source", "ui_category"))
    with pytest.raises(DataError, match="unknown ui_category 'Spaceships'"):
        load_labeled([data])


def test_too_few_product_category_labels_fall_back_with_a_warning(tmp_path):
    data = tmp_path / "labeled.csv"
    rows = [(*r, "Delivery" if i == 0 else "") for i, r in enumerate(make_rows())]
    write_csv(data, rows, columns=("message_id", "raw_text", "category", "urgency", "source", "ui_category"))
    out = tmp_path / "m.joblib"
    summary = train([data], out)
    assert "ui_category" not in summary["metrics"] and "ui_category_model" not in joblib.load(out)
    # one labeled row is never enough, wherever it lands


# ---- what the workspace adds to the export -----------------------------------------------------

def _company_with_messages(user):
    company = uuid.uuid4()
    with engine.begin() as conn:
        conn.exec_driver_sql("insert into companies (id, name, slug) values (%s, 'A', 'a')", (company,))
        conn.exec_driver_sql(
            "insert into messages (company_id, raw_text, predicted_category, predicted_urgency, ui_category, label_confirmed) values "
            "(%s, 'confirmed one', 'delivery_delay', 'high', 'Delivery', true), (%s, 'not reviewed', 'general_question', 'low', 'Other', false)",
            (company, company),
        )
    return company


def test_a_label_an_agent_confirmed_is_exported_with_its_product_category(database, db_clean, make_user, tmp_path):
    _company_with_messages(make_user())
    out = tmp_path / "e.csv"
    exported, skipped = export(out)
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert (exported, skipped) == (1, 0)
    assert rows[0]["raw_text"] == "confirmed one" and rows[0]["source"] == "agent_confirmed"
    assert (rows[0]["category"], rows[0]["urgency"], rows[0]["ui_category"]) == ("delivery_delay", "high", "Delivery")
    assert load_labeled([out])[0]


def test_a_company_that_turned_off_learning_from_corrections_is_left_out(database, db_clean, make_user, tmp_path):
    company = _company_with_messages(make_user())
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "insert into company_settings (company_id, workspace, taxonomy, keywords, sla, privacy, alert_rules) values (%s, '{}', '[]', '{}', '{}', %s, '{}')",
            (company, json.dumps({"retentionDays": "180", "maskPhone": False, "useCorrections": False})),
        )
    assert export(tmp_path / "e.csv")[0] == 0


def test_a_default_urgency_that_followed_a_category_change_is_not_a_human_label(database, db_clean, ws, tmp_path):
    ws.send("maile order gareko 3 din vayo ajhai aayena")
    ref = ws.inbox()["messages"][0]["id"]
    ws.client.post(f"/inbox/messages/{ref}/correct", json={"category": "Payment"}, headers=ws.h)  # urgency follows the category default
    assert export(tmp_path / "a.csv") == (0, 1)  # the agent never judged the urgency, so it is skipped
    # setting an urgency of their own makes it a human label
    ws.client.post(f"/inbox/messages/{ref}/correct", json={"urgency": "Low"}, headers=ws.h)
    exported, skipped = export(tmp_path / "b.csv")
    rows = list(csv.DictReader((tmp_path / "b.csv").open(encoding="utf-8")))
    assert (exported, skipped) == (1, 0)
    assert (rows[0]["category"], rows[0]["urgency"], rows[0]["ui_category"], rows[0]["source"]) == ("payment_failure", "low", "Payment", "agent_correction")


def test_pressing_label_is_correct_after_a_fix_makes_both_labels_human_verified(database, db_clean, ws, tmp_path):
    ws.send("maile order gareko 3 din vayo ajhai aayena")
    ref = ws.inbox()["messages"][0]["id"]
    ws.client.post(f"/inbox/messages/{ref}/correct", json={"category": "Payment"}, headers=ws.h)
    ws.client.post(f"/inbox/messages/{ref}/confirm-label", headers=ws.h)
    exported, skipped = export(tmp_path / "c.csv")
    rows = list(csv.DictReader((tmp_path / "c.csv").open(encoding="utf-8")))
    assert (exported, skipped) == (1, 0)
    assert (rows[0]["category"], rows[0]["ui_category"], rows[0]["source"]) == ("payment_failure", "Payment", "agent_confirmed")
