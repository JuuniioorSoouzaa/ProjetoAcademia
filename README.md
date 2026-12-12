# HIGH Academia

O site em `dist/` usa a API Flask de `server.py` para cadastrar alunos, consultar o catálogo e gravar matrículas e pagamentos de teste no PostgreSQL.

- **Planos, unidades e cupom** são consultados no PostgreSQL quando o site é servido pela API. `dist/catalog.js` é o catálogo usado na prévia estática. Os valores ficam em centavos.
- **Identidade e conteúdo** ficam em `dist/index.html` e `dist/styles.css`. As imagens ilustrativas ficam em `dist/assets/`.
- **Prévia estática**. Para visualizar a demonstração sem PostgreSQL, rode `python -m http.server 8765 --bind 127.0.0.1 --directory dist` com o servidor da API desligado. Essa prévia usa o navegador para simular a matrícula. Os logins funcionam com a API.

## Banco de dados local

O PostgreSQL guarda alunos, contas, planos, unidades, cupons, matrículas e pagamentos. As migrações cadastram os planos Mensal e Trimestral, as unidades Un- Florianópolis e Un-SaoJose e o cupom `HIGH10`. Novas matrículas exigem uma unidade. As anteriores à inclusão das unidades podem receber essa informação depois.

Com o Docker Desktop aberto, execute na raiz do repositório. O primeiro comando gera a senha local no `.env` se o arquivo ainda não existir.

```powershell
if (-not (Test-Path .env)) {
    $password = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
    "HIGH_DB_PASSWORD=$password" | Set-Content -LiteralPath .env -Encoding ascii
}
docker compose up -d --wait db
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

Abra `http://127.0.0.1:8765/`. Use dados fictícios. A primeira matrícula cria a conta do aluno e grava o pedido pendente. O servidor calcula o valor e valida o cupom e a unidade. **Simular aprovação** grava o pagamento de teste e ativa a matrícula demonstrativa. O aluno pode consultar o histórico com o e-mail e a senha cadastrados.

Para criar uma conta de funcionário, abra outra janela do PowerShell e execute um dos comandos. O terminal solicita nome, e-mail e senha. A conta enxerga apenas as matrículas da unidade indicada.

```powershell
.\.venv\Scripts\python.exe -m flask --app server criar-funcionario florianopolis
.\.venv\Scripts\python.exe -m flask --app server criar-funcionario sao-jose
```

O servidor de desenvolvimento escuta apenas na máquina local. Defina `HIGH_ENABLE_TEST_PAYMENTS=0` no `.env` e reinicie a API para desativar a criação e o processamento de pagamentos de teste. Para aceitar pagamentos reais, será necessário configurar um provedor e integrar a confirmação de cobrança.

| Rota | Uso |
| --- | --- |
| `GET /api/catalogo` | Busca planos, unidades e cupom. |
| `GET /api/sessao` e `POST /api/sessao` | Consulta a sessão e autentica o aluno ou a equipe. |
| `POST /api/sair` | Encerra a sessão. |
| `POST /api/matriculas` | Cria o cadastro e a matrícula pendente. |
| `GET /api/matriculas/pendente` | Recupera um pagamento pendente da conta. |
| `GET /api/matriculas/<id>` | Recupera os detalhes de uma matrícula de teste da conta. |
| `POST /api/matriculas/<id>/pagamento-teste` | Registra aprovação ou recusa de teste. |
| `GET /api/painel` | Retorna as matrículas visíveis à conta autenticada. |

## Imagens

O ImageGen integrado gerou as fotografias ilustrativas. Os arquivos finais são `hero.webp`, `musculacao.webp`, `cardio.webp` e `funcional.webp`, em `dist/assets/`.

- **Capa**. Fotografia horizontal e realista de uma academia brasileira contemporânea ao entardecer, com barras de treino, halteres, concreto grafite, iluminação ciano e a parte esquerda em sombra para o título.
- **Vídeo da capa**. `hero.mp4` anima a foto de abertura com aproximação e recuo suaves em um loop de oito segundos. `hero.webp` é a capa estática. O botão permite pausar e reproduzir o vídeo.
- **Galeria**. Três fotografias realistas de ambientes da mesma academia, com pesos livres, esteiras voltadas para as janelas e área funcional com kettlebells e cordas.
