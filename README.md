# Exclusão Mútua Distribuída com Apache ZooKeeper

**Disciplina:** Sistemas Distribuídos (2026/2)

**Aluno(a):** Nicholas Kenzo Costa Okigami - 202201659

**Professor(a):** Karlla Bianca

## 1. Descrição

Este projeto implementa um **lock distribuído** usando o Apache ZooKeeper, em Python, com a biblioteca **Kazoo**. Vários processos independentes disputam um recurso compartilhado (o arquivo `shared/contador.txt`), e o ZooKeeper garante que **apenas um processo por vez** entre na seção crítica.

O mecanismo usa **znodes efêmeros e sequenciais** dentro de `/locks`.

## 2. Estrutura do projeto

```
trabalho-zookeeper/
├── src/
│   ├── distributed_lock.py   # classe DistributedLock (algoritmo do lock)
│   ├── client.py             # processo cliente que disputa o recurso
│   └── listar_fila.py        # utilitário: lista os znodes de /locks
├── shared/
│   └── contador.txt          # recurso compartilhado (começa em 0)
├── logs/
│   └── execucao.log          # registro das execuções
├── run_test.sh               # teste concorrente (3 clientes)
├── run_test_falha.sh         # teste de falha (ordem de largada livre)
├── run_test_falha2.sh        # teste de falha (ordem de largada garantida)
├── requirements.txt          # dependências Python
└── README.md
```

## 3. Pré-requisitos

- Windows com **WSL 2** e **Ubuntu**
- **Java 17** (`openjdk-17-jdk`)
- **Apache ZooKeeper 3.9.5**
- **Python 3** com `venv` e a biblioteca **kazoo**

## 4. Instalação

### 4.1. WSL e Ubuntu (PowerShell como administrador)

```powershell
wsl --update
wsl --install -d Ubuntu
```

### 4.2. Java e ferramentas (terminal do Ubuntu)

```bash
sudo apt update
sudo apt install openjdk-17-jdk wget tar -y
java -version
```

### 4.3. ZooKeeper

```bash
cd ~
wget https://archive.apache.org/dist/zookeeper/zookeeper-3.9.5/apache-zookeeper-3.9.5-bin.tar.gz
tar -xzf apache-zookeeper-3.9.5-bin.tar.gz
cd apache-zookeeper-3.9.5-bin
```

Crie o arquivo `conf/zoo.cfg` com a configuração standalone:

```
tickTime=2000
dataDir=/tmp/zookeeper
clientPort=2181
initLimit=5
syncLimit=2
```

E o diretório de dados:

```bash
mkdir -p /tmp/zookeeper
```

| Parâmetro | Função |
|---|---|
| `tickTime` | Unidade básica de tempo do ZooKeeper (ms) |
| `dataDir` | Local de armazenamento dos dados |
| `clientPort` | Porta de conexão dos clientes |
| `initLimit` | Limite de sincronização inicial |
| `syncLimit` | Limite de sincronização entre servidor e clientes |

### 4.4. Ambiente Python

Dentro da pasta do projeto:

