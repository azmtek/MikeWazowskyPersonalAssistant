from pico import dividir


def test_dividir_entre_duas_picos():
    a = {"OX", "OY", "PAL", "MIC", "S1", "S2", "S3"}
    b = {"F1", "F2", "F3", "F4"}
    pa, pb = dividir({"OX": 90, "F1": 10, "S3": 40}, [a, b])
    assert pa == {"OX": 90, "S3": 40}
    assert pb == {"F1": 10}


def test_pico_sem_quem_recebe_tudo():
    (p,) = dividir({"OX": 90, "F1": 10}, [None])
    assert p == {"OX": 90, "F1": 10}
