#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate

export TEMPO_SECAO=${TEMPO_SECAO:-8}

echo 0 > shared/contador.txt
> logs/execucao.log

echo "===== Iniciando 3 clientes ====="
python3 src/client.py 1 &
python3 src/client.py 2 &
python3 src/client.py 3 &

sleep 3
for i in 1 2 3; do
  echo "----- ls /locks -----"
  python3 src/listar_fila.py
  sleep "$TEMPO_SECAO"
done

wait
echo "===== RESULTADO ====="
echo "Contador final: $(cat shared/contador.txt)"
