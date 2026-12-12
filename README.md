# HIGH Academia

Prévia navegável em HTML, CSS e JavaScript. Todos os arquivos do site ficam em `dist/`.

- **Planos e cupom** ficam em `dist/catalog.js`. Os valores dos planos estão em centavos. Em `coupon`, edite o código, o percentual e a lista dos identificadores dos planos elegíveis.
- **Identidade e conteúdo** ficam em `dist/index.html` e `dist/styles.css`. As imagens ilustrativas ficam em `dist/assets/`.
- **Prévia local**. Na pasta do projeto, rode `python -m http.server 8765 --bind 127.0.0.1 --directory dist` e acesse `http://127.0.0.1:8765/`.

Para repetir o fluxo como um novo aluno, use **Reiniciar demonstração**. O navegador guarda apenas a situação da matrícula simulada e do cupom. Dados pessoais preenchidos permanecem no formulário durante a sessão.

## Banco de dados local

O PostgreSQL guarda alunos, planos, cupons, matrículas e pagamentos. As migrações criam as tabelas e cadastram os planos Mensal e Trimestral e o cupom `HIGH10`. O site em `dist/` ainda usa o fluxo de demonstração no navegador.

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

Ao integrar a API, o servidor deverá calcular os valores a partir do catálogo e validar a condição de primeira matrícula antes de registrar o desconto. A matrícula começa pendente. O backend deverá registrar a confirmação do provedor e ativar a matrícula na mesma transação. A validade é consultada pela data de término da matrícula.

## Imagens

O ImageGen integrado gerou as fotografias ilustrativas. Os arquivos finais são `hero.webp`, `musculacao.webp`, `cardio.webp` e `funcional.webp`, em `dist/assets/`.

- **Capa**. Fotografia horizontal e realista de uma academia brasileira contemporânea ao entardecer, com barras de treino, halteres, concreto grafite, iluminação ciano e a parte esquerda em sombra para o título.
- **Vídeo da capa**. `hero.mp4` anima a foto de abertura com aproximação e recuo suaves em um loop de oito segundos. `hero.webp` é a capa estática. O botão permite pausar e reproduzir o vídeo.
- **Galeria**. Três fotografias realistas de ambientes da mesma academia, com pesos livres, esteiras voltadas para as janelas e área funcional com kettlebells e cordas.
