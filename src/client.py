import os
import sys
import time
from datetime import datetime

from distributed_lock import DistributedLock, LockLostError

BASE = os.path.dirname(os.path.abspath(__file__))
ARQUIVO = os.path.join(BASE, "..", "shared", "contador.txt")
LOG_DIR = os.path.join(BASE, "..", "logs")
TEMPO_SECAO_CRITICA = int(os.environ.get("TEMPO_SECAO", 3))


def log(cliente, msg):
    linha = f"{datetime.now():%H:%M:%S} [{cliente}] {msg}"
    print(linha, flush=True)
    with open(os.path.join(LOG_DIR, "execucao.log"), "a") as f:
        f.write(linha + "\n")


def secao_critica(cliente):
    with open(ARQUIVO) as f:
        atual = int(f.read().strip())
    log(cliente, f"Contador atual: {atual}")

    novo = atual + 1
    with open(ARQUIVO, "w") as f:
        f.write(str(novo))
    log(cliente, f"Contador atualizado: {novo}")

    time.sleep(TEMPO_SECAO_CRITICA)  # simula operação demorada


def main():
    if len(sys.argv) < 2:
        print("Uso: python3 src/client.py <identificador>   ex.: python3 src/client.py 1")
        sys.exit(1)

    cliente = f"Cliente {sys.argv[1]}"
    lock = DistributedLock(client_id=cliente)

    try:
        log(cliente, "Conectando ao ZooKeeper...")
        lock.connect()

        log(cliente, "Solicitando lock...")
        lock.acquire()
        log(cliente, "Entrou na seção crítica.")

        secao_critica(cliente)

        if not lock.is_held():
            log(cliente, "ERRO: perdeu o lock durante a seção crítica!")
        lock.release()
        log(cliente, "Liberou o lock.")
    except LockLostError as e:
        log(cliente, f"ERRO: lock perdido ({e})")
    finally:
        lock.close()


if __name__ == "__main__":
    main()