import pytest

from akagrep.notations import load_notations
from akagrep.search import Searcher, read_query


@pytest.fixture
def labels(request):
    """Look for a value in a line, only with the NOTATION that the test file imports.

    labels("10.1.2.3", "peer=167838211") returns ["decimal number"].
    """
    notation = request.module.NOTATION

    def look_for(value, line):
        queries = read_query(value, [notation, *load_notations().values()], notation.kind.name)
        return [hit.label for hit in Searcher(queries, [notation]).search(line)]

    return look_for
