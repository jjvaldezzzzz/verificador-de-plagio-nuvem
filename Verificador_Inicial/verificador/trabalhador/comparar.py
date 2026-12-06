"""Compara arquivos UTF-8 por blocos de pares. Requer Python 3.9+."""
import argparse
import csv
import re
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

documentos = {}


def preparar(texto):
    palavras = re.findall(r"[^\W_]+", unicodedata.normalize("NFC", texto.casefold()))
    if not palavras:
        raise ValueError("Texto sem palavras")
    largura = min(3, len(palavras))
    return set(zip(*(palavras[i:] for i in range(largura))))


def iniciar(dados):
    global documentos
    documentos = dados


def comparar_bloco(pares):
    resultados = []
    for nome_a, nome_b in pares:
        a, b = documentos[nome_a], documentos[nome_b]
        score = len(a & b) / len(a | b)
        resultados.append((nome_a, nome_b, score))
    return resultados


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pasta", type=Path)
    parser.add_argument("--processos", type=int, default=2)
    parser.add_argument("--saida", type=Path, default=Path("resultado.csv"))
    args = parser.parse_args()
    dados = {}
    for arquivo in sorted(args.pasta.glob("*.txt")):
        try:
            dados[arquivo.name] = preparar(arquivo.read_text(encoding="utf-8-sig"))
        except ValueError as erro:
            parser.error(f"{arquivo}: {erro}")
    if len(dados) < 2 or args.processos < 1:
        parser.error("Use pelo menos dois textos e um processo.")
    pares = list(combinations(dados, 2))
    tamanho = min(32, max(1, len(pares) // args.processos))
    blocos = [pares[i:i+tamanho] for i in range(0, len(pares), tamanho)]
    with ProcessPoolExecutor(args.processos, initializer=iniciar, initargs=(dados,)) as pool:
        linhas = [linha for bloco in pool.map(comparar_bloco, blocos) for linha in bloco]
    linhas.sort(key=lambda linha: -linha[2])
    with args.saida.open("w", encoding="utf-8", newline="") as destino:
        escritor = csv.writer(destino)
        escritor.writerow(("texto_a", "texto_b", "jaccard"))
        escritor.writerows(linhas)
    print(f"{len(dados)} textos, {len(linhas)} pares. Resultado em {args.saida}")


if __name__ == "__main__":
    main()
