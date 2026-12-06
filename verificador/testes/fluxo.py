"""Teste offline do contrato HTTP com reentrega e falha parcial na conclusão."""
import json
from collections import deque
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from entrada.api import API, ThreadingHTTPServer
from trabalhador.servico import processar


class Memoria:
    def __init__(self):
        self.itens = {}
        self.objetos = {}
        self.fila = deque()

    def registrar(self, item):
        return self.itens.setdefault(item["id"], item)

    def pedido(self, id):
        return self.itens.get(id)

    def guardar(self, chave, valor):
        self.objetos[chave] = valor

    def ler(self, chave):
        return self.objetos[chave]

    def enviar(self, id, lote):
        self.fila.append((id, lote))

    def despachado(self, id):
        self.itens[id]["enviado"] = True

    def concluir(self, id, lote):
        self.itens[id].setdefault("concluidos", set()).add(str(lote))


def main():
    memoria = Memoria()
    with ThreadingHTTPServer(("127.0.0.1", 0), API) as servidor:
        servidor.nuvem = memoria
        Thread(target=servidor.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{servidor.server_port}/verificacoes"
        textos = {p.name: p.read_text(encoding="utf8") for p in Path("turma").glob("*.txt")}
        def enviar(dados):
            req = Request(url, data=json.dumps(dados).encode(), headers={"Idempotency-Key": "teste"})
            with urlopen(req, timeout=10) as resp:
                return json.load(resp)
        def receber(sufixo):
            with urlopen(url+"/"+id+sufixo, timeout=10) as resp:
                return json.load(resp)
        id = enviar(textos)["id"]
        assert receber("")["concluidos"] == 0
        assert enviar(textos)["id"] == id
        try:
            enviar({"a": "outro", "b": "envio"})
        except HTTPError as erro:
            assert erro.code == 409
        else:
            raise AssertionError("Conteúdo diferente aceito com mesma chave")
        # Simula perda após gravar o resultado e antes de confirmar a conclusão.
        primeiro = memoria.fila[0]
        concluir = memoria.concluir
        def falhar(*args):
            raise ConnectionError("falha simulada")
        memoria.concluir = falhar
        try:
            processar(memoria, *primeiro)
        except ConnectionError:
            pass
        memoria.concluir = concluir
        for lote in [*memoria.fila, primeiro]:
            processar(memoria, *lote)
        final = receber("/resultados")
        pares = {(a,b) for a,b,_ in final["resultados"]}
        assert final["concluidos"] == 28 and final["estado"] == "concluido"
        assert len(pares) == len(final["resultados"]) == 1770
        print("OK: HTTP, 28 lotes, reentrega e 1770 pares únicos")
        servidor.shutdown()


if __name__ == "__main__":
    main()
