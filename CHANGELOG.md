# Notas de atualização da HIGH Academia

Histórico dos marcos registrados no Git. Use o [modelo de notas de atualização](docs/modelo-notas-de-atualizacao.md) para registrar as próximas entregas.

## 12/12/2026 · Recuperação de senha e restauração

Commit `e1e56e4`.

- As telas de aluno e equipe ganharam o link **Esqueci minha senha**. A API envia a solicitação de recuperação por e-mail para contas ativas.
- O link de redefinição vale por 30 minutos e pode ser usado uma vez. Após salvar a nova senha, os acessos anteriores são encerrados.
- A migração `006` adiciona os pedidos de redefinição e a versão da sessão de cada conta.
- O teste de restauração usa um backup temporário em uma base separada e compara dados, restrições e índices com a origem.
- Os nove testes automatizados passaram. A restauração reproduziu o conteúdo das 12 tabelas, além de 64 restrições e 25 índices.

## 12/12/2026 · Cadastro com e-mail confirmado e CPF

Commit `18202ed`.

- O formulário passou a pedir o e-mail duas vezes e um CPF válido e único para novos alunos.
- O código enviado por e-mail tem seis dígitos e vale por 10 minutos. A verificação está vinculada ao navegador que solicitou o código, com cinco tentativas e intervalo de 60 segundos para novo envio ao mesmo endereço.
- O cadastro confirmado cria a conta e a matrícula pendente. O e-mail de boas-vindas informa o plano, a unidade, a duração, o valor e o endereço da Área do Aluno.
- Mensagens de boas-vindas com falha ficam pendentes. O sistema tenta novamente no login do aluno ou por comando administrativo.
- O Mailpit passou a receber os e-mails de desenvolvimento pelo Docker. A migração `005` adicionou CPF, confirmação de e-mail e registro de boas-vindas ao PostgreSQL.
- Foram adicionados seis testes automatizados. O fluxo com SMTP local também foi verificado no navegador.

## 12/12/2026 · API, unidades e áreas de acesso

Commit `d6bd727`.

- A API Flask passou a servir o site e a ler planos, unidades e cupons do PostgreSQL.
- A matrícula ganhou seleção obrigatória de **Un- Florianópolis** ou **Un-SaoJose**. A unidade aparece no resumo e na confirmação. As matrículas anteriores podem receber a unidade posteriormente.
- Foram criados o login de aluno e o login de funcionário. O aluno consulta as próprias matrículas. A equipe consulta somente as matrículas da unidade cadastrada na conta.
- O fluxo de teste passou a persistir matrículas e pagamentos. O servidor valida o preço e o cupom, recupera pagamentos pendentes e mantém a unidade e o desconto se houver uma nova tentativa após recusa.
- Foi adicionado o acesso por endereço IP privado para testar o site no Android pela mesma rede. As migrações `003` e `004` registraram unidades e contas.

## 12/12/2026 · Banco de dados local

Commit `ec46503`.

- Foi configurado o PostgreSQL 17 com Docker Compose e volume persistente.
- As migrações `001` e `002` criaram o esquema de alunos, planos, cupons, matrículas e pagamentos, além do catálogo inicial.
- O banco passou a conferir o vínculo do cupom com o plano, o valor do pagamento e a unicidade da aprovação por matrícula.
- O DBeaver foi instalado na máquina de desenvolvimento com um perfil de conexão local e um atalho na Área de Trabalho.

## 10/12/2026 · Primeira prévia do site

Commits `092ea97` e `95c9139`.

- Site em preto e ciano com apresentação da estrutura, galeria ilustrativa de musculação, cardio e treino funcional e ajustes para celular.
- Abertura com foto e vídeo em loop, controle de pausa e suporte à preferência de movimento reduzido.
- Planos Mensal e Trimestral, anúncio do cupom `HIGH10` e animação do preço promocional do plano Mensal.
- Formulário de matrícula com simulação de Pix e cartão. A aprovação gerava uma matrícula fictícia e exibia a validade. O progresso da demonstração era salvo no navegador.

## Estado de publicação

O sistema integrado funciona no ambiente de desenvolvimento. A preparação para o lançamento oficial, o SMTP da HIGH e a integração com um provedor de pagamento real estão descritos no [guia de operação](docs/operacao.md#preparação-para-publicação).