```bash
sudo apt install python3 python3-venv python3-pip -y
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 5. Como executar

Defina o caminho do ZooKeeper (ajuste para onde você o extraiu):

```bash
export ZK_HOME=~/apache-zookeeper-3.9.5-bin
```

### 5.1. Servidor

```bash
$ZK_HOME/bin/zkServer.sh version
$ZK_HOME/bin/zkServer.sh start
$ZK_HOME/bin/zkServer.sh status      # deve mostrar "Mode: standalone"
```

### 5.2. Cliente de linha de comando (teste da Etapa 1)

```bash
$ZK_HOME/bin/zkCli.sh -server 127.0.0.1:2181
```

```
create /teste "Hello ZooKeeper"
get /teste
ls /
delete /teste
quit
```

### 5.3. Preparar o ambiente para os testes

```bash
cd ~/trabalho-zookeeper
source venv/bin/activate
echo 0 > shared/contador.txt && > logs/execucao.log
```

A variável `TEMPO_SECAO` define quantos segundos cada cliente permanece na seção crítica (padrão: 3). Valores de 8 a 10 facilitam observar a fila.

## 6. Algoritmo do lock

Cada cliente executa:

1. **Conecta** ao ZooKeeper e garante que `/locks` existe.
2. **Solicita o lock** criando um znode efêmero e sequencial:
   `create("/locks/lock-", ephemeral=True, sequence=True)`, que resulta em, por exemplo, `/locks/lock-0000000007`.
3. **Consulta a fila** (`get_children("/locks")`) e ordena os nomes.
4. Se o seu znode é o **menor**, **adquire o lock**.
5. Caso contrário, coloca um **watch apenas no znode imediatamente anterior** da fila e aguarda a remoção dele. Observar só o anterior evita notificações desnecessárias a todos os processos.
6. Após configurar o watch, **verifica novamente a fila**. Se o anterior já tiver sumido entre a consulta e o watch, reavalia, o que evita perder uma remoção.
7. **Executa a seção crítica:** lê o contador, incrementa, grava e aguarda `TEMPO_SECAO` segundos.
8. **Libera o lock** removendo o próprio znode, o que acorda o próximo da fila.

### Tratamento de falhas

- Como o znode é **efêmero**, se o cliente morrer ou perder a sessão, o ZooKeeper o remove automaticamente e a fila continua andando.
- A classe monitora o estado da conexão. Se a sessão expira (`KazooState.LOST`), o znode é perdido e o cliente lança `LockLostError`, em vez de continuar como se ainda possuísse o lock.
- Ao final da seção crítica, o cliente confirma com `is_held()` que ainda possui o lock.

## 7. Experimentos e resultados

### 7.1. Teste 1: acesso individual

```bash
echo 0 > shared/contador.txt && > logs/execucao.log
TEMPO_SECAO=10 python3 src/client.py 1 &
sleep 3; python3 src/listar_fila.py
wait
python3 src/listar_fila.py
cat shared/contador.txt
```

**Resultado:** o cliente conecta, cria o znode, entra na seção crítica, atualiza o contador de 0 para 1 e libera o lock. A primeira listagem mostra um znode e a segunda mostra `[]` (znode removido). Contador final: **1**.

### 7.2. Teste 2: acesso concorrente (3 clientes)

**Opção A, script único:**

```bash
bash run_test.sh
```

**Opção B, três terminais independentes** (em cada um: `cd ~/trabalho-zookeeper && source venv/bin/activate && export TEMPO_SECAO=8`):

```bash
python3 src/client.py 1     # terminal 1
python3 src/client.py 2     # terminal 2
python3 src/client.py 3     # terminal 3
```

Em um quarto terminal, `python3 src/listar_fila.py` mostra a fila durante a execução.

**Resultado obtido** (`TEMPO_SECAO=8`):

| Cliente | Znode | Entrada | Saída | Contador |
|---|---|---|---|---|
| 1 | `lock-0000000010` | 18:53:07 | 18:53:15 | 0 → 1 |
| 2 | `lock-0000000011` | 18:53:15 | 18:53:23 | 1 → 2 |
| 3 | `lock-0000000012` | 18:53:23 | 18:53:32 | 2 → 3 |

Fila observada em `/locks` durante a execução:

```
['lock-0000000010', 'lock-0000000011', 'lock-0000000012']
['lock-0000000011', 'lock-0000000012']
['lock-0000000012']
[]
```

Observações:

1. Apenas um processo entrou na seção crítica por vez, sem sobreposição de horários.
2. O Cliente 2 aguardou o znode do Cliente 1, e o Cliente 3 aguardou o do Cliente 2 (cada um observa só o anterior).
3. A cada liberação, o próximo da fila adquiriu o lock.
4. Os três concluíram suas operações. Contador final: **3**.

A ordem de entrada depende de qual cliente cria o znode primeiro e pode variar entre execuções, sem afetar a correção.

### 7.3. Teste de falha: cliente morto na fila

```bash
bash run_test_falha2.sh
```

O Cliente 2 é encerrado com `kill -9` enquanto espera na fila, sem avisar o ZooKeeper.

**Resultado obtido:**

| Horário | Evento |
|---|---|
| 18:56:41 | Cliente 1 adquire o lock (`lock-0000000016`) |
| 18:56:42 | Cliente 2 entra na fila (`lock-0000000017`) |
| 18:56:43 | Cliente 3 entra na fila (`lock-0000000018`) |
| ~18:56:46 | Cliente 2 é morto com `kill -9` |
| 18:56:49 | Cliente 1 libera o lock; o znode `17` ainda existe |
| 18:56:56 | A sessão do Cliente 2 expira, o znode `17` é removido e o Cliente 3 adquire o lock |
| 18:57:04 | Cliente 3 libera o lock |

Contador final: **2** (o Cliente 2 morreu antes de entrar na seção crítica). O Cliente 3 esperou cerca de 7 s depois da liberação do Cliente 1, pelo tempo de expiração da sessão do cliente morto. A fila **não travou**, o que confirma a remoção automática do znode efêmero.

## 8. Comandos úteis

| Para quê | Comando |
|---|---|
| Ver a fila de locks | `python3 src/listar_fila.py` |
| Ver o histórico da execução | `cat logs/execucao.log` |
| Ver o contador | `cat shared/contador.txt` |
| Zerar contador e log | `echo 0 > shared/contador.txt && > logs/execucao.log` |
| Parar o servidor | `$ZK_HOME/bin/zkServer.sh stop` |

## 9. Problemas comuns

| Sintoma | Causa e solução |
|---|---|
| `ModuleNotFoundError: kazoo` | O venv não está ativo. Rode `source venv/bin/activate` |
| `ConnectionRefused` ou mensagens repetindo | O servidor está parado. Rode `zkServer.sh start` |
| `No such file or directory` em `shared/contador.txt` | Você não está em `~/trabalho-zookeeper` |
| Cliente tenta conectar na porta 2182 | Porta errada. O `clientPort` configurado é 2181 |
| `REGDB_E_CLASSNOTREG` ao instalar o WSL | Rode `wsl --update` no PowerShell como administrador e reinicie |
