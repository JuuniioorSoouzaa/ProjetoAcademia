# API e banco de dados da HIGH Academia

## Componentes e regras do fluxo

O navegador chama o Flask na mesma origem do site. A API lê o catálogo, grava a conta e a matrícula no PostgreSQL e usa SMTP para enviar o código e as boas-vindas. Em desenvolvimento, o destinatário de teste pode ser consultado no Mailpit. Veja a [configuração de operação](operacao.md#e-mails-e-configuração).

1. O visitante escolhe um plano ativo e uma unidade. A API calcula o preço e o desconto em centavos com os dados do banco.
2. Para o primeiro cadastro, o visitante repete o e-mail e solicita um código. O código tem seis dígitos e vale por 10 minutos. A verificação pertence à sessão que o solicitou. Após cinco erros, é preciso solicitar outro código. O reenvio para o mesmo endereço está limitado a uma vez por minuto.
3. A API exige o e-mail confirmado, valida os dígitos do CPF e grava a conta e a matrícula pendente em uma transação. O CPF é armazenado como 11 dígitos, com restrição de unicidade. A confirmação é consumida após a criação da conta.
4. No fim do cadastro, a API tenta enviar as boas-vindas. A mensagem inclui a unidade, o plano, a duração, o valor e o link da Área do Aluno. Em caso de falha de envio, a mensagem fica pendente para uma nova tentativa.
5. No modo de teste, a aprovação registra a data de início e de fim da matrícula. A recusa cancela a tentativa pendente e permite outra. O painel apresenta a matrícula como vencida quando a validade termina.

O cupom `HIGH10` é de primeira matrícula e se aplica aos dois planos iniciais. A API confere o vínculo do cupom ao plano, o período de validade e se o aluno já teve matrícula iniciada. O preço e a duração são copiados para a matrícula para preservar os valores daquela contratação.

## Rotas HTTP

As chamadas `POST` usam `Content-Type: application/json`. O navegador mantém a sessão por cookie. Use `role: "aluno"` para a Área do Aluno ou `role: "equipe"` para o painel da unidade.

| Método e rota | Acesso | Finalidade |
| --- | --- | --- |
| `GET /api/catalogo` | Público | Planos ativos, unidades, cupom anunciado e estado dos pagamentos de teste. |
| `POST /api/verificacao-email` | Cadastro | Recebe `email` e `emailConfirmation` e envia o código. |
| `POST /api/verificacao-email/confirmar` | Sessão que solicitou o código | Recebe `email`, `emailConfirmation` e `code` e confirma o endereço. |
| `GET /api/sessao` | Público | Retorna a conta da sessão ou uma sessão anônima. |
| `POST /api/sessao` | Público | Autentica `email`, `password` e `role`. |
| `POST /api/sair` | Sessão do navegador | Encerra a sessão. Envie `{}` como corpo. |
| `POST /api/senha/solicitar` | Público | Recebe `email` e `role` e processa o envio do link em segundo plano. Usa a mesma resposta para contas conhecidas e desconhecidas. |
| `POST /api/senha/redefinir` | Link de recuperação | Recebe `token`, `password` e `passwordConfirmation`, grava a nova senha e encerra as sessões anteriores. |
| `POST /api/matriculas` | Cadastro confirmado ou aluno autenticado | Cria matrícula e pagamento de teste pendentes ou retorna a tentativa pendente da conta. |
| `GET /api/matriculas/pendente` | Aluno | Recupera a tentativa aberta da conta. Uma sessão anônima recebe `order: null`. |
| `GET /api/matriculas/<id>` | Aluno | Retorna a matrícula de teste se pertencer à conta. |
| `POST /api/matriculas/<id>/pagamento-teste` | Aluno | Recebe `status: "approved"` ou `status: "declined"` para uma matrícula da conta. |
| `GET /api/painel` | Aluno ou equipe | Lista até 100 matrículas da conta ou da unidade da equipe, conforme o perfil autenticado. |

Na rota de matrícula, envie `planId`, `unitId` e `method` (`pix` ou `cartao`). Envie `coupon` para aplicar um desconto. Um visitante sem conta autenticada também envia `name`, `email`, `emailConfirmation`, `phone`, `cpf` e `password` após confirmar o e-mail no mesmo navegador. O CPF fica no banco e fora dos e-mails e das respostas do painel.

Erros de campos retornam normalmente `400`. As rotas usam `401` para sessão exigida ou credenciais inválidas, `403` para acesso incompatível, `404` para matrícula indisponível à conta, `409` para conflito de cadastro, `422` para validações do fluxo, `429` para reenvio precoce de código e `503` para indisponibilidade de envio, do banco ou de pagamentos de teste.

## Recuperação de senha

A solicitação usa o perfil escolhido no login. Para uma conta ativa, o servidor envia por e-mail um link de 30 minutos e guarda apenas o hash do token. Um novo envio para a mesma conta pode ocorrer após 60 segundos e substitui o link anterior. A rota de solicitação devolve a mesma resposta `202` para endereços cadastrados e desconhecidos. A resposta informa que a solicitação foi recebida.

Ao redefinir a senha, a API consome o token e incrementa a versão de sessão na mesma transação. Cookies com a versão anterior perdem acesso. O aluno ou funcionário volta ao login e entra com a nova senha.

## Tabelas

| Tabela | Dados e vínculos |
| --- | --- |
| `students` | Nome, e-mail, telefone, CPF e data de cadastro. O CPF pode estar ausente em alunos cadastrados antes da migração `005`. |
| `web_accounts` | E-mail, perfil, hash da senha, confirmação de e-mail, versão da sessão e vínculo com aluno ou unidade. |
| `plans` | Nome, duração em dias, preço em centavos e situação no catálogo. |
| `units` | Identificador e nome de cada unidade. |
| `coupons` e `coupon_plans` | Regras dos cupons e planos elegíveis. |
| `enrollments` | Aluno, plano, unidade, cupom, preço contratado, situação e validade. Novas matrículas exigem unidade. |
| `payments` | Matrícula, valor, método, provedor, referência e situação. O valor é vinculado ao total da matrícula. O banco permite um registro com status `approved` por matrícula. |
| `email_verifications` | Código protegido por hash com chave, vínculo de sessão, validade, tentativas e data de confirmação. |
| `welcome_emails` | Mensagem de boas-vindas associada à conta e data de envio. Sem data de envio, fica pendente. |
| `password_resets` | Hash do link, conta, data da solicitação e prazo de validade. A redefinição consome o registro. |
| `schema_migrations` | Versões aplicadas e data de aplicação. |

## Migrações

O arquivo [`db/migrate.sql`](../db/migrate.sql) aplica as versões em ordem, registra cada versão no banco e pode ser executado novamente para aplicar somente as versões pendentes. O conjunto roda dentro de uma transação com bloqueio para evitar duas execuções simultâneas.

| Versão | Mudança |
| --- | --- |
| [`001`](../db/migrations/001_schema.sql) | Esquema inicial de alunos, planos, cupons, matrículas e pagamentos. |
| [`002`](../db/migrations/002_catalog.sql) | Planos Mensal e Trimestral e cupom `HIGH10`. |
| [`003`](../db/migrations/003_units.sql) | Cadastro de unidades e vínculo obrigatório nas novas matrículas. |
| [`004`](../db/migrations/004_web_accounts.sql) | Contas e perfis do aluno e da equipe. |
| [`005`](../db/migrations/005_email_verification_and_cpf.sql) | CPF, confirmação de e-mail e controle de envio das boas-vindas. |
| [`006`](../db/migrations/006_password_resets.sql) | Recuperação de senha e invalidação das sessões anteriores. |

Após receber uma nova migração, rode na raiz do repositório:

```powershell
docker compose exec -T db psql -X -U high_academia -d high_academia -f /db/migrate.sql
```
