# Monitor ANTT

Projeto em Python para monitorar publicacoes da ANTT, identificar novos vinculos de uma tematica configurada, gerar um PDF resumido e enviar esse aviso por e-mail.

## O que esse codigo faz

O sistema consulta o portal `ANTTLegis` e monitora uma tematica especifica, como a relacionada a tabela de frete, coeficientes, reajustes ou outros atos que voce definir.

Fluxo do processo:

1. Acessa o site da ANTT e abre a tematica configurada.
2. Coleta os vinculos encontrados nessa tematica.
3. Consulta tambem a fonte extra de resenhas configurada no sistema.
4. Remove itens duplicados.
5. Filtra pelos termos definidos em `KEYWORDS`, se voce usar esse recurso.
6. Verifica no arquivo de estado o que ja foi enviado antes.
7. Seleciona apenas o item novo mais recente.
8. Gera um PDF com titulo, data e link do ato.
9. Envia esse PDF por e-mail.

Na configuracao atual, o monitor pode trabalhar de dois jeitos:

- Pelo codigo direto da tematica com `ANTT_COTEMATICA`.
- Pelo nome da tematica com `ANTT_TEMATICA_LABEL`, quando voce preferir resolver pelo texto exibido no site.

## Estrutura do projeto

```text
antt_monitor/
  main.py
  models/
  services/
  settings/
  utils/
.env.example
requirements.txt
run_antt.bat
```

- `settings`: leitura das configuracoes e regras de ambiente.
- `services`: integracoes com ANTT, PDF, e-mail e controle de estado.
- `models`: estruturas de dados do projeto.
- `utils`: funcoes auxiliares.
- `run_antt.bat`: atalho para execucao no Windows com log local.

## Requisitos

- Python 3.11 ou superior
- Acesso a internet para consultar o portal da ANTT
- Conta SMTP valida para envio de e-mail

## Instalacao

### 1. Clonar ou baixar o projeto

Se estiver usando Git:

```powershell
git clone https://github.com/Lipe-Maffra/antt-monitor.git
cd "Tabela Frete ANTT"
```

Se voce baixou como `.zip`, basta extrair a pasta e abrir o terminal dentro dela.

### 2. Criar a `.venv`

No Windows PowerShell:

```powershell
python -m venv .venv
```

### 3. Ativar a `.venv`

```powershell
.\.venv\Scripts\Activate.ps1
```

Se o PowerShell bloquear a ativacao por politica de execucao, use:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

### 4. Instalar as dependencias

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Configuracao

### 1. Criar o arquivo `.env`

Use o arquivo de exemplo como base:

```powershell
Copy-Item .env.example .env
```

Depois edite o `.env` com os seus dados.

### 2. Configurar a tematica da ANTT

Modo recomendado:

- Preencha `ANTT_COTEMATICA` com o codigo da tematica.
- Deixe `ANTT_TEMATICA_LABEL` vazio.
- Mantenha `ANTT_USE_SYSTEM_PROXY=0`, salvo se sua rede realmente exigir proxy.

Modo alternativo:

- Deixe `ANTT_COTEMATICA` vazio.
- Preencha `ANTT_TEMATICA_LABEL` com o nome da tematica.
- Se precisar, preencha `ANTT_PARENT_TEMATICA`.

Se sua empresa usa proxy para sair para a internet, voce pode ativar:

```env
ANTT_USE_SYSTEM_PROXY=1
```

### 3. Configurar os filtros

- `KEYWORDS`: palavras-chave que ajudam a priorizar os atos desejados.
- `SHOW_SAMPLE`: quantidade de itens para amostra em log.
- `LOG_ITEM_DETAILS`: mostra ou oculta detalhes nos logs.

Exemplo de palavras-chave para acompanhar temas como tabela A, coeficientes e reajustes:

```env
KEYWORDS=TABELA;COEFICIENTE;REAJUSTE;RESOLUCAO;SUROC
```

### 4. Configurar o e-mail

Campos principais:

- `SMTP_HOST`: servidor SMTP.
- `SMTP_PORT`: porta SMTP.
- `SMTP_TLS`: `starttls` ou `ssl`.
- `SMTP_USER`: usuario da conta.
- `SMTP_LOGIN`: login, se for diferente do usuario.
- `SMTP_FROM`: remetente.
- `SMTP_TO`: destinatario.
- `SMTP_CC`: copia opcional.

Para a senha, prefira usar:

- `SMTP_PASS_FILE`: caminho para um arquivo local com a senha.

Evite manter senha real escrita diretamente no `.env`.

## Como executar

### Pelo Python

Com a `.venv` ativada:

```powershell
python -m antt_monitor
```

### Pelo arquivo `.bat`

```powershell
.\run_antt.bat
```

Esse `.bat` cria logs em `runtime/logs/`.
Se voce clicar duas vezes nele, a janela pode abrir e fechar rapido. Isso e normal: o resultado da execucao fica salvo no log.

## Agendar execucao diaria

Se voce quiser que o monitor rode automaticamente todos os dias no Windows, use o Agendador de Tarefas.

### Opcao recomendada

Agende o arquivo:

```text
run_antt.bat
```

Ele ja:

- entra na pasta correta do projeto
- usa o Python da `.venv`
- grava log em `runtime/logs/`
- retorna erro se a execucao falhar

### Como configurar no Agendador de Tarefas

1. Abra o `Agendador de Tarefas`.
2. Clique em `Criar Tarefa`.
3. Dê um nome como `Monitor ANTT Diario`.
4. Na guia `Disparadores`, crie um disparador diario no horario desejado.
5. Na guia `Acoes`, escolha `Iniciar um programa`.
6. Em `Programa/script`, selecione o arquivo `run_antt.bat`.
7. Salve a tarefa.

### Dica

Antes de agendar, execute manualmente:

```powershell
.\run_antt.bat
```

Se der erro, veja os arquivos em `runtime/logs/`.

## Saidas geradas

Durante a execucao, o projeto pode criar:

- `runtime/reports/`: PDFs temporarios ou mantidos, conforme configuracao.
- `runtime/state/antt_state.json`: controle do que ja foi enviado.
- `runtime/logs/`: logs da execucao quando voce usar o `.bat`.

## Seguranca

- O `.env` nao deve ser enviado para o Git.
- O `.gitignore` ja ignora `.env`, `.venv/`, `runtime/` e `logs/`.
- Prefira `SMTP_PASS_FILE` em vez de `SMTP_PASS`.
- Os PDFs enviados sao removidos automaticamente, salvo se `KEEP_SENT_PDFS=1`.
- Se o ambiente usar proxy de rede, valide isso antes de colocar a rotina no agendador.

## Exemplo de uso

Caso voce queira monitorar uma tematica ligada a tabela de frete da ANTT:

1. Defina a tematica com `ANTT_COTEMATICA` ou `ANTT_TEMATICA_LABEL`.
2. Ajuste `KEYWORDS` com termos como `TABELA`, `COEFICIENTE` e `REAJUSTE`.
3. Configure o SMTP no `.env`.
4. Execute o projeto.

Quando surgir um novo ato compativel com os filtros, o sistema vai identificar o item mais recente e enviar um e-mail com o PDF e o link para o documento da ANTT.
