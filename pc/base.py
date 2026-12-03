"""Base que gira (motor de passo na Pico). O olho segue o rosto; se a pessoa fica muito para o lado,
o corpo inteiro vira para ela, e o olho volta para o meio sozinho (porque o rosto vai para o centro da imagem).

    base = Base(pico)
    base.atualizar(agora, rosto)      # rosto = (x, y) de 0 a 1 na imagem da camera, ou None

Liga no config.py: BASE_LIGADA = True.
"""
import config


class Base:
    def __init__(self, pico):
        self.pico = pico
        self.angulo = 0.0               # onde a base esta (graus, 0 = de frente)
        self._lado_desde = None
        self._parado_ate = 0.0
        self._sem_rosto_desde = None
        pico.enviar("BASE0")            # onde ela esta agora vira o zero

    def alvo(self, rosto_x):
        """Para onde girar (graus) para o rosto ficar no meio. Pura: da para testar."""
        desvio = (rosto_x - 0.5) * config.CAMERA_ANGULO
        if config.BASE_INVERTER:
            desvio = -desvio
        return max(-config.BASE_LIMITE, min(config.BASE_LIMITE, self.angulo + desvio))

    def girar(self, graus):
        self.angulo = graus
        self.pico.mover(BASE=round(graus * config.BASE_PASSOS_POR_GRAU))

    def atualizar(self, agora, rosto):
        if agora < self._parado_ate:                 # girando: a imagem esta mexendo, espera
            return
        if rosto is None:
            self._lado_desde = None
            if self._sem_rosto_desde is None:
                self._sem_rosto_desde = agora
            if agora - self._sem_rosto_desde > 30 and self.angulo:   # ninguem: volta para frente
                self.girar(0)
                self._parado_ate = agora + 3
            return
        self._sem_rosto_desde = None
        if abs(rosto[0] - 0.5) < 0.22:               # rosto perto do meio: o olho da conta
            self._lado_desde = None
            return
        if self._lado_desde is None:
            self._lado_desde = agora
        if agora - self._lado_desde < 0.6:           # precisa ficar de lado um pouquinho
            return
        novo = self.alvo(rosto[0])
        if abs(novo - self.angulo) >= 5:
            passos = abs(novo - self.angulo) * config.BASE_PASSOS_POR_GRAU
            self.girar(novo)
            self._parado_ate = agora + 0.4 + passos * 0.002   # 2 ms por passo na Pico
        self._lado_desde = None
