"""Machine-learning layer tests (Member 2's module). Owner: Member 6."""
import pandas as pd
import pytest

from backend import config
from backend.ml import DatasetError, ModelRegistry, generate_synthetic_dataset, parse_uploaded_file, prepare_training_data

from conftest import FAILING, HEALTHY


@pytest.fixture(scope="module")
def trained():
    data = generate_synthetic_dataset()
    reg = ModelRegistry()
    reg.train(data[config.FEATURES], data[config.TARGET], source="synthetic")
    return reg


def test_synthetic_dataset_shape_and_balance():
    data = generate_synthetic_dataset(1000)
    assert list(data.columns) == [*config.FEATURES, config.TARGET]
    assert 0.2 < data[config.TARGET].mean() < 0.8  # both classes well represented


def test_models_beat_baseline(trained):
    for name in config.MODEL_NAMES:
        m = trained.metrics[name]
        assert m["accuracy"] > 75, f"{name} accuracy too low: {m}"
        assert set(m) == {"accuracy", "precision", "recall", "f1_score"}


def test_predictions_are_sensible(trained):
    healthy = trained.predict("Random Forest", HEALTHY)
    failing = trained.predict("Random Forest", FAILING)
    assert healthy["status"] == "Normal" and failing["status"] == "At-Risk"
    assert failing["risk_probability"] > healthy["risk_probability"]
    assert {d["feature"] for d in failing["drivers"]} & {"temperature", "vibration"}
    assert 50 <= failing["confidence"] <= 100


def test_save_and_load_roundtrip(trained, tmp_path):
    trained.save(tmp_path)
    loaded = ModelRegistry()
    assert loaded.load(tmp_path)
    assert loaded.predict("Decision Tree", FAILING)["label"] == trained.predict("Decision Tree", FAILING)["label"]


def test_parse_semicolon_csv_with_aliases():
    csv = "Temp;Vibration;Pressure;Humidity;Operating Hours;Load;RPM;Status\n" + \
          "\n".join(f"{60 + i};{0.5 + i / 50};110;40;{i * 10};50;1500;{'At-Risk' if i % 2 else 'Normal'}" for i in range(40))
    X, y = prepare_training_data(parse_uploaded_file("data.csv", csv.encode()))
    assert list(X.columns) == config.FEATURES and len(X) == 40 and set(y) == {0, 1}


def test_excel_upload(tmp_path):
    data = generate_synthetic_dataset(60)
    path = tmp_path / "d.xlsx"
    data.to_excel(path, index=False)
    X, y = prepare_training_data(parse_uploaded_file("d.xlsx", path.read_bytes()))
    assert len(X) == 60


@pytest.mark.parametrize("content,message", [
    (b"a,b\n1,2\n", "Missing required column"),
    (pd.DataFrame({**{f: [1.0] * 40 for f in config.FEATURES}}).to_csv(index=False).encode(), "No label column"),
    (pd.DataFrame({**{f: [1.0] * 40 for f in config.FEATURES}, "target": [0] * 40}).to_csv(index=False).encode(), "both classes"),
    (pd.DataFrame({**{f: [1.0] * 5 for f in config.FEATURES}, "target": [0, 1, 0, 1, 0]}).to_csv(index=False).encode(), "at least"),
])
def test_bad_datasets_are_rejected_with_clear_messages(content, message):
    with pytest.raises(DatasetError, match=message):
        prepare_training_data(parse_uploaded_file("x.csv", content))


def test_unsupported_extension():
    with pytest.raises(DatasetError, match="Unsupported"):
        parse_uploaded_file("x.json", b"{}")
