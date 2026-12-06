# Verificador distribuído no Learner Lab

Comece com o teste de integração local, a partir desta pasta:

    python -m testes.fluxo

Em seguida, abra [o guia de implantação](infra/LEIA.md). O modelo cria uma API EC2, dois trabalhadores EC2 em sub-redes escolhidas pela equipe, um bucket S3, uma tabela DynamoDB e filas SQS principal e de falhas. O cliente envia trabalhos via HTTP. Os testes locais usam armazenamento e fila em memória, preservando o código da API e do processamento.

# Verificação de similaridade textual
Primeira etapa local. Abra a pasta no VS Code. Requer Python 3.9 ou superior e usa apenas a biblioteca padrão. No terminal, execute

    python trabalhador/comparar.py exemplos
    python trabalhador/comparar.py turma --processos 2 --saida turma.csv

No Windows, você também pode usar py no lugar de python. Abra o CSV e examine os primeiros pares. Cada execução substitui o arquivo de saída escolhido. A pasta turma contém 60 textos sintéticos de teste. O segundo é uma adaptação do primeiro.

O comparador normaliza maiúsculas e pontuação e representa cada texto pelo conjunto de sequências consecutivas de três palavras. Para textos menores, usa a sequência inteira. O índice de Jaccard divide a quantidade de sequências em comum pela quantidade de sequências distintas na união. Um valor alto orienta a revisão humana. A pontuação pode cair com paráfrases e subir com enunciados compartilhados.

Cada processo recebe os dados já preparados e compara blocos de até 32 pares. Dois processos locais exercitam o paralelismo interno do trabalhador. A comparação exigida entre uma e duas instâncias EC2 será medida na nuvem.

## Questões para a equipe justificar na apresentação
- Entrada REST recebe a submissão. Qual identificador a equipe reutilizará após um timeout? Como reenfileirar lotes se o envio parar pela metade?
- Dois trabalhadores EC2 em zonas distintas consomem a mesma fila SQS. Como a segunda instância reconhece um lote concluído após uma reentrega?
- Avaliar S3 para textos e resultados e DynamoDB para acompanhamento. Quem escreve cada dado? Qual leitura precisa ser fortemente consistente?
- Automatizar em us-east-1 com o perfil existente LabInstanceProfile. Medir a duração real e ajustar a carga para o teste de falha de pelo menos 30 segundos.

## Organização do PDF (até oito páginas)
1. Tema e arquitetura. Incluir diagrama com protocolos e zonas.
2. Serviços e propriedade dos dados.
3. Comunicação. Registrar timeout, limite de tentativas, espera e idempotência.
4. Dados e consistência. Indicar cópias e atraso aceitável.
5. Falhas. Incluir tempo de recuperação medido e o comparativo com uma e duas instâncias.
6. Custo. Incluir link salvo da calculadora e custo por recurso.
7. Alternativas descartadas e registro do uso de IA. Registrar o apoio do Codex ao comparador, exemplos e planejamento. A equipe redige as justificativas com base nas escolhas e medições reais.

## Ensaio de 10 minutos
- 0:00–1:00 — mostrar implantação por script e horário.
- 1:00–3:00 — explicar arquitetura e requisito que motivou a fila.
- 3:00–5:00 — enviar um pedido e repetir com a mesma chave.
- 5:00–6:30 — mostrar recursos e explicar consistência.
- 6:30–9:00 — encerrar o trabalhador durante um pedido e mostrar recuperação sem duplicar resultados.
- 9:00–10:00 — mostrar a estimativa salva e identificar o recurso mais caro.
