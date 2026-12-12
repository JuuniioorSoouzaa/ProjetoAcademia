# HIGH Academia

O site em `dist/` usa a API Flask de `server.py` para cadastrar alunos, consultar o catálogo e gravar matrículas e pagamentos de teste no PostgreSQL.

- **Planos, unidades e cupom** são consultados no PostgreSQL quando o site é servido pela API. `dist/catalog.js` é o catálogo usado na prévia estática. Os valores ficam em centavos.
- **Identidade e conteúdo** ficam em `dist/index.html` e `dist/styles.css`. As imagens ilustrativas ficam em `dist/assets/`.
- **Prévia estática**. Para visualizar a demonstração sem PostgreSQL, rode `python -m http.server 8765 --bind 127.0.0.1 --directory dist` com o servidor da API desligado. Essa prévia usa o navegador para simular a matrícula. Os logins funcionam com a API.

## Banco de dados local

O PostgreSQL guarda alunos, contas, planos, unidades, cupons, matrículas e pagamentos. As migrações cadastram os planos Mensal e Trimestral, as unidades Un- Florianópolis e Un-SaoJose e o cupom `HIGH10`. Contas de alunos criadas pelo formulário exigem CPF válido e confirmação de e-mail. A migração preserva as contas e matrículas antigas.

Com o Docker Desktop aberto, execute na raiz do repositório. O primeiro comando gera a senha local no `.env` se o arquivo ainda não existir.

```powershell
if (-not (Test-Path .env)) {
    $password = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
    "HIGH_DB_PASSWORD=$password" | Set-Content -LiteralPath .env -Encoding ascii
}
docker compose up -d --wait db mailpit
docker compose exec -T db psql -X -U high_academia -d high_academia -f /db/migrate.sql
```

O banco e o usuário locais se chamam `high_academia`. A conexão fica em `127.0.0.1:5433`, com a senha do `.env`. O volume do Docker preserva os dados entre reinícios. Rode o último comando novamente para aplicar futuras migrações registradas em `db/migrate.sql`. As versões já aplicadas são registradas em `schema_migrations`.

## Site e API no ambiente local

Depois de aplicar as migrações, execute na mesma pasta:

```powershell
if (-not (Select-String -LiteralPath .env -Pattern '^HIGH_SESSION_SECRET=' -Quiet)) {
    $sessionSecret = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    Add-Content -LiteralPath .env -Value "HIGH_SESSION_SECRET=$sessionSecret" -Encoding ascii
}
if (-not (Select-String -LiteralPath .env -Pattern '^HIGH_ENABLE_TEST_PAYMENTS=' -Quiet)) {
    Add-Content -LiteralPath .env -Value 'HIGH_ENABLE_TEST_PAYMENTS=1' -Encoding ascii
}
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app server run --host 127.0.0.1 --port 8765
```

Abra `http://127.0.0.1:8765/`. Use dados fictícios. Na primeira matrícula, repita o e-mail, peça o código e confirme-o antes de cadastrar o CPF e a senha. O código tem seis dígitos, vale por 10 minutos e permite cinco tentativas. Ao concluir o cadastro, a API grava a matrícula pendente e envia as boas-vindas com o plano, a unidade, o valor e o link para a Área do aluno. **Simular aprovação** grava o pagamento de teste e ativa a matrícula demonstrativa.

Para criar uma conta de funcionário, abra outra janela do PowerShell e execute um dos comandos. O terminal solicita nome, e-mail e senha. A conta enxerga apenas as matrículas da unidade indicada.

```powershell
.\.venv\Scripts\python.exe -m flask --app server criar-funcionario florianopolis
.\.venv\Scripts\python.exe -m flask --app server criar-funcionario sao-jose
```

O servidor de desenvolvimento escuta apenas na máquina local. Defina `HIGH_ENABLE_TEST_PAYMENTS=0` no `.env` e reinicie a API para desativar a criação e o processamento de pagamentos de teste. Para aceitar pagamentos reais, será necessário configurar um provedor e integrar a confirmação de cobrança.

