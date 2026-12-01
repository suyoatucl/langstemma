from langstemma.align.segments import GAP, align, asjp_symbols, correspondences, similarity


def test_asjp_symbols_keep_modifiers_attached():
    assert asjp_symbols('io* kw~a t"') == ["i", "o*", "k", "w~", "a", 't"']


def test_alignment_with_gap():
    assert align(list("Suei"), list("Sui")) == [("S", "S"), ("u", "u"), ("e", GAP), ("i", "i")]


def test_similarity_bounds():
    assert similarity([], []) == 1.0
    assert similarity(list("abc"), list("abc")) == 1.0
    assert similarity(list("pa"), list("ki")) == 0.0


def test_correspondences_count_mismatches():
    c = correspondences([(list("Sei"), list("SEi")), (list("de"), list("dE"))])
    assert c[("e", "E")] == 2
