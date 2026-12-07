# Verificador de similaridade textual distribuído na AWS

Projeto de Sistemas Distribuídos e Paralelos — CESUPA, 2026.2. Equipe: José Valdez, Lucca Nobre e Jorge Lobato.

Recebe trabalhos em texto, compara todos os pares não ordenados e retorna pontuações de similaridade de Jaccard. O resultado indica candidatos à revisão humana, não comprova plágio.

## Estrutura
- `entrada/api.py`: API HTTP, registro, despacho e consulta de pedidos.
- `trabalhador/servico.py`: consumo SQS e processamento de lotes de até 64 pares, com dois processos por lote.
- `trabalhador/comparar.py`: normalização, trigramas e Jaccard; comparador local.
- `nuvem.py`: acesso ao S3, DynamoDB e SQS por boto3.
- `infra/modelo.py`: gera o modelo CloudFormation com o código dos serviços.
- `infra/LEIA.md`: implantação, operação, testes e remoção.
- `cliente.py`, `ensaio.py`: envio HTTP e ensaios reproduzíveis.
- `testes/fluxo.py`: teste de integração local com armazenamento e fila em memória.
- `turma/`: 60 textos sintéticos; `exemplos/`: amostra pequena.

## Execução local
A partir da pasta `verificador`, com Python 3.9+:

```sh
python -m testes.fluxo
python trabalhador/comparar.py exemplos
python trabalhador/comparar.py turma --processos 2 --saida turma.csv
```

O teste de integração local verifica HTTP, reentrega após falha entre gravação e conclusão, conflito de chave e 1.770 pares únicos. Não substitui os testes na AWS. A pontuação usa conjuntos de sequências consecutivas de três palavras (ou a sequência inteira para textos menores), após normalização; paráfrases e enunciados comuns podem afetar a pontuação.

## Implantação na AWS
Siga [infra/LEIA.md](infra/LEIA.md), em uma sessão ativa do Learner Lab (AWS CLI v2, us-east-1). O modelo cria uma API EC2, dois workers EC2 em sub-redes de zonas distintas, bucket S3, tabela DynamoDB sob demanda, fila SQS e DLQ. Use sub-redes públicas da mesma VPC e informe o IPv4 da equipe em CIDR /32. A API aceita HTTP na porta 8000 apenas dessa rede; não há regra de entrada SSH. O acesso AWS usa LabInstanceProfile, sem credenciais fixas. Use dados sintéticos; HTTP não oferece criptografia de trânsito ao cliente.

## Enviar e consultar um pedido
No PowerShell, após a implantação, substitua o IP pelo endereço público atual da instância de entrada. A saída do CloudFormation pode ficar desatualizada após reiniciar a entrada.

```powershell
$env:AWS_PROFILE = 'learner-lab'
$env:AWS_DEFAULT_REGION = 'us-east-1'
$stack = 'verificador-turma'
$url = "http://$(aws ec2 describe-instances --filters "Name=tag:Name,Values=$stack-Entrada" "Name=instance-state-name,Values=running" --query 'Reservations[].Instances[].PublicIpAddress | [0]' --output text --no-cli-pager):8000"
Invoke-RestMethod "$url/saude"
$chave = [guid]::NewGuid().ToString('N')
$saida = python cliente.py $url .\turma $chave
$saida
$consulta = (($saida | Where-Object { $_ -like 'Acompanhamento:*' }) -replace '^Acompanhamento: ', '').Trim()
Invoke-RestMethod $consulta
```

Quando o estado for `concluido`, consulte `(Invoke-RestMethod "$consulta/resultados").resultados.Count` (esperado: 1770). Repita `python cliente.py $url .\turma $chave` com os mesmos textos e chave: o ID deve permanecer igual. Use chave nova para um pedido novo. Uma mesma chave com conteúdo diferente retorna HTTP 409.

## Ensaio de falha e resultados
```powershell
python -u ensaio.py $url --arquivos 120 --kib 40 | Tee-Object -FilePath ensaio-falha.log
```
Com ambos os workers ativos, confirme pelo journal que o worker escolhido está processando o pedido. Só então solicite a parada de um worker em outro terminal (confira o ID e use perfil/região corretos); preserve a API e o outro worker. Registre o horário da solicitação, acompanhe o pedido e registre o horário da conclusão. O ensaio valida o conjunto completo de pares e rejeita resultados incompletos ou duplicados.

Medições comunicadas pela equipe em 07/12/2026:
- Carga mínima (60 textos): mediana histórica de 4,2 s com uma e duas instâncias (quantidade de repetições não confirmada); sem ganho demonstrado nessa carga.
- Ensaio de 60 textos de aproximadamente 40 KiB: 11,5 s com 28/28 lotes e 1.770 pares únicos.
- Ensaio de 120 textos de aproximadamente 40 KiB: 112/112 lotes e 7.140 pares únicos; referência histórica sem falha de 40,8 s (outro ensaio: 47,2 s); último teste com interrupção: 74,9 s. Intervalo aproximado da solicitação de parada à última gravação do log: 68,4 s. Esse intervalo inclui observação/validação do resultado, não é o instante físico exato da falha.

A fila é Standard (entrega pelo menos uma vez), com visibility timeout de 60 s e DLQ após 6 recebimentos. O worker usa chave fixa de resultado por lote e conjunto de lotes concluídos no DynamoDB. A consulta ao pedido usa leitura forte. A API de entrada é única; sua falha não tem failover automático nesta versão. A recuperação do worker pressupõe dados acessíveis e mensagem ainda recuperável; mensagens na DLQ precisam de intervenção.

## Custo
[Estimativa salva na AWS Pricing Calculator](https://calculator.aws/#/estimate?id=f1effa778b356341fb11bc13f45def5ddef1d87b). Confira o cenário de utilização exibido antes de citar o total: 100 horas/mês por instância e 730 horas/mês são cenários distintos.

## Encerramento
Depois da apresentação, remova os recursos do projeto conforme [infra/LEIA.md](infra/LEIA.md). Não execute a remoção antes da demonstração. Não publique credenciais temporárias, arquivos locais de configuração, logs com dados reais nem documentos de alunos.

## Uso de IA
Apoio de Codex/ChatGPT no desenvolvimento e revisão do comparador, exemplos, código/scripts e procedimentos de teste e implantação. A equipe deve validar as decisões de arquitetura, redigir o documento de entrega e estar apta a explicar o código.
