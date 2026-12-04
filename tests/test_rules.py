def impostor_count(n):
    return (n - 3) // 2 + 1


def test_role_distribution_examples():
    assert [impostor_count(n) for n in (3, 4, 5, 6, 7, 8, 9, 10)] == [1, 1, 2, 2, 3, 3, 4, 4]


def test_role_distribution_stays_within_valid_range():
    for players in range(3, 101):
        impostors = impostor_count(players)
        ordinary = players - impostors
        assert impostors >= 1
        assert impostors < ordinary


def test_word_history_model_exists():
    from app.models import WordHistory
    assert WordHistory.__tablename__ == "word_history"
