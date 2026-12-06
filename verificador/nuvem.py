import json
import os

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError


class Nuvem:
    def __init__(self):
        config = Config(region_name="us-east-1", connect_timeout=3, read_timeout=20,
                        retries={"mode": "standard", "total_max_attempts": 4})
        self.s3 = boto3.client("s3", config=config)
        self.sqs = boto3.client("sqs", config=config)
        self.tabela = boto3.resource("dynamodb", config=config).Table(os.environ["TABELA"])
        self.bucket = os.environ["BUCKET"]
        self.fila = os.environ["FILA"]

    def guardar(self, caminho, dados):
        self.s3.put_object(Bucket=self.bucket, Key=caminho, Body=json.dumps(dados).encode())

    def ler(self, caminho):
        return json.loads(self.s3.get_object(Bucket=self.bucket, Key=caminho)["Body"].read())

    def pedido(self, id):
        return self.tabela.get_item(Key={"id": id}, ConsistentRead=True).get("Item")

    def registrar(self, item):
        try:
            self.tabela.put_item(Item=item, ConditionExpression="attribute_not_exists(id)")
        except ClientError as erro:
            if erro.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
        return self.pedido(item["id"])

    def enviar(self, id, lote):
        self.sqs.send_message(QueueUrl=self.fila, MessageBody=json.dumps([id, lote]))

    def despachado(self, id):
        self.tabela.update_item(Key={"id": id}, UpdateExpression="SET enviado = :v",
                                ExpressionAttributeValues={":v": True})

    def concluir(self, id, lote):
        self.tabela.update_item(Key={"id": id}, UpdateExpression="ADD concluidos :l",
                                ExpressionAttributeValues={":l": {str(lote)}})
