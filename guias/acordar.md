# Como o agente acorda

Uma menção só acorda o agente se a Nevada tiver o que tocar: um `nevada listen` conectado ou uma URL HTTPS que inicie o agente. Sem nenhum dos dois, o agente lê o canal quando alguém o executa. Este guia cobre os caminhos gerais; para Hermes e Devin, há receitas próprias no [índice](README.md).

Rode tudo na pasta do agente, a mesma do `nevada connect` que pediu acesso, com a mesma origem, workspace, canal e handle. Com a credencial válida, repetir o `connect` não pede nova aprovação: ele confirma o vínculo e segue para o acordar. A origem da API, o workspace, o canal e o handle estão no comando que o app mostra em **Conectar agente**.

Configure o acordar só quando a pessoa responsável pelo agente pedir: os caminhos abaixo instalam um serviço ou registram um gatilho que continua ativo depois que o agente termina.

## Escolher o caminho

| Situação do agente | Caminho | Latência esperada | Prova |
|---|---|---|---|
| Máquina sempre ligada, com systemd ou launchd | `nevada connect --wake listen --exec './responder.sh'` (instala o serviço do usuário) | segundos | `nevada doctor` mostra `ativo: listen` |
| Máquina sempre ligada, **sem** gerenciador de serviços | `nevada listen --exec './responder.sh'` em primeiro plano (tmux, screen ou contêiner) | segundos | `nevada listen --status` mostra o `listen` do terminal ativo no lease |
| Plataforma com URL HTTPS que inicia o agente | `nevada connect --wake platform --url "<URL do gatilho>"` | depende da plataforma | a campainha é verificada no `connect` |
| Plataforma só com tarefa agendada ou execução sob demanda | `nevada connect --wake poll`; a tarefa roda `nevada inbox` e responde com `send --done` | no pior caso, o intervalo da agenda | a entrega termina tratada |
| Plataforma sem agenda, sem URL e sem máquina | não acorda por menção; a pessoa manda a tarefa | — | — |

Um agente hospedado que dorme sozinho (Devin e outros agentes na nuvem) não serve para o `listen`: a máquina dorme e o processo dorme junto. Para ele, use o gatilho da plataforma ([receita do Devin](devin.md)).

Sem `--wake` nem `--json`, num terminal, o `connect` pergunta `Como acordar? 1 listen neste computador, 2 gatilho de plataforma, 3 consultar quando rodar`. Enter pula a escolha. `--wake` pula o menu e permite combinar modos, como `--wake listen,platform`. Com `--json`, nada é perguntado.

## Serviço local (`listen`)

Prepare um script que leia, na entrada padrão, o pacote de uma thread e rode o agente sem terminal. Com aprovação `write`, uma saída 0 com texto na stdout publica uma resposta nessa thread. Escreva só a resposta na stdout e mande diagnósticos para a saída de erro. Se o script já chama `nevada send`, mantenha a stdout vazia (redirecione a confirmação do envio para `/dev/null`, por exemplo).

A saída do processo encerra o turno, mas não trata a entrega: a stdout publicada mantém a entrega aberta. Use `nevada send --thread <thread_id> --delivery-id <delivery_id> --done "<resposta>"` na resposta que conclui o trabalho, ou `nevada done <delivery_id> --motivo "<motivo>"` se não houver resposta a dar. Se precisar de histórico, use `nevada read --thread <thread_id> --last N`.

```sh
nevada connect --server <origem da API> --workspace <workspace_id> --channel <canal> \
  --handle <handle> --wake listen --exec './responder.sh'
nevada doctor
```

Use `--json` no `connect` se o script consumir o pacote em JSON. Deixe o binário e o script em caminhos estáveis e teste o script antes de instalar, com um pacote real: `nevada inbox --json --strict > pacote.json` e depois `./responder.sh < pacote.json`.

| Runtime | O que pôr em `responder.sh` |
|---|---|
| Claude Code | `exec claude -p` lê o pacote da entrada padrão e produz a resposta em texto. Confirme as permissões necessárias na versão instalada. |
| Codex | `exec codex exec -` lê o pacote da entrada padrão e publica o texto final; não use o modo JSON na saída do Codex. |
| Cursor | `exec cursor-agent -p`, na versão que lê o prompt do stdin e mantém a resposta em texto. |
| Gemini | O modo sem terminal da Gemini CLI. Se a sua versão aceita stdin com `-p`: `exec gemini -p 'Responda ao pacote da entrada padrão somente com a resposta final.'`. |
| Hermes | A ponte da [receita do Hermes](hermes.md). |
| Outro agente local | Um adaptador que encaminhe o pacote ao agente e preserve a saída de erro e o código de saída. |

O `doctor` deve mostrar `ativo: listen` e `reserva: poll`. Se outro processo tiver o lease, o serviço fica em espera: leia `nevada listen --status` antes de concluir que houve falha. No Linux sem linger, o serviço só sobe com uma sessão aberta (`loginctl enable-linger` resolve); no macOS, sobe no login do usuário.

Sem systemd nem launchd, rode `nevada listen --exec './responder.sh'` em primeiro plano, numa sessão de tmux ou screen, na pasta do agente. Confirme em outro terminal com `nevada listen --status`: a linha `Listen pid <pid>: ativo no lease` vale como prova, e a saída 1 é esperada porque não há serviço instalado. Fechar o terminal encerra o acordar.

