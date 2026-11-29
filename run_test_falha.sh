#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate

export TEMPO_SECAO=8

echo 0 > shared/contador.txt
> logs/execucao.log

echo "===== Iniciando 3 clientes ====="
python3 src/client.py 1 &
python3 src/client.py 2 &
PID2=$!
python3 src/client.py 3 &

sleep 4
echo ">>> Matando o Cliente 2 (kill -9) enquanto ele espera na fila"
kill -9 $PID2
echo "----- ls /locks (logo após o kill) -----"
python3 src/listar_fila.py

sleep 6
echo "----- ls /locks (Cliente 1 já liberou; znode do Cliente 2 ainda existe) -----"
python3 src/listar_fila.py

sleep 7
echo "----- ls /locks (sessão do Cliente 2 expirou) -----"
python3 src/listar_fila.py

wait
echo "===== RESULTADO ====="
echo "Contador final: $(cat shared/contador.txt)"
