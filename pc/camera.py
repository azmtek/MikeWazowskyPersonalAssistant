"""Camera rodando em paralelo com a voz.

Modos:
    "olhos"   -> acha seu rosto e o olho do Mike segue voce (e pisca sozinho)
    "imitar"  -> MediaPipe le seu braco e seus dedos e o braco do Mike copia (o olho continua seguindo)
    "mao"     -> so le a sua mao (pedra/papel/tesoura, contar dedos); o olho segue a mao
    "dedos"   -> le a sua mao e os dedos do Mike copiam os seus
    "corpo"   -> le a pose do seu corpo (jogo "Mike mandou"): camera.pose()

No modo "olhos" tambem le a sua expressao: sorriso (camera.sorrindo()), piscadinha
(camera.piscou_t), susto (camera.surpreso()) e olhos fechados (camera.olhos_fechados).
Quantas pessoas: camera.pessoas(). Com config.LEGENDA_GRANDE abre uma janela com legenda grande.
A mao mais recente: camera.mao() -> {dedo: curl 0..1} ou None.

Outras partes do programa podem pegar a imagem mais recente com camera.quadro()
e o rosto mais recente (cinza, 200x200) com camera.rosto_recortado().
"""
import os
import threading
import time
import urllib.request

import cv2
import numpy as np

import config
import pose_math as pm

MODELOS = {
    "pose": ("pose_landmarker_full.task",
             "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task"),
    "mao": ("hand_landmarker.task",
            "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"),
    "rosto": ("face_landmarker.task",
              "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task"),
}
SORRISO_LIMITE = 0.5           # 0..1: o quanto a boca precisa sorrir
EXPRESSAO_A_CADA = 0.1         # s entre uma leitura da expressao e outra (economiza o PC)
BRACO_DESCANSO = {"S1": 90, "S2": 10, "S3": 90, "F1": 0, "F2": 0, "F3": 0, "F4": 0}
ENVIOS_POR_SEGUNDO = 20


def caminho_modelo(chave):
    nome, url = MODELOS[chave]
    pasta = os.path.join(config.PASTA, "modelos")
    os.makedirs(pasta, exist_ok=True)
    p = os.path.join(pasta, nome)
    if not os.path.exists(p):
        print("baixando modelo", nome, "(so na primeira vez) ...")
        urllib.request.urlretrieve(url, p)
    return p


