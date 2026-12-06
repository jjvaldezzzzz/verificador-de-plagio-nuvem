import hashlib
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from trabalhador.comparar import preparar

TAMANHO = 64


class Conflito(Exception):
    pass


def enviar(nuvem, chave, textos):
    if not chave or len(chave) > 200:
        raise ValueError("Informe Idempotency-Key com até 200 caracteres.")
    if not isinstance(textos, dict) or not 2 <= len(textos) <= 200:
        raise ValueError("Envie de 2 a 200 textos em um objeto JSON.")
    for nome, texto in textos.items():
        if not nome or not isinstance(texto, str):
            raise ValueError("Cada trabalho precisa de nome e conteúdo textual.")
        preparar(texto)
    id = hashlib.sha256(chave.encode()).hexdigest()
    assinatura = hashlib.sha256(json.dumps(textos, sort_keys=True).encode()).hexdigest()
    total = len(textos) * (len(textos) - 1) // 2
    lotes = (total + TAMANHO - 1) // TAMANHO
    item = nuvem.registrar(dict(id=id, assinatura=assinatura, pares=total, lotes=lotes))
    if item["assinatura"] != assinatura:
        raise Conflito("Esta chave já identifica outro conteúdo.")
    if not item.get("enviado"):
        nuvem.guardar(f"{id}/textos.json", textos)
        for lote in range(lotes):
            nuvem.enviar(id, lote)
        nuvem.despachado(id)
    return {"id": id, "pares": total, "lotes": lotes}


def consultar(nuvem, id, resultados=False):
    item = nuvem.pedido(id)
    if not item:
        return 404, {"erro": "Pedido desconhecido."}
    feitos = len(item.get("concluidos", []))
    lotes = int(item["lotes"])
    estado = {"id": id, "concluidos": feitos, "lotes": lotes, "pares": int(item["pares"]),
              "estado": "concluido" if feitos == lotes else "processando"}
    if resultados and feitos == lotes:
        linhas = []
        for lote in range(lotes):
            linhas.extend(nuvem.ler(f"{id}/resultados/{lote}.json"))
        estado["resultados"] = sorted(linhas, key=lambda x: (-x[2], x[0], x[1]))
    return (202 if resultados and feitos < lotes else 200), estado


class API(BaseHTTPRequestHandler):
    def responder(self, status, dados):
        corpo = json.dumps(dados).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_POST(self):
        if self.path != "/verificacoes":
            return self.responder(404, {})
        try:
            tamanho = int(self.headers.get("Content-Length", "0"))
            if not 0 < tamanho <= 8000000:
                return self.responder(413, {"erro": "Envie até 8 MB."})
            dados = json.loads(self.rfile.read(tamanho))
            resposta = enviar(self.server.nuvem, self.headers.get("Idempotency-Key"), dados)
            self.responder(202, resposta)
        except ValueError as erro:
            self.responder(400, {"erro": str(erro)})
        except Conflito as erro:
            self.responder(409, {"erro": str(erro)})
        except Exception:
            logging.exception("Falha no envio")
            self.responder(503, {"erro": "Repita o envio com a mesma chave."})

    def do_GET(self):
        if self.path == "/saude":
            return self.responder(200, {"ok": True})
        rota = re.fullmatch(r"/verificacoes/([a-f0-9]{64})(/resultados)?", self.path)
        if not rota:
            return self.responder(404, {})
        try:
            self.responder(*consultar(self.server.nuvem, rota[1], bool(rota[2])))
        except Exception:
            logging.exception("Falha na consulta")
            self.responder(503, {"erro": "Consulta indisponível."})


if __name__ == "__main__":
    from nuvem import Nuvem
    servidor = ThreadingHTTPServer(("0.0.0.0", 8000), API)
    servidor.nuvem = Nuvem()
    servidor.serve_forever()
