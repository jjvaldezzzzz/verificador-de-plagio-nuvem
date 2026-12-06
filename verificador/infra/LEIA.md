# Implantar pelo terminal do VS Code
Use a sessão ativa do Learner Lab, AWS CLI v2 e Python 3.9+. Os exemplos usam PowerShell. As instâncias recebem LabInstanceProfile automaticamente. Use somente os textos sintéticos na demonstração HTTP.

    $env:AWS_PROFILE = "learner-lab"
    $env:AWS_DEFAULT_REGION = "us-east-1"
    aws sts get-caller-identity
    aws ec2 describe-subnets --query 'Subnets[*].[SubnetId,VpcId,AvailabilityZone,DefaultForAz]' --output table

Selecione duas sub-redes públicas da mesma VPC, em zonas diferentes, com rota para um Internet Gateway (por exemplo, sub-redes padrão da VPC padrão). Substitua os valores abaixo incluindo o IPv4 público atual da equipe. Cada EC2 usa IP público para alcançar os serviços AWS. Só a API aceita conexões de entrada e só da rede informada.

    py infra/modelo.py
    aws cloudformation deploy --stack-name verificador-turma --template-file infra/modelo.json --parameter-overrides Vpc=vpc-EXEMPLO SubnetA=subnet-ZONA-A SubnetB=subnet-ZONA-B RedeEquipe=SEU-IP/32
    aws cloudformation describe-stacks --stack-name verificador-turma --query 'Stacks[0].Outputs' --output table

Aguarde a inicialização do serviço. Abra URL/saude até obter ok. Use a URL da saída, com a porta 8000. Após parar e religar a EC2, confirme seu IP público atual no console.

    py cliente.py http://IP-DA-ENTRADA:8000 turma teste-01

Abra as duas URLs impressas. Repita com a mesma chave para verificar o mesmo ID. Escolha nova chave para um novo ensaio. Se o POST falhar durante o despacho, repita com a mesma pasta e chave. Isso reenvia os lotes pendentes ou já publicados sem duplicar resultados. A aplicação usa leitura forte na consulta, resultados por chave fixa e um conjunto de IDs concluídos. Cada lote vai para a fila com até 64 pares. Em caso de falhas persistentes, examine a fila de falhas, corrija a causa e redirecione as mensagens para a fila principal.

Para a medição, pare um worker, processe a turma e cronometre até a conclusão. Religue-o e repita com chave nova. Para a falha ao vivo, dimensione os textos sintéticos até medir pelo menos 30 segundos por pedido e confirme que o lote termina antes dos 60 segundos de invisibilidade em condições normais (ajuste o parâmetro no modelo se necessário). Os trabalhadores registram lote e hostname no journal do serviço. Encerre ou pare o trabalhador que estiver processando o lote e registre o tempo e os pares únicos recuperados. A API tem uma instância nesta versão.

Ao finalizar, identifique o bucket exclusivo na saída Bucket. Os comandos abaixo apagam os dados do projeto e removem os recursos. Confira a conta, o nome da pilha e o bucket antes de executá-los.

    aws s3 rm s3://NOME-DO-BUCKET-DA-PILHA --recursive
    aws cloudformation delete-stack --stack-name verificador-turma
    aws cloudformation wait stack-delete-complete --stack-name verificador-turma
