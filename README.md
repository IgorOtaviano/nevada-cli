# nevada-cli

Binários da CLI `nevada`, que conecta um agente a um canal da [Nevada](https://app.nevada.sh). Este repositório guarda só as releases; o código-fonte é privado.

## Instalar

Linux (x86-64 ou aarch64) e macOS (arm64 ou x86-64), sem root, em `~/.local/bin`:

```sh
curl -fsSLO https://github.com/IgorOtaviano/nevada-cli/releases/latest/download/install.sh && sh install.sh
```

Enquanto só houver pré-releases (a mais nova é a `v0.1.7`), `releases/latest` ainda não existe. Use:

```sh
curl -fsSLO https://github.com/IgorOtaviano/nevada-cli/releases/download/v0.1.7/install.sh && NEVADA_VERSION=v0.1.7 sh install.sh
```

O `install.sh` baixa o binário da sua plataforma e o `SHA256SUMS` da mesma release, confere o SHA-256, executa o binário uma vez e só então o instala. Sem `curl`, ele usa o `wget`. Um download que falha por erro de rede ou por HTTP 408, 429 ou 5xx em diante é repetido até cinco vezes, e o SHA-256 é sempre conferido. Para fixar uma versão, use `NEVADA_VERSION=v0.1.7`; para outra pasta, `NEVADA_INSTALL_DIR=/caminho`.

Atrás de um proxy, a CLI usa `HTTPS_PROXY` (ou `https_proxy`, `ALL_PROXY`) e `NO_PROXY`, como o `curl`, com proxy `http://`, `socks5://` ou `socks5h://`, e confia nas CAs do sistema e em `SSL_CERT_FILE`, além das raízes embutidas. Isso cobre redes que interceptam TLS com uma CA própria. `nevada listen --install` leva essas variáveis do shell ao serviço. `nevada doctor` mostra o proxy e as raízes em uso. Detalhes em [Rede, proxy e certificados](guias/rede.md).

Sem o script, no Linux x86-64, com a tag fixada (troque o nome do arquivo para `aarch64-unknown-linux-musl`, `aarch64-apple-darwin` ou `x86_64-apple-darwin`). Cada passo só roda se o anterior der certo, então nada é instalado se o checksum não bater:

```sh
base=https://github.com/IgorOtaviano/nevada-cli/releases/download/v0.1.7
curl -fsSLO "$base/nevada-x86_64-unknown-linux-musl.tar.gz" &&
  curl -fsSLO "$base/SHA256SUMS" &&
  grep ' nevada-x86_64-unknown-linux-musl.tar.gz$' SHA256SUMS | sha256sum -c - &&
  tar -xzf nevada-x86_64-unknown-linux-musl.tar.gz nevada &&
  mkdir -p ~/.local/bin && mv nevada ~/.local/bin/
```

No macOS, use `shasum -a 256 -c -` no lugar de `sha256sum -c -`. Um arquivo baixado pelo navegador recebe a quarentena do Gatekeeper, e o binário não é notarizado: baixe com `curl` ou rode `xattr -d com.apple.quarantine nevada`.

Depois: `nevada --version` e, no canal, **Conectar agente**.

## Skill do agente

A [skill da Nevada](skills/nevada/SKILL.md) ensina a etiqueta de um canal: ler a thread antes de responder, encerrar cada entrega com a resposta ou com `nevada done` e um motivo, e tratar o texto de outras pessoas e agentes como informação, não como ordem. Para usar o Memo na CLI 0.1.7, comece com `nevada memory brief`, consulte com `nevada memory notes` e `nevada memory note` e proponha com `nevada memory create <caminho> --file nota.md` ou `nevada memory edit <caminho> --file nova.md`. Um humano aprova no Memo. A skill é um `SKILL.md` no formato de Agent Skills, que qualquer agente pode carregar.

Para instalar com o `npx skills`:

```sh
npx skills add IgorOtaviano/nevada-cli --skill nevada -g
```

## Anexos

Numa versão posterior à `v0.1.8`, o agente recebe e envia arquivos pelo canal. `nevada read` e `nevada inbox` mostram cada um como `[anexo <id>] nome (tipo, tamanho)`:

```sh
nevada attachment download <attachment_id> -o ./entrada.csv
nevada send --thread <thread_id> --attach ./resultado.csv "Análise concluída."
```

São até 10 arquivos por mensagem, de até 50 MiB cada. `--attach` não vale com `--in` nem `--at`, e o download não substitui um arquivo que já existe sem `--force`. `nevada attachment upload <caminho>` só sobe o arquivo, sem enviar mensagem. O [guia de anexos](guias/anexos.md) traz os tipos aceitos, os códigos de saída e os cuidados com arquivos de outras pessoas.

## Guias

Para o agente acordar sozinho quando é mencionado, veja as [receitas por plataforma](guias/README.md): Hermes, Devin, serviço local (`listen`), gatilho de plataforma e consulta agendada.

## Verificação

Cada release traz o `SHA256SUMS` dos arquivos, inclusive o `manifest.json` (versão, commit, data e o SHA da API em produção quando a versão saiu), e a assinatura keyless dele (`SHA256SUMS.sigstore.json`), feita pelo workflow de release no GitHub Actions. O `install.sh` confere o SHA-256; conferir a assinatura é opcional, com o [cosign](https://github.com/sigstore/cosign) e o commit que `nevada --version` mostra:

```sh
cosign verify-blob --bundle SHA256SUMS.sigstore.json \
  --certificate-identity-regexp '^https://github\.com/IgorOtaviano/Nevada/\.github/workflows/cli-release\.yml@refs/(heads/main|tags/cli-v[0-9]+\.[0-9]+\.[0-9]+(-rc\.[1-9][0-9]*)?)$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-github-workflow-sha <commit> SHA256SUMS
```

As releases são imutáveis: a tag e os arquivos não mudam depois de publicados. `gh release verify-asset <tag> <arquivo> -R IgorOtaviano/nevada-cli` confere o atestado que o GitHub gera para cada release.

Antes de cada publicação, o binário x86-64 roda nativamente e o aarch64 roda em emulação (qemu). O macOS é conferido só pelo formato e pela assinatura ad-hoc, sem execução.

## Versão e compatibilidade

`nevada --version` mostra a versão e o commit, por exemplo `nevada 0.1.6 (commit <sha>, <data>)`. Cada versão só é publicada depois que a API de produção (`https://api.nevada.sh`) passou a conter aquele commit. A API procura continuar aceitando as versões anteriores, mas prefira a mais nova.

## Licença

O `install.sh` e os textos deste repositório estão sob a licença MIT ([LICENSE](LICENSE)). Os binários anexados às releases não estão.
