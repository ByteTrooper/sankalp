from sankalp import cli


def test_parser_requires_a_command():
    parser = cli.build_parser()
    try:
        parser.parse_args([])
    except SystemExit as exc:
        assert exc.code == 2
    else:  # pragma: no cover
        raise AssertionError("an empty command line should fail")


def test_add_then_summary(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert cli.main(["--db", db, "add", "Read 20 pages", "--language", "hi-IN"]) == 0
    assert cli.main(["--db", db, "checkin", "1", "did it"]) == 0
    assert cli.main(["--db", db, "summary", "1"]) == 0
    out = capsys.readouterr().out
    assert "streak 1" in out
