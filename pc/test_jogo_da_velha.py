from jogo_da_velha import melhor_jogada, vencedor


def test_vencedor():
    assert vencedor(["X", "X", "X", "", "", "", "", "", ""]) == "X"
    assert vencedor(["X", "O", "X", "X", "O", "O", "O", "X", "X"]) == "empate"
    assert vencedor([""] * 9) is None


def test_mike_ganha_quando_pode_e_bloqueia():
    assert melhor_jogada(["O", "O", "", "X", "X", "", "", "", ""]) == 2      # ganhar
    assert melhor_jogada(["X", "X", "", "", "O", "", "", "", ""]) == 2       # bloquear
