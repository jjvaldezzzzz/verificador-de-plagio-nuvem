import json
import logging
import socket
import time
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, islice

from entrada.api import TAMANHO
from trabalhador.comparar import comparar_bloco, iniciar, preparar


def processar(nuvem, id, lote):
    if str(lote) in nuvem.pedido(id).get("concluidos", set()):
        return
    textos = nuvem.ler(f"{id}/textos.json")
    dados = {nome: preparar(texto) for nome, texto in textos.items()}
    pares = list(islice(combinations(sorted(dados), 2), lote*TAMANHO, (lote+1)*TAMANHO))
    meio = (len(pares)+1)//2
    with ProcessPoolExecutor(2, initializer=iniciar, initargs=(dados,)) as pool:
        partes = pool.map(comparar_bloco, (pares[:meio], pares[meio:]))
        linhas = [linha for parte in partes for linha in parte]
    nuvem.guardar(f"{id}/resultados/{lote}.json", linhas)
    nuvem.concluir(id, lote)


def executar(nuvem):
    while True:
        try:
            resposta = nuvem.sqs.receive_message(QueueUrl=nuvem.fila, WaitTimeSeconds=10,
                                                  MaxNumberOfMessages=1)
            for msg in resposta.get("Messages", []):
                id, lote = json.loads(msg["Body"])
                logging.info("Iniciando %s lote %s em %s", id, lote, socket.gethostname())
                processar(nuvem, id, lote)
                nuvem.sqs.delete_message(QueueUrl=nuvem.fila, ReceiptHandle=msg["ReceiptHandle"])
        except Exception:
            logging.exception("Falha no ciclo do trabalhador")
            time.sleep(2)


if __name__ == "__main__":
    from nuvem import Nuvem
    logging.basicConfig(level=logging.INFO)
    executar(Nuvem())
