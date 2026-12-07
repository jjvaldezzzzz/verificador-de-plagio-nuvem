"""Mede uma verificação com textos sintéticos reproduzíveis."""
import argparse
import json
import random
import subprocess
import sys
import time
import uuid
from http.client import IncompleteRead
from itertools import combinations
from urllib.error import HTTPError, URLError
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


def gerar(pasta, kib, quantidade=60):
    rng = random.Random(20261207)
    vocabulario = ("amostra cidade equipe modelo análise pesquisa valor tempo rio escola "
                   "estudo medida dado fonte série frequência registro média turma teste").split()
    primeiro = ""
    for indice in range(quantidade):
        palavras = []
        tamanho = 0
        while tamanho < kib * 1024:
            frase = " ".join(rng.choices(vocabulario, k=6)) + f" registro{rng.randrange(100000)}."
            palavras.append(frase)
            tamanho += len(frase.encode()) + 1
        texto = " ".join(palavras)
        if indice == 0:
            primeiro = texto
        if indice == 1:
            palavras_base = primeiro.split()
            texto = " ".join(palavras_base[:len(palavras_base)*9//10] + texto.split()[:len(palavras_base)//10])
        (pasta / f"{indice+1:02}.txt").write_text(texto, encoding="utf-8")


def medir(url, pasta):
    inicio = time.monotonic()
    cliente = Path(__file__).with_name("cliente.py")
    saida = subprocess.check_output([sys.executable, str(cliente), url, str(pasta), uuid.uuid4().hex],
                                    text=True)
    print(saida, flush=True)
    consulta = next(linha.split(": ", 1)[1] for linha in saida.splitlines()
                    if linha.startswith("Acompanhamento:"))
    acompanhar(consulta, pasta, inicio)


def consultar(url, timeout):
    for tentativa in range(4):
        try:
            with urlopen(url, timeout=timeout) as resposta:
                return json.load(resposta)
        except (HTTPError, URLError, TimeoutError, ConnectionError, IncompleteRead) as erro:
            if isinstance(erro, HTTPError) and erro.code < 500:
                raise SystemExit(f"Consulta recusada: {erro}") from erro
            if tentativa == 3:
                raise SystemExit(f"Consulta indisponível. Retome pelo link de acompanhamento. {erro}") from erro
            print(f"Falha na consulta. Nova tentativa em {2**tentativa}s.", flush=True)
            time.sleep(2**tentativa)


def acompanhar(consulta, pasta, inicio=None):
    retomado = inicio is None
    if retomado:
        inicio = time.monotonic()
    while True:
        estado = consultar(consulta, 20)
        segundos = time.monotonic() - inicio
        print(f"{segundos:.1f}s | {estado['concluidos']}/{estado['lotes']} lotes", flush=True)
        if estado["estado"] == "concluido":
            break
        if segundos > 300:
            raise SystemExit("Limite de acompanhamento atingido. Consulte a URL acima.")
        time.sleep(1)
    linhas = consultar(consulta+"/resultados", 60)["resultados"]
    arquivos = sorted(pasta.glob("*.txt"))
    esperados = set(combinations([p.name for p in arquivos], 2))
    encontrados = {tuple(sorted((a,b))) for a,b,_ in linhas}
    if encontrados != esperados or len(linhas) != len(esperados):
        raise SystemExit("Resultados incompletos ou duplicados.")
    total = sum(p.stat().st_size for p in arquivos)
    campo_tempo = "SegundosDesdeRetomada" if retomado else "TempoSegundos"
    print(f"Arquivos={len(arquivos)} TotalKiB={total/1024:.1f} {campo_tempo}={segundos:.1f} "
          f"Lotes={estado['concluidos']}/{estado['lotes']} ParesUnicos={len(encontrados)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--retomar", action="store_true", help="Usa a URL de acompanhamento sem enviar pedido")
    parser.add_argument("--kib", type=int, default=16, help="KiB aproximados por texto (1 a 64)")
    parser.add_argument("--arquivos", type=int, default=60, help="Quantidade de textos (2 a 200)")
    args = parser.parse_args()
    if not 2 <= args.arquivos <= 200:
        parser.error("Escolha de 2 a 200 arquivos.")
    if not 1 <= args.kib <= 64:
        parser.error("Escolha de 1 a 64 KiB por texto.")
    with TemporaryDirectory() as destino:
        pasta = Path(destino)
        gerar(pasta, args.kib, args.arquivos)
        textos = {p.name: p.read_text(encoding="utf-8") for p in pasta.glob("*.txt")}
        if len(json.dumps(textos).encode()) > 8_000_000:
            parser.error("Pedido acima do limite da API. Reduza --arquivos ou --kib.")
        if args.retomar:
            acompanhar(args.url.rstrip('/'), pasta)
        else:
            medir(args.url, pasta)
