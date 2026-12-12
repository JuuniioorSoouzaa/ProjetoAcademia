# HIGH Academia

Versão beta do site e do sistema de matrícula da HIGH Academia. O Flask serve o site e a API. O PostgreSQL armazena as contas e as matrículas. O Mailpit recebe os e-mails no ambiente de teste.

## Funcionalidades

- **Site público responsivo.** Apresenta a academia, os espaços de musculação, cardio e treino funcional, a galeria ilustrativa e um vídeo de capa com controle de pausa e suporte a movimento reduzido.
- **Planos e unidades.** Exibe os planos Mensal e Trimestral e permite escolher **Un- Florianópolis** ou **Un-SaoJose** na matrícula. A API consulta o catálogo no PostgreSQL, calcula o preço e valida o cupom `HIGH10` de primeira matrícula.
- **Cadastro e matrícula.** Coleta nome, celular, e-mail, confirmação de e-mail, CPF e senha. Exige CPF válido e único e confirma a posse do e-mail por código de seis dígitos. Guarda o plano, a unidade, o desconto e o estado da matrícula.
- **Pagamentos de teste.** Simula Pix e cartão com estados pendente, aprovado e recusado. A aprovação registra a validade da matrícula. Uma tentativa recusada pode ser refeita com a unidade e o cupom já escolhidos.
- **Área do Aluno.** Permite entrar, consultar as próprias matrículas, conferir valores, unidade e vencimento e retomar um pagamento de teste pendente.
- **Painel da equipe.** Permite o acesso de funcionários e limita a consulta às matrículas da unidade vinculada à conta. As contas da equipe são criadas pelo comando administrativo.
- **Recuperação de senha.** Atende alunos e funcionários com um link de uso único que expira em 30 minutos. Redefinir a senha encerra as sessões anteriores.
- **E-mails.** Envia código de confirmação, boas-vindas com detalhes do plano e link de recuperação. O Mailpit recebe os e-mails de teste. A HIGH pode configurar um provedor SMTP para entregas externas e reenviar boas-vindas pendentes por comando administrativo.
- **Banco de dados, testes e restauração.** Usa PostgreSQL 17 com migrações versionadas, testes de cadastro e recuperação e um script que valida a restauração de um backup em uma base separada.
- **Desenvolvimento e demonstração.** Inclui configuração local via Docker Compose, consulta pelo DBeaver, acesso de teste pelo Android na mesma rede e uma prévia estática do site.

## Estado da beta

A matrícula persistente e as áreas de acesso estão disponíveis no ambiente de desenvolvimento. Pix e cartão são simulados. O lançamento depende do domínio com HTTPS, do SMTP da HIGH e da integração com um provedor de pagamento real. Os passos de preparação estão no [guia de operação](docs/operacao.md#preparação-para-publicação).

A branch `main` reúne o desenvolvimento e a documentação de referência. A branch `Beta-High-Academy` marca a versão validada para demonstração no ambiente de teste.

## Executar no Windows

Abra o Docker Desktop e um PowerShell na raiz do projeto. O ambiente local foi validado com Python 3.15, Docker Compose e PostgreSQL 17.

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    $dbPassword = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
    Set-Content -LiteralPath .env -Value "HIGH_DB_PASSWORD=$dbPassword" -Encoding ascii
}
if (-not (Select-String -LiteralPath .env -Pattern '^HIGH_SESSION_SECRET=' -Quiet)) {
    $sessionSecret = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    Add-Content -LiteralPath .env -Value "HIGH_SESSION_SECRET=$sessionSecret" -Encoding ascii
}
if (-not (Select-String -LiteralPath .env -Pattern '^HIGH_ENABLE_TEST_PAYMENTS=' -Quiet)) {
    Add-Content -LiteralPath .env -Value 'HIGH_ENABLE_TEST_PAYMENTS=1' -Encoding ascii
}

docker compose up -d --wait db mailpit
docker compose exec -T db psql -X -U high_academia -d high_academia -f /db/migrate.sql

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app server run --host 127.0.0.1 --port 8765
```

Abra o [site local](http://127.0.0.1:8765/) e o [Mailpit](http://127.0.0.1:8025/) no computador. Use dados fictícios na matrícula. Depois de enviar o código, abra a mensagem no Mailpit e digite os seis números no formulário. Ao concluir o cadastro, a matrícula fica pendente e as boas-vindas aparecem na mesma caixa de teste. Você pode aprovar ou recusar o pagamento na tela de demonstração.

Se o `.env` já existir, mantenha a senha correspondente ao banco local. O volume do PostgreSQL preserva os dados após parar e iniciar o container.

## Catálogo de demonstração

| Plano | Duração | Valor |
| --- | --- | --- |
| Mensal | 30 dias | R$ 119,90 |
| Trimestral | 90 dias | R$ 299,90 |

Os dois planos estão disponíveis para **Un- Florianópolis** e **Un-SaoJose**. O cupom `HIGH10` dá 10% de desconto na primeira matrícula elegível. O Mensal fica por **R$ 107,91**. Com a API, o catálogo vem do PostgreSQL. A prévia estática usa [`dist/catalog.js`](dist/catalog.js).

## Documentação

| Arquivo | Conteúdo |
| --- | --- |
| [Notas de atualização](CHANGELOG.md) | Histórico da primeira prévia até a recuperação de senha e a verificação de restauração. |
| [Modelo de notas de atualização](docs/modelo-notas-de-atualizacao.md) | Estrutura reutilizável para registrar a próxima entrega. |
| [Operação local e preparação para publicação](docs/operacao.md) | Android, DBeaver, Mailpit, SMTP, equipe, testes e preparação da VPS. |
| [API e banco de dados](docs/api-e-banco.md) | Rotas, regras de negócio, tabelas e migrações. |

## Estrutura do repositório

| Caminho | Conteúdo |
| --- | --- |
| [`dist/`](dist/) | Site, formulários, login, painéis, catálogo da prévia e recursos visuais. |
| [`server.py`](server.py) | API Flask, autenticação e matrícula. |
| [`email_delivery.py`](email_delivery.py) | Integração SMTP para confirmação de e-mail, boas-vindas e recuperação de senha. |
| [`db/`](db/) | Instalação e atualização do esquema PostgreSQL. |
| [`tests/`](tests/) | Testes de integração de cadastro e recuperação em um banco isolado. |
| [`scripts/testar_restauracao.py`](scripts/testar_restauracao.py) | Cria um backup temporário e verifica a restauração em uma base separada. |
| [`compose.yaml`](compose.yaml) | Serviços locais do PostgreSQL e do Mailpit. |
