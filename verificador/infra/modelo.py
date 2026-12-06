"""Gera CloudFormation com o código dos serviços embutido no bootstrap."""
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

raiz = Path(__file__).resolve().parents[1]
pacote = io.BytesIO()
with zipfile.ZipFile(pacote, "w", zipfile.ZIP_DEFLATED) as zipado:
    for pasta in ["entrada", "trabalhador"]:
        for arquivo in sorted((raiz / pasta).glob("*.py")):
            zipado.write(arquivo, arquivo.relative_to(raiz))
    zipado.write(raiz / "nuvem.py", "nuvem.py")
codigo = base64.b64encode(pacote.getvalue()).decode()


def ref(nome):
    return {"Ref": nome}


def recurso(tipo, **propriedades):
    return {"Type": "AWS::" + tipo, "Properties": propriedades}


parametros = {n: {"Type": t} for n, t in {
    "Vpc": "AWS::EC2::VPC::Id", "SubnetA": "AWS::EC2::Subnet::Id",
    "SubnetB": "AWS::EC2::Subnet::Id", "RedeEquipe": "String"}.items()}
parametros["Imagem"] = {"Type": "AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>",
    "Default": "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"}
recursos = {
    "Bucket": recurso("S3::Bucket", PublicAccessBlockConfiguration={
        k: True for k in ["BlockPublicAcls", "BlockPublicPolicy", "IgnorePublicAcls", "RestrictPublicBuckets"]}),
    "Falhas": recurso("SQS::Queue", MessageRetentionPeriod=1209600),
    "Fila": recurso("SQS::Queue", VisibilityTimeout=60, RedrivePolicy={
        "deadLetterTargetArn": {"Fn::GetAtt": ["Falhas", "Arn"]}, "maxReceiveCount": 6}),
    "Tabela": recurso("DynamoDB::Table", BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}]),
    "ApiSG": recurso("EC2::SecurityGroup", GroupDescription="API da equipe", VpcId=ref("Vpc"),
        SecurityGroupIngress=[dict(IpProtocol="tcp", FromPort=8000, ToPort=8000, CidrIp=ref("RedeEquipe"))]),
    "WorkerSG": recurso("EC2::SecurityGroup", GroupDescription="Workers SQS", VpcId=ref("Vpc")),
}
for nome, modulo, subnet, grupo in [
    ("Entrada", "entrada.api", "SubnetA", "ApiSG"),
    ("WorkerA", "trabalhador.servico", "SubnetA", "WorkerSG"),
    ("WorkerB", "trabalhador.servico", "SubnetB", "WorkerSG")]:
    script = """#!/bin/bash
set -eu
mkdir -p /opt/verificador
cd /opt/verificador
dnf install -y python3-boto3
echo 'PACOTE' | base64 -d > app.zip
python3 -m zipfile -e app.zip .
cat > /etc/systemd/system/verificador.service <<'UNIT'
[Unit]
After=network-online.target
Wants=network-online.target
[Service]
WorkingDirectory=/opt/verificador
Environment=BUCKET=${Bucket}
Environment=TABELA=${Tabela}
Environment=FILA=${Fila}
ExecStart=/usr/bin/python3 -u -m MODULO
Restart=always
RestartSec=3
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now verificador
""".replace("PACOTE", codigo).replace("MODULO", modulo)
    assert len(script.encode()) < 16000
    logical = nome + hashlib.sha256(script.encode()).hexdigest()[:10]
    recursos[logical] = recurso("EC2::Instance", ImageId=ref("Imagem"), InstanceType="t3.micro",
        IamInstanceProfile="LabInstanceProfile", NetworkInterfaces=[dict(DeviceIndex="0",
        AssociatePublicIpAddress=True, SubnetId=ref(subnet), GroupSet=[ref(grupo)])],
        Tags=[dict(Key="Name", Value={"Fn::Sub": "${AWS::StackName}-"+nome})],
        UserData={"Fn::Base64": {"Fn::Sub": script}})
    if nome == "Entrada":
        api = logical
modelo = dict(Parameters=parametros, Resources=recursos, Outputs={
    "URL": {"Value": {"Fn::Sub": "http://${"+api+".PublicIp}:8000"}},
    "Bucket": {"Value": ref("Bucket")}})
(raiz / "infra/modelo.json").write_text(json.dumps(modelo), encoding="utf-8")