## E-mails

No ambiente local, o Mailpit recebe os códigos e as boas-vindas enviados pela API. Abra `http://127.0.0.1:8025/` no computador para consultá-los. O Mailpit guarda as mensagens para teste sem entregá-las a caixas externas.

Para enviar e-mails para caixas reais, configure o servidor e o remetente autorizados pelo seu provedor no `.env`. Defina `HIGH_SMTP_HOST`, `HIGH_SMTP_PORT`, `HIGH_SMTP_SECURITY` (`starttls` ou `ssl`), `HIGH_SMTP_USER`, `HIGH_SMTP_PASSWORD` e `HIGH_SMTP_FROM`. Para usar o endereço definitivo da Área do aluno nas mensagens, informe a URL base em `HIGH_PUBLIC_URL`. Reinicie a API após mudar a configuração.

Se a entrega das boas-vindas falhar, a conta já confirmada continua disponível. A API tenta enviar novamente quando o aluno entra. Também é possível reenviar as mensagens pendentes no PowerShell:

```powershell
.\.venv\Scripts\python.exe -m flask --app server reenviar-boas-vindas
```

| Rota | Uso |
| --- | --- |
| `GET /api/catalogo` | Busca planos, unidades e cupom. |
| `GET /api/sessao` e `POST /api/sessao` | Consulta a sessão e autentica o aluno ou a equipe. |
| `POST /api/sair` | Encerra a sessão. |
| `POST /api/verificacao-email` | Envia o código ao endereço informado e repetido no formulário. |
| `POST /api/verificacao-email/confirmar` | Confirma o código na sessão que o solicitou. |
| `POST /api/matriculas` | Cria o cadastro e a matrícula pendente. |
| `GET /api/matriculas/pendente` | Recupera um pagamento pendente da conta. |
| `GET /api/matriculas/<id>` | Recupera os detalhes de uma matrícula de teste da conta. |
| `POST /api/matriculas/<id>/pagamento-teste` | Registra aprovação ou recusa de teste. |
| `GET /api/painel` | Retorna as matrículas visíveis à conta autenticada. |

## Testes do cadastro

A suíte de testes usa um banco PostgreSQL temporário e substitui o envio SMTP em cada teste para conferir validação, expiração, tentativas de código e reenvio. Execute no PowerShell:

```powershell
$env:HIGH_DB_NAME = 'high_academia_test_' + [Guid]::NewGuid().ToString('N').Substring(0, 10)
docker compose exec -T db createdb -U high_academia $env:HIGH_DB_NAME
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar o banco de teste.' }
try {
    docker compose exec -T db psql -X -U high_academia -d $env:HIGH_DB_NAME -f /db/migrate.sql
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao migrar o banco de teste.' }
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw 'A suíte de testes falhou.' }
} finally {
    docker compose exec -T db dropdb -U high_academia $env:HIGH_DB_NAME
    Remove-Item Env:HIGH_DB_NAME
}
```

## Imagens

O ImageGen integrado gerou as fotografias ilustrativas. Os arquivos finais são `hero.webp`, `musculacao.webp`, `cardio.webp` e `funcional.webp`, em `dist/assets/`.

- **Capa**. Fotografia horizontal e realista de uma academia brasileira contemporânea ao entardecer, com barras de treino, halteres, concreto grafite, iluminação ciano e a parte esquerda em sombra para o título.
- **Vídeo da capa**. `hero.mp4` anima a foto de abertura com aproximação e recuo suaves em um loop de oito segundos. `hero.webp` é a capa estática. O botão permite pausar e reproduzir o vídeo.
- **Galeria**. Três fotografias realistas de ambientes da mesma academia, com pesos livres, esteiras voltadas para as janelas e área funcional com kettlebells e cordas.
