from optistore.cli import main


def test_stats(folder, capsys):
    assert main(["stats", str(folder)]) == 0

    output = capsys.readouterr().out
    assert "files: 4" in output
    assert ".txt" in output


def test_scan_lists_duplicates(folder, capsys, monkeypatch, session_factory):
    url = session_factory.kw["bind"].url.render_as_string()
    monkeypatch.setenv("OPTISTORE_DATABASE_URL", url)

    assert main(["scan", str(folder)]) == 0

    output = capsys.readouterr().out
    assert "scan done: 4 files (4 new" in output
    assert "groups of duplicates: 1, reclaimable: 27 B" in output


def test_a_missing_folder_is_a_clear_error(tmp_path, capsys):
    assert main(["stats", str(tmp_path / "nowhere")]) == 2
    assert "not a folder" in capsys.readouterr().out
