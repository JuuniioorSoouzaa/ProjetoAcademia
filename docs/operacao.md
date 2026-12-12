# Operação da HIGH Academia

## Ambiente local

Siga a [instalação do README](../README.md#executar-no-windows) para iniciar o banco, aplicar as migrações e subir a API. O Docker Compose inicia o PostgreSQL e o Mailpit. O Flask roda na máquina anfitriã e serve os arquivos de `dist/` e as rotas `/api/` na mesma porta.

| Serviço | Endereço padrão | Uso |
| --- | --- | --- |
| Site e API | `http://127.0.0.1:8765/` | Site público, login, painel e matrícula. |
| PostgreSQL | `127.0.0.1:5433` | Banco e usuário `high_academia`. |
| Mailpit | `http://127.0.0.1:8025/` | Caixa de entrada de teste, acessível pelo computador. |
| SMTP do Mailpit | `127.0.0.1:1025` | Destino usado pela API para entregar mensagens de teste. |

No DBeaver, crie ou selecione a conexão **HIGH Academia - Local**. Use o endereço e o nome acima e a senha `HIGH_DB_PASSWORD` do `.env`. Em **Schemas → public → Tables**, abra `plans`, `units`, `students` ou `enrollments` para inspecionar o catálogo e os registros.

## Testar no Android

No PowerShell, execute `Get-NetIPConfiguration` e identifique o IPv4 do adaptador conectado ao roteador. Use esse IP no lugar do exemplo abaixo. O Android deve estar no Wi-Fi da mesma rede, e a API deve continuar rodando durante o teste.

```powershell
$env:HIGH_DEV_LAN_IP = '192.168.1.20'
.\.venv\Scripts\python.exe -m flask --app server run --host $env:HIGH_DEV_LAN_IP --port 8765
```

Abra `http://192.168.1.20:8765/` no celular, substituindo o endereço pelo IP real. Consulte o código no Mailpit pelo computador. O formulário usa HTTP nesse ambiente de desenvolvimento, por isso os testes devem usar dados fictícios. Se a página não abrir, confirme o IP atual e a conexão dos dois dispositivos com a mesma rede.

## Prévia estática

Para revisar o site sem Flask, use `python -m http.server 8765 --bind 127.0.0.1 --directory dist` depois de encerrar o servidor que estiver usando essa porta. Abra `http://127.0.0.1:8765/`. A prévia usa `dist/catalog.js` e mantém a matrícula simulada no navegador. Para testar CPF, confirmação de e-mail, logins ou dados persistentes, execute a API.

## Contas de funcionários

Execute um dos comandos abaixo na raiz do projeto. O terminal pede o nome, o e-mail e a senha. O funcionário entra pelo link **Acesso da equipe** no rodapé do site. O painel lista matrículas da unidade indicada no comando.

```powershell
.\.venv\Scripts\python.exe -m flask --app server criar-funcionario florianopolis
.\.venv\Scripts\python.exe -m flask --app server criar-funcionario sao-jose
```

## E-mails e configuração

O Mailpit recebe os códigos, as boas-vindas e os links de recuperação de senha no desenvolvimento. Para entregar mensagens em caixas reais, a empresa precisa de um provedor SMTP e de um remetente autorizado. As credenciais ficam no `.env` da máquina que roda a API. Use os valores do provedor e reinicie a API depois de alterar o arquivo.

| Variável | Uso e valor padrão |
| --- | --- |
| `HIGH_DB_PASSWORD` | Senha do PostgreSQL, obrigatória. |
| `HIGH_DB_PORT` | Porta local do banco. Padrão `5433`. |
| `HIGH_DB_NAME` | Banco acessado pela API. Padrão `high_academia`. Use um banco isolado para testes. |
| `HIGH_SESSION_SECRET` | Chave para assinar sessões e proteger o código de confirmação, obrigatória. |
| `HIGH_ENABLE_TEST_PAYMENTS` | `1` habilita a criação e o processamento de pagamentos de teste. Sem esse valor, as rotas de pagamento de teste ficam desabilitadas. |
| `HIGH_DEV_LAN_IP` | IPv4 privado aceito pelo Flask para testes na rede. Configure o mesmo IP no comando de inicialização. |
| `HIGH_SMTP_HOST` e `HIGH_SMTP_PORT` | Endereço e porta SMTP. Padrão `127.0.0.1:1025`. |
| `HIGH_SMTP_SECURITY` | `none` para o SMTP local, `starttls` ou `ssl` conforme o provedor. |
| `HIGH_SMTP_USER` e `HIGH_SMTP_PASSWORD` | Credenciais SMTP. O Mailpit local funciona sem autenticação. |
| `HIGH_SMTP_FROM` | Remetente exibido nas mensagens. Configure um endereço autorizado para envio externo. |
| `HIGH_PUBLIC_URL` | Endereço base usado nas boas-vindas e na recuperação de senha. Na ausência da variável, usa o endereço aceito na requisição. |

Se a entrega das boas-vindas falhar, a API preserva a conta e tenta enviar novamente quando o aluno entra. Para processar as mensagens pendentes a qualquer momento, execute:

```powershell
.\.venv\Scripts\python.exe -m flask --app server reenviar-boas-vindas
```

## Testes de cadastro

O comando abaixo cria uma base temporária, aplica as migrações, executa a suíte e descarta a base criada para aquele teste. A suíte usa o PostgreSQL e substitui o envio SMTP para testar cadastro, CPF, confirmação de e-mail, boas-vindas e recuperação de senha.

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

Para verificar a entrega de ponta a ponta, faça um cadastro no site local, copie o código recebido no Mailpit, conclua o cadastro e confira as boas-vindas. O e-mail deve mostrar o plano, a unidade, o valor e o link da Área do Aluno.

Para verificar a recuperação, use **Esqueci minha senha** na tela de login do aluno ou da equipe, informe o e-mail da conta e abra o link no Mailpit. Após salvar a nova senha, faça login novamente. O link expira em 30 minutos e só pode ser usado uma vez.

## Testar a restauração do PostgreSQL

Com o serviço `db` ativo, execute na raiz do projeto:

```powershell
.\.venv\Scripts\python.exe -m scripts.testar_restauracao
```

O teste gera um backup da base `high_academia` em um arquivo temporário dentro do container. A restauração ocorre em outra base com nome gerado para o teste. O script compara cada tabela pelo conteúdo das linhas e confere as restrições, os índices e as migrações. Ele exibe apenas o resumo e descarta a cópia e o arquivo temporário ao terminar.

Em uma recuperação real a partir de um backup antigo, troque `HIGH_SESSION_SECRET` e invalide os links de recuperação em `password_resets` antes de reabrir o acesso. Assim, sessões e links que ainda existiam na data do backup não voltam a funcionar.

## Preparação para publicação

O fluxo integrado atual é de desenvolvimento. Estes são os ajustes pendentes para o lançamento oficial:

| Área | O que falta |
| --- | --- |
| Site e API | Configurar domínio e HTTPS, adaptar a lista de hosts aceitos e rodar a API com um servidor de produção e reinício automático. `flask run` é o comando do ambiente de desenvolvimento. |
| PostgreSQL | Definir a instância de produção, aplicar as migrações, restringir o acesso ao banco e testar a restauração do backup. A API atual conecta ao banco no endereço local. |
| Cadastro | Definir os dados e preços oficiais de cada plano e unidade. Preparar a gestão dos dados pessoais e testar a recuperação de senha com o domínio e o SMTP oficiais. |
| E-mails | Verificar o remetente com o provedor da HIGH, configurar o SMTP e a URL pública, e validar a entrega em caixas externas. Agendar o reenvio automático de boas-vindas pendentes no servidor. |
| Pagamentos | Integrar um provedor de Pix e cartão e ativar a matrícula a partir da confirmação da cobrança. Revisar a mensagem de boas-vindas para o fluxo real e desativar as rotas de teste. |

O Flask já solicita o envio automático ao provedor SMTP. O agendamento do comando de reenvio no servidor cobre as falhas pendentes sem depender de n8n.

## Imagens e vídeo

As imagens de capa e de musculação, cardio e treino funcional foram geradas com ImageGen e são ilustrativas. Estão em `dist/assets/` no formato WebP. O vídeo `hero.mp4` anima a imagem de capa em um loop de oito segundos. A página usa `hero.webp` antes de reproduzir o vídeo e mantém a imagem estática na abertura quando o visitante prefere movimento reduzido.