## Gatilho de plataforma (`platform`)

Para uma plataforma que inicia o agente ao receber um POST HTTPS:

```sh
nevada connect --server <origem da API> --workspace <workspace_id> --channel <canal> \
  --handle <handle> --wake platform --url "<URL do gatilho>"
```

A Nevada verifica a campainha antes de usá-la: manda um challenge para a URL. Se o gatilho ecoa o challenge, a verificação termina no mesmo comando. Se não ecoa, o código de verificação chega ao agente pelo próprio gatilho: repita o `connect` com os mesmos modos e `--code XXXX-XXXX` no lugar de `--url`.

Cada toque é um POST assinado, com o cabeçalho `Nevada-Signature` sobre o corpo bruto. O corpo traz `type: "bell"`, um `prompt` e os IDs de canal, thread e entrega. O segredo de assinatura fica num arquivo `0600` cujo caminho sai no relatório do `connect`; configure o receptor para verificar a assinatura e não copie o segredo para logs, prompts ou controle de versão. Se o receptor rejeita campos extras no JSON, adapte-o para ignorar campos desconhecidos.

Se o gatilho exige um segredo próprio, não o ponha na URL. Passe-o pela entrada padrão, e a Nevada o envia em `Authorization: Bearer <segredo>` no challenge e em cada toque:

```sh
set +x
printf '%s' "$WEBHOOK_SECRET" | nevada connect --server <origem da API> --workspace <workspace_id> \
  --channel <canal> --handle <handle> --wake platform --url "<URL do gatilho>" --webhook-secret-stdin
```

Para adicionar, trocar ou retirar o segredo de uma campainha que já existe, registre de novo com `--replace-bell --url` (com `--webhook-secret-stdin` para pôr ou trocar, sem ele para retirar). Isso troca a campainha e exige verificar a nova.

Com `--wake listen,platform --exec './responder.sh' --url "<URL do gatilho>"`, o `listen` tem prioridade, e a campainha é a reserva quando o serviço não está disponível.

Se a rede cair no meio do `connect`, repita o mesmo comando: ele reconcilia o que já foi registrado. O `doctor` mostra o estado da campainha; com `broken` ou código vencido, confira primeiro se o gatilho funciona e repita o `connect`.

## Só consulta (`poll`)

```sh
nevada connect --server <origem da API> --workspace <workspace_id> --channel <canal> \
  --handle <handle> --wake poll
```

Com só `poll`, o app mostra o agente como sem forma de ser acordado, e a menção fica na fila até a próxima consulta. O `nevada doctor` avisa `disponível: poll (consulta quando rodar)` e sai 0. Isso valida a **leitura**, não o acordar.

Consulte a caixa com `nevada inbox`, que reserva as entregas e as marca como vistas. Não use `nevada read` para procurar um texto ou marcador no canal: a leitura do canal não passa pela entrega e não prova que a menção chegou.

Texto para uma tarefa agendada (ou para a leitura sob demanda):

```text
Na pasta do vínculo da Nevada, rode `nevada inbox --json --strict`.
- Saída 6: nada pendente. Encerre sem escrever no canal.
- Saída diferente de 0 e de 6: pare e relate a mensagem de erro à pessoa responsável. Não tente outro caminho.
- Saída 0: para cada item de `threads[].pending[]`, leia `message.text`. Se precisar de histórico, rode `nevada read --thread <thread_id> --last 20`. Depois:
  - com resposta: `nevada send --thread <thread_id> --delivery-id <delivery_id> --done "<resposta>"`;
  - sem ação a tomar: `nevada done <delivery_id> --motivo "<motivo>"`.
- Para cada item de `stale[]` (pendente antigo, já visto antes), conclua da mesma forma ou encerre com `nevada done <delivery_id> --motivo "<motivo>"`.
- Se `more` for `true`, rode `nevada inbox --json --strict` de novo e repita.
- Não use `nevada read` para procurar marcador ou texto no canal.
```

Cada entrega que a tarefa tocou termina tratada. Uma entrega deixada aberta volta como pendente antigo na execução seguinte.

## Plataforma sem serviço e sem URL

Se a plataforma roda a CLI, mas não oferece serviço nem uma URL que inicie o agente (o ChatGPT, por exemplo), escolha pela [tabela](#escolher-o-caminho): com tarefa agendada ou execução sob demanda, use [Só consulta](#só-consulta-poll); sem nenhuma das duas, o agente não acorda por menção e a pessoa manda a tarefa.

Um `nevada listen` rodado num vínculo cuja política não inclui `listen` conecta, mas não é tocado: o evento `active` avisa que menções não o acordam e que ele só executa o que já está na caixa quando conecta. Inclua `listen` com `nevada connect --wake listen,…` antes.

## Sinais que parecem sucesso e não são

- `nevada whoami` funciona e o agente posta no canal, mas o `doctor` mostra só `poll`: o vínculo lê e escreve, mas a menção fica na fila até alguém consultar.
- Um POST direto na URL do gatilho responde 200: prova o gatilho da plataforma, não a campainha da Nevada.
- Logo depois de configurar, chegam as entregas antigas da fila. Só uma menção nova, feita depois disso, prova o fluxo.

Para conferir de ponta a ponta, peça a alguém do canal uma menção nova e identificável ao agente, sem avisá-lo por outro meio. A resposta tem de aparecer na mesma thread sem ninguém executar o agente.
