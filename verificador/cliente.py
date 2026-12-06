import argparse
import json
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

parser = argparse.ArgumentParser()
parser.add_argument("url")
parser.add_argument("pasta", type=Path)
parser.add_argument("chave")
args = parser.parse_args()
textos = {p.name: p.read_text(encoding="utf-8-sig") for p in args.pasta.glob("*.txt")}
req = Request(args.url.rstrip("/")+"/verificacoes", data=json.dumps(textos).encode(),
              headers={"Content-Type": "application/json", "Idempotency-Key": args.chave})
for tentativa in range(4):
    try:
        with urlopen(req, timeout=45) as resposta:
            id = json.load(resposta)["id"]
        print("Acompanhamento:", req.full_url+"/"+id)
        print("Resultados:", req.full_url+"/"+id+"/resultados")
        break
    except HTTPError as erro:
        if erro.code < 500 or tentativa == 3:
            raise
    except (URLError, TimeoutError):
        if tentativa == 3:
            raise
    time.sleep(2**tentativa)
