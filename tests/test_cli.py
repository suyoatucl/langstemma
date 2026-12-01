from pathlib import Path

from langstemma.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_witnesses_lists_the_project_manifest(capsys):
    code = main(["witnesses", "--manifest", str(ROOT / "witnesses" / "manifest.yaml"),
                 "--lock", str(ROOT / "witnesses" / "manifest.lock.yaml")])
    out = capsys.readouterr().out
    assert code == 0
    for wid in ("liusinitic", "asjp", "polyglottaafricana", "hf-wobe-asjp", "clts"):
        assert wid in out


def test_errors_are_reported_without_traceback(tmp_path, capsys):
    code = main(["witnesses", "--manifest", str(tmp_path / "absent.yaml")])
    assert code == 2
    assert "error:" in capsys.readouterr().err