class Camera(threading.Thread):
    def __init__(self, pico, olho, indice=config.CAMERA, mostrar=config.MOSTRAR_JANELA, braco="right"):
        super().__init__(daemon=True)
        self.pico, self.olho = pico, olho
        self.base = None
        if getattr(config, "BASE_LIGADA", False):
            from base import Base
            self.base = Base(pico)
        self.indice, self.mostrar, self.braco = indice, mostrar, braco
        self.modo = "olhos"
        self.legenda = ""              # texto mostrado na janela (o que o Mike ouviu/falou)
        self.pediu_sair = False
        self.pausar_braco = False      # True enquanto uma animacao usa o braco
        self._rodando = True
        self._trava = threading.Lock()
        self._quadro = None
        self._rosto = None
        self._rosto_t = 0.0
        self._mp = None
        self._suave = pm.Smoother()
        self._detector = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        self._ultimo_envio = 0.0
        self._modo_anterior = "olhos"
        self._braco_cmd = {}
        self._maos_det = None
        self._mao = None               # ultimo curl da mao
        self._mao_t = 0.0
        self._ms = 0                   # relogio do MediaPipe (precisa sempre aumentar)
        self._suave_dedos = pm.Smoother()
        self._rosto_det = None         # MediaPipe Face Landmarker (sorriso); False = nao deu para ligar
        self._sorriso_checado = 0.0
        self._sorriso_desde = None
        self.nota_sorriso = 0.0
        self.rapido = False            # True = le a expressao em todo quadro (duelo de olhar)
        self.expr = {}                 # ultimas notas da expressao (0..1)
        self.expr_t = 0.0
        self.piscou_t = 0.0            # quando foi a ultima piscadinha (um olho so)
        self._um_olho = False
        self.olhos_fechados = False    # os dois olhos fechados agora
        self._surpresa_desde = None
        self._num_rostos, self._num_t = 0, 0.0
        self._pose_det, self._pose, self._pose_t = None, None, 0.0
        self.voz = None                # o mike.py liga isto: para mostrar "ouvindo/falando" na legenda
        self.ouviu, self.falou = "", ""

    # ---------------------------------------------------------------- para os outros modulos
    def quadro(self):
        with self._trava:
            return None if self._quadro is None else self._quadro.copy()

    def rosto_recortado(self, idade_max=0.5):
        """Ultimo rosto visto (cinza 200x200), ou None se ninguem apareceu nos ultimos `idade_max` s."""
        with self._trava:
            if self._rosto is None or time.time() - self._rosto_t > idade_max:
                return None
            return self._rosto.copy()

    def mao(self, idade_max=0.5):
        """Ultima mao vista: {dedo: curl 0..1}, ou None."""
        with self._trava:
            if self._mao is None or time.time() - self._mao_t > idade_max:
                return None
            return dict(self._mao)

    def pessoas(self, idade_max=0.6):
        """Quantos rostos a camera esta vendo agora."""
        return self._num_rostos if time.time() - self._num_t <= idade_max else 0

    def surpreso(self, segundos=0.4):
        d = self._surpresa_desde
        return d is not None and time.time() - d >= segundos

    def pose(self, idade_max=0.5):
        """Pontos do corpo (33 x [x, y], 0..1 na imagem) no modo "corpo", ou None."""
        with self._trava:
            if self._pose is None or time.time() - self._pose_t > idade_max:
                return None
            return self._pose.copy()

    def sorrindo(self, segundos=0.6):
        """True se a pessoa esta sorrindo ha pelo menos `segundos`."""
        d = self._sorriso_desde
        return d is not None and time.time() - d >= segundos

    def parar(self):
        self._rodando = False

    def _relogio(self, agora, t0):
        self._ms = max(self._ms + 1, int((agora - t0) * 1000))
        return self._ms

    # ---------------------------------------------------------------- laco principal
    def run(self):
        cap = cv2.VideoCapture(self.indice, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(self.indice)
        if not cap.isOpened():
            print("[camera] nao consegui abrir a camera", self.indice)
            return
        t0 = time.time()
        while self._rodando:
            ok, img = cap.read()
            if not ok:
                time.sleep(0.05)
                continue
            agora = time.time()
            linhas = []

            if self.modo != self._modo_anterior:
                if self._modo_anterior in ("imitar", "dedos"):
                    self.pico.mover(**BRACO_DESCANSO)
                self._modo_anterior = self.modo
                self._sorriso_desde = None

            alvo_olho, caixas = None, []
            try:
                if self.modo == "imitar":
                    alvo_olho, linhas = self._imitar(img, self._relogio(agora, t0))
                elif self.modo in ("mao", "dedos"):
                    alvo_olho, linhas = self._ler_mao(img, self._relogio(agora, t0))
                elif self.modo == "corpo":
                    alvo_olho, linhas = self._ler_corpo(img, self._relogio(agora, t0))
                else:
                    alvo_olho, caixas = self._achar_rosto(img)
                    if caixas:
                        linhas = self._ver_sorriso(img, agora)
                    else:
                        self._sorriso_desde = self._surpresa_desde = None
                        self.olhos_fechados = False
            except Exception as e:                       # MediaPipe falhou: volta para o modo simples
                print("[camera] erro no modo", self.modo, ":", e)
                self.modo = "olhos"

            angulos = self.olho.atualizar(agora, alvo_olho if config.OLHO_SEGUE_ROSTO else None)
            if self.base and self.modo == "olhos":
                self.base.atualizar(agora, alvo_olho)
            if agora - self._ultimo_envio >= 1.0 / ENVIOS_POR_SEGUNDO:
                self.pico.mover(**angulos, **self._braco_cmd)
                self._braco_cmd = {}
                self._ultimo_envio = agora

            with self._trava:
                self._quadro = img

            if self.mostrar:
                self._desenhar(img, caixas, linhas, angulos)
        cap.release()
        if self.mostrar:
            cv2.destroyAllWindows()

    # ---------------------------------------------------------------- rosto -> olho
    def _achar_rosto(self, img):
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        peq = cv2.resize(cinza, None, fx=0.5, fy=0.5)
        rostos = self._detector.detectMultiScale(peq, scaleFactor=1.15, minNeighbors=5, minSize=(40, 40))
        self._num_rostos, self._num_t = len(rostos), time.time()
        if len(rostos) == 0:
            return None, []
        caixas = [(int(x * 2), int(y * 2), int(w * 2), int(h * 2)) for x, y, w, h in rostos]
        x, y, w, h = max(caixas, key=lambda c: c[2] * c[3])          # o maior = o mais perto
        with self._trava:
            self._rosto = cv2.resize(cinza[y:y + h, x:x + w], (200, 200))
            self._rosto_t = time.time()
        H, W = img.shape[:2]
        # a camera ve voce espelhado: se voce vai para a SUA esquerda, o rosto vai para a direita da imagem
        return ((x + w / 2) / W, (y + h / 2) / H), caixas

    # ---------------------------------------------------------------- braco -> braco
    def _iniciar_mediapipe(self):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=caminho_modelo("pose")),
            running_mode=vision.RunningMode.VIDEO, num_poses=1))
        maos = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=caminho_modelo("mao")),
            running_mode=vision.RunningMode.VIDEO, num_hands=2))
        self._mp = (mp, pose, maos)

    def _imitar(self, img, ms):
        if self._mp is None:
            self._iniciar_mediapipe()
        mp, pose, maos = self._mp
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        im = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        pr = pose.detect_for_video(im, ms)
        hr = maos.detect_for_video(im, ms)
        if not pr.pose_world_landmarks:
            return None, ["nenhuma pessoa detectada"]

        mundo = np.array([[p.x, p.y, p.z] for p in pr.pose_world_landmarks[0]])
        fl, ab, co = pm.arm_angles(mundo, self.braco)
        braco = pm.HumanArm(flexion=fl, abduction=ab, elbow=co)
        if hr.hand_landmarks:
            pulso = pm.R_WRIST if self.braco == "right" else pm.L_WRIST
            wx, wy = pr.pose_landmarks[0][pulso].x, pr.pose_landmarks[0][pulso].y
            melhor = min(range(len(hr.hand_landmarks)),
                         key=lambda i: (hr.hand_landmarks[i][0].x - wx) ** 2 + (hr.hand_landmarks[i][0].y - wy) ** 2)
            mao = np.array([[p.x, p.y, p.z] for p in hr.hand_world_landmarks[melhor]])
            braco.curl = pm.finger_curls(mao)
        cmd = self._suave(pm.to_servos(braco))
        if not self.pausar_braco:
            self._braco_cmd = cmd
        nariz = pr.pose_landmarks[0][0]
        linhas = [f"voce: flex {fl:4.0f}  lado {ab:4.0f}  cotovelo {co:4.0f}",
                  "mike: " + pm.format_cmd(cmd).strip()]
        return (nariz.x, nariz.y), linhas

    # ---------------------------------------------------------------- so a mao
    def _ler_mao(self, img, ms):
        import mediapipe as mp
        if self._maos_det is None:
            from mediapipe.tasks.python import BaseOptions, vision
            self._maos_det = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=caminho_modelo("mao")),
                running_mode=vision.RunningMode.VIDEO, num_hands=1))
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        hr = self._maos_det.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ms)
        if not hr.hand_landmarks:
            return None, ["mostra a mao para a camera"]
        curl = pm.finger_curls(np.array([[p.x, p.y, p.z] for p in hr.hand_world_landmarks[0]]))
        with self._trava:
            self._mao, self._mao_t = curl, time.time()
        import gestos
        linhas = [f"dedos levantados: {gestos.contar_dedos(curl)}   jogada: {gestos.jogada(curl) or '?'}"]
        if self.modo == "dedos" and not self.pausar_braco:
            self._braco_cmd = self._suave_dedos(pm.curls_to_fingers(curl))
            linhas.append("mike: " + pm.format_cmd(self._braco_cmd).strip())
        centro = hr.hand_landmarks[0][9]                  # meio da palma
        return (centro.x, centro.y), linhas

    # ---------------------------------------------------------------- sorriso
    def _ver_sorriso(self, img, agora):
        if self._rosto_det is False or (not self.rapido and agora - self._sorriso_checado < EXPRESSAO_A_CADA):
            return [f"sorriso: {self.nota_sorriso:.2f}"] if self._rosto_det else []
        self._sorriso_checado = agora
        import mediapipe as mp
        if self._rosto_det is None:
            try:
                from mediapipe.tasks.python import BaseOptions, vision
                self._rosto_det = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
                    base_options=BaseOptions(model_asset_path=caminho_modelo("rosto")),
                    running_mode=vision.RunningMode.IMAGE, num_faces=1, output_face_blendshapes=True))
            except Exception as e:
                print("[camera] sem deteccao de sorriso:", e)
                self._rosto_det = False
                return []
        peq = cv2.resize(img, None, fx=0.5, fy=0.5)
        rgb = cv2.cvtColor(peq, cv2.COLOR_BGR2RGB)
        r = self._rosto_det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        nota = 0.0
        b = {}
        if r.face_blendshapes:
            b = {c.category_name: c.score for c in r.face_blendshapes[0]}
            nota = (b.get("mouthSmileLeft", 0) + b.get("mouthSmileRight", 0)) / 2
        self.nota_sorriso = nota
        self.expr, self.expr_t = b, agora
        self._ler_olhos_e_susto(b, agora)
        if nota >= SORRISO_LIMITE:
            if self._sorriso_desde is None:
                self._sorriso_desde = agora
        else:
            self._sorriso_desde = None
        return [f"sorriso: {nota:.2f}"]

    def _ler_olhos_e_susto(self, b, agora):
        if not b:
            self.olhos_fechados = False
            self._surpresa_desde = None
            return
        e, d = b.get("eyeBlinkLeft", 0), b.get("eyeBlinkRight", 0)
        self.olhos_fechados = e > 0.5 and d > 0.5
        um_olho = max(e, d) > 0.5 and abs(e - d) > 0.35          # um fechado e o outro aberto
        if um_olho and not self._um_olho:
            self.piscou_t = agora
        self._um_olho = um_olho
        susto = (b.get("jawOpen", 0) > 0.45 and
                 (b.get("eyeWideLeft", 0) + b.get("eyeWideRight", 0)) / 2 + b.get("browInnerUp", 0) > 0.5)
        if susto:
            if self._surpresa_desde is None:
                self._surpresa_desde = agora
        else:
            self._surpresa_desde = None

    # ---------------------------------------------------------------- corpo (jogo Mike mandou)
    def _ler_corpo(self, img, ms):
        import mediapipe as mp
        if self._pose_det is None:
            from mediapipe.tasks.python import BaseOptions, vision
            self._pose_det = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=caminho_modelo("pose")),
                running_mode=vision.RunningMode.VIDEO, num_poses=1))
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pr = self._pose_det.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ms)
        if not pr.pose_landmarks:
            return None, ["fica de frente para a camera, de corpo inteiro"]
        pts = np.array([[p.x, p.y] for p in pr.pose_landmarks[0]])
        with self._trava:
            self._pose, self._pose_t = pts, time.time()
        return (pts[0][0], pts[0][1]), ["corpo detectado"]

    # ---------------------------------------------------------------- janela
    def _desenhar(self, img, caixas, linhas, angulos):
        vista = img.copy()
        for x, y, w, h in caixas:
            cv2.rectangle(vista, (x, y), (x + w, y + h), (0, 200, 0), 2)
        vista = cv2.flip(vista, 1)
        textos = [f"modo: {self.modo}   olho: OX {angulos['OX']:.0f} OY {angulos['OY']:.0f} PAL {angulos['PAL']:.0f}"]
        textos += linhas
        if self.legenda:
            textos.append(self.legenda[:90])
        y = 24
        for t in textos:
            cv2.putText(vista, t, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 4)
            cv2.putText(vista, t, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 1)
            y += 24
        cv2.imshow("Mike (q = sair)", vista)
        if config.LEGENDA_GRANDE:
            import legenda
            cv2.imshow(legenda.JANELA, legenda.desenhar(self))
            legenda.tela_cheia_uma_vez()
        if (cv2.waitKey(1) & 0xFF) == ord("q"):
            self.pediu_sair = True
