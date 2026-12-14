from backoffice_doc_ai.evaluate import prf, same
from backoffice_doc_ai.rules import Prediction
from backoffice_doc_ai.schema import DocType, Gold


def test_precision_recall_f1_by_hand() -> None:
    golds = ["a", "a", "a", "b", "b"]
    preds = ["a", "a", "b", "b", "a"]
    a = prf(golds, preds, ["a", "b"])["a"]
    assert (a["precision"], a["recall"], a["n"]) == (2 / 3, 2 / 3, 3)
    assert a["f1"] == 2 / 3


def test_class_never_predicted_has_no_precision() -> None:
    assert prf(["a", "a"], ["a", "a"], ["a", "b"])["b"]["precision"] is None


def test_issuer_ignores_case_but_amount_does_not_round() -> None:
    gold = Gold(id="x", language="de", doc_type=DocType.INVOICE, issuer="Muster AG", amount="10.00")
    pred = Prediction(doc_type="invoice", issuer="MUSTER AG", amount="10.01")
    assert same("issuer", gold, pred)
    assert not same("amount", gold, pred)
