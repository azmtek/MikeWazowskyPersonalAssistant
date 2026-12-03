import config
from base import Base
from pico import Pico


def test_base_gira_para_o_rosto_e_volta():
    p = Pico(falso=True)
    b = Base(p)
    assert b.alvo(0.5) == 0
    assert b.alvo(1.0) == config.CAMERA_ANGULO / 2
    b.atualizar(0.0, (0.95, 0.5))            # de lado: ainda espera
    assert b.angulo == 0
    b.atualizar(0.7, (0.95, 0.5))            # continua de lado: gira
    assert b.angulo > 20
    girou = b.angulo
    b.atualizar(100.0, None)
    b.atualizar(140.0, None)                 # 40 s sem ninguem: volta para frente
    assert b.angulo == 0 and girou
    b.angulo = 85
    assert b.alvo(1.0) == config.BASE_LIMITE  # nao passa do limite
    p.fechar()


def test_botao_vira_evento():
    p = Pico(falso=True)
    vistos = []
    p.ao_evento = vistos.append
    p.simular("BOTAO 3")
    p.fechar()
    assert vistos == ["BOTAO 3"]
    assert config.BOTOES[1] == "falar"


def test_painel_de_botoes_no_mike():
    import queue
    import threading
    from types import SimpleNamespace
    import mike
    mike._bip = lambda: None                          # sem barulho no teste
    olho = SimpleNamespace(dormindo=False, piscar=lambda *a: None)
    cores = []
    m = SimpleNamespace(acao=threading.Lock(), pedidos=queue.Queue(), comportamento=None, dormindo=True,
                        olho=olho, camera=None, ultima_interacao=0, botao_ate=0,
                        pico=SimpleNamespace(cor=cores.append))
    mike.Mike._evento_pico(m, "BOTAO 2")             # atalho: vai para a fila do laco principal
    assert m.pedidos.get_nowait() == config.BOTOES[2] and not m.dormindo
    mike.Mike._evento_pico(m, "BOTAO 1")             # falar: ouve sem "Mike"
    assert m.botao_ate > 0 and cores == ["azul"]
    with m.acao:                                      # ocupado: ignora o atalho
        mike.Mike._evento_pico(m, "BOTAO 3")
    assert m.pedidos.empty()
