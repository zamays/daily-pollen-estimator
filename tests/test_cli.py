"""The CLI parser accepts every command (no network needed)."""

import pytest

from pollen.cli import build_parser


@pytest.mark.parametrize("argv", [
    ["stations"], ["load", "--station", "PBE"], ["top", "--taxon", "grass", "--year", "2024", "-k", "3"],
    ["season", "--since", "2015"], ["evaluate", "--taxon", "alder", "--test-from", "2024"], ["forecast", "--days", "2"],
])
def test_parser_accepts_commands(argv):
    args = build_parser().parse_args(argv)
    assert callable(args.func)


def test_parser_rejects_unknown_taxon():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["top", "--taxon", "ragweed"])
