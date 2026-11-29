import threading
import logging

from kazoo.client import KazooClient, KazooState
from kazoo.exceptions import NoNodeError

logging.basicConfig()  # evita aviso do kazoo sobre falta de logger


class LockLostError(Exception):
    """A sessão expirou e o znode efêmero foi perdido: o lock não é mais nosso."""


class DistributedLock:
    def __init__(self, client_id, hosts="127.0.0.1:2181",
                 lock_path="/locks", prefix="lock-"):
        self.client_id = client_id
        self.lock_path = lock_path
        self.prefix = prefix
        self.zk = KazooClient(hosts=hosts)
        self.node = None                      # caminho completo do meu znode
        self._session_lost = threading.Event()

    # --- conexão ---------------------------------------------------------
    def connect(self):
        self.zk.add_listener(self._on_state_change)
        self.zk.start(timeout=10)
        self.zk.ensure_path(self.lock_path)   # cria /locks se não existir

    def close(self):
        self.zk.stop()
        self.zk.close()

    def _on_state_change(self, state):
        if state == KazooState.LOST:          # sessão expirou: znode efêmero sumiu
            self._session_lost.set()
        elif state == KazooState.SUSPENDED:   # conexão caiu, sessão ainda pode voltar
            print(f"[{self.client_id}] AVISO: conexão suspensa com o ZooKeeper")

    # --- lock ------------------------------------------------------------
    def acquire(self):
        self._session_lost.clear()

        # 1. cria znode efêmero + sequencial: /locks/lock-0000000007
        self.node = self.zk.create(
            f"{self.lock_path}/{self.prefix}",
            ephemeral=True,
            sequence=True,
        )
        meu_nome = self.node.split("/")[-1]
        print(f"[{self.client_id}] znode criado: {meu_nome}")

        while True:
            if self._session_lost.is_set():
                raise LockLostError("sessão expirou enquanto aguardava o lock")

            # 2. consulta a fila (nomes têm 10 dígitos, então ordenar texto basta)
            fila = sorted(self.zk.get_children(self.lock_path))
            if meu_nome not in fila:
                raise LockLostError("meu znode desapareceu")
            posicao = fila.index(meu_nome)

            # 3. menor número = dono do lock
            if posicao == 0:
                return True

            # 4. observa só o znode imediatamente anterior
            anterior = fila[posicao - 1]
            print(f"[{self.client_id}] aguardando {anterior} (posição {posicao + 1} na fila)")
            removido = threading.Event()
            stat = self.zk.exists(
                f"{self.lock_path}/{anterior}",
                watch=lambda evento: removido.set(),
            )

            # 5. se o anterior já sumiu entre a consulta e o watch, reavalia a fila
            if stat is None:
                continue

            # 6. espera o watch disparar (acorda a cada 1 s para checar a sessão)
            while not removido.wait(timeout=1):
                if self._session_lost.is_set():
                    raise LockLostError("sessão expirou enquanto aguardava o lock")
            # volta ao topo do loop e consulta a fila de novo

    def is_held(self):
        """True só se a sessão está viva e meu znode ainda existe."""
        if self.node is None or self._session_lost.is_set():
            return False
        try:
            return self.zk.exists(self.node) is not None
        except Exception:
            return False

    def release(self):
        if self.node is None:
            return
        try:
            self.zk.delete(self.node)
        except NoNodeError:
            pass                              # já tinha sumido (sessão perdida)
        finally:
            self.node = None