from kazoo.client import KazooClient

zk = KazooClient(hosts="127.0.0.1:2181")
zk.start(timeout=5)
print(sorted(zk.get_children("/locks")))
zk.stop()
zk.close()