from backoffice_doc_ai.evaluate import evaluate, prf, same
from backoffice_doc_ai.rules import Prediction
from backoffice_doc_ai.schema import DocType, Document, Gold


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


def test_amount_split_separates_real_from_null_matches() -> None:
    def inv(id_: str, amount: str | None) -> Document:
        gold = Gold(id=id_, language="en", doc_type=DocType.INVOICE, issuer="A", amount=amount)
        return Document(gold=gold, text="")

    docs = [inv("a", "10.00"), inv("b", "20.00"), inv("c", None), inv("d", None)]
    preds = [
        Prediction(doc_type="invoice", issuer="A", amount="10.00"),
        Prediction(doc_type="invoice", issuer="A", amount=None),
        Prediction(doc_type="invoice", issuer="A", amount=None),
        Prediction(doc_type="invoice", issuer="A", amount="5.00"),
    ]
    split = evaluate(docs, preds)["amount_split"]
    assert split == {
        "gold_has_amount": 2,
        "read_correctly": 1,
        "gold_null_and_null_predicted": 1,
        "gold_null_but_value_predicted": 1,
    }
