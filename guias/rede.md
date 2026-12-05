# Rede, proxy e certificados

Como a CLI `nevada` sai pela rede: proxy por variáveis de ambiente, certificados de CA e o que o serviço do `listen` leva do shell. As mensagens da CLI sobre proxy e CA apontam para este guia. O resumo está no [README](../README.md#instalar).

Desde a v0.1.2, a CLI sai pela rede como o `curl`: usa o proxy das variáveis de ambiente e confia nas CAs do sistema, além das raízes embutidas. Isso vale para todos os comandos, inclusive o WebSocket do `listen`. Cada pedido HTTP tem até 15 s, e a abertura do WebSocket também, contando o `CONNECT` (ou a negociação SOCKS5) no proxy. Na v0.1.1, eram 5 s e 10 s, sem proxy. O TLS oferece só o ALPN `http/1.1`.

**Proxy**

- Para uma origem `https://`, vale a primeira variável definida entre `https_proxy`, `HTTPS_PROXY`, `all_proxy` e `ALL_PROXY` que traga um proxy `http://`, `socks5://` ou `socks5h://`. Uma variável que a CLI não usa é ignorada, como na v0.1.1, e a busca segue para a próxima.
- O valor é `http://[usuário:senha@]host[:porta]` ou só `host:porta`, com porta padrão 80. Caractere especial na credencial vai em percent-encoding. A credencial só vai para o proxy, no `CONNECT`, e não aparece em nenhuma saída.
- SOCKS5 (RFC 1928), com a mesma forma: `socks5://[usuário:senha@]host[:porta]` ou `socks5h://…`, porta padrão 1080. Como no `curl`, no `socks5h://` quem resolve o nome da origem é o proxy (serve para uma rede sem DNS próprio), e no `socks5://` a CLI resolve o nome aqui e manda o IP ao proxy. A credencial vai na autenticação de usuário e senha do SOCKS5 (RFC 1929), em UTF-8, com até 255 bytes em cada parte. Até a v0.1.2, uma variável com socks era ignorada.
- `no_proxy` (ou, se ela faltar, `NO_PROXY`) é uma lista separada por vírgula. `*` desliga o proxy. Um domínio vale também para os subdomínios, com ou sem `.` ou `*.` na frente. Também aceita IP, com ou sem porta (IPv6 entre colchetes, como `[fd00::1]:8443`), e CIDR, como `10.0.0.0/8` ou o abreviado `169.254/16`.
- Vão sempre direto, sem proxy: a origem `http://`, que a CLI só aceita em `127.0.0.1` e `[::1]`, e todo host de loopback. O token nunca passa em texto claro por um proxy, e `HTTP_PROXY` não é usado.
- No macOS, a CLI não usa o proxy dos Ajustes do Sistema (o que `scutil --proxy` mostra), como a v0.1.1, o `curl`, o Go e o Node. Se a rede exige esse proxy, defina `HTTPS_PROXY`, com a senha se ele pedir. Quando a origem iria para ele (fora da lista de exceções), o `doctor` avisa `direto; o proxy do sistema do macOS (<host>:<porta>) não é usado pela CLI; defina HTTPS_PROXY se a rede exigir`, e a falha de rede diz `Servidor indisponível. O proxy do sistema do macOS (<host>:<porta>) não é usado pela CLI; defina HTTPS_PROXY com um proxy http:// ou socks5h:// e tente novamente.`
- **Não suportados:**
  - socks4 (`socks4://`, `socks4a://`, `socks://`), `https://` como esquema do proxy e valores que não são URL: a variável é ignorada. O `doctor` avisa `<VARIÁVEL> usa socks4, que a CLI não usa` (ou `<VARIÁVEL> não é um proxy http://, socks5:// ou socks5h:// válido`), e, se a conexão direta falha, a mensagem é `Servidor indisponível. <VARIÁVEL> usa socks4, que a CLI não usa; defina HTTPS_PROXY com um proxy http:// ou socks5h:// e tente novamente.` (ou com a outra frase);
  - proxy automático (PAC ou WPAD). No macOS, quando a origem iria para ele, o `doctor` avisa `o proxy automático (PAC) do macOS não é usado pela CLI`, e a falha de rede diz `Servidor indisponível. O proxy automático (PAC) do macOS não é usado pela CLI; defina HTTPS_PROXY com um proxy http:// ou socks5h:// e tente novamente.`;
  - o proxy das configurações do GNOME ou do KDE.

  Se `all_proxy` aponta para um socks4 e `https_proxy` para um proxy `http://`, vale o `https_proxy`.

**Certificados**

As raízes embutidas (as da Mozilla, pelo `webpki-roots`) sempre valem. A elas se somam:

1. `SSL_CERT_FILE` e `SSL_CERT_DIR` (PEM; diretórios separados por `:`). Qualquer uma das duas, mesmo sozinha, substitui todas as raízes do sistema, diferente do OpenSSL, que troca só o arquivo ou só o diretório. Sem elas, vale o sistema:
   - **Linux:** todo bundle que existir, sem repetir links: `/etc/ssl/certs/ca-certificates.crt` (Debian, Ubuntu, Alpine, Arch, Gentoo, NixOS), `/etc/pki/tls/certs/ca-bundle.crt` e `/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem` (RHEL, Fedora, CentOS, Amazon Linux), `/etc/ssl/ca-bundle.pem` e `/var/lib/ca-certificates/ca-bundle.pem` (openSUSE), `/etc/ssl/cert.pem` e `/etc/ca-certificates/extracted/tls-ca-bundle.pem`. Sem nenhum desses arquivos, valem os de `/etc/ssl/certs`. Num container sem bundle, só as embutidas.
   - **macOS:** os certificados de `/Library/Keychains/System.keychain` (onde o administrador ou o MDM instala a CA da empresa) e de `/System/Library/Keychains/SystemRootCertificates.keychain`, lidos com `/usr/bin/security`, mais o `/etc/ssl/cert.pem`.
2. Sempre somadas: `NODE_EXTRA_CA_CERTS`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE` e `NIX_SSL_CERT_FILE`. Há sandboxes de agente que só definem uma delas.

Um arquivo ausente ou ilegível não derruba a CLI: aparece como aviso no `nevada doctor`.

Uma CA desconhecida continua recusada, com saída 5: `O certificado do servidor não é confiável. Se a rede intercepta TLS, instale a CA no sistema ou indique SSL_CERT_FILE.` Não existe opção que desligue a verificação.

Limites:

- **macOS:**
  - os ajustes de confiança do Keychain não são lidos: um certificado do System.keychain marcado "Nunca confiar" é aceito;
  - o keychain de login fica de fora: uma CA instalada só pelo usuário, como a do mitmproxy ou do Charles, precisa de `SSL_CERT_FILE`.
- **Termux e sistemas fora de Linux e macOS:** não são alvo da CLI.

**Quem vê o quê**

- **Proxy só de túnel (`CONNECT` ou SOCKS5):** vê o host e a porta. Não vê o token, o código do `connect` nem as mensagens.
- **Proxy que intercepta TLS com uma CA em que a máquina confia** (comum em empresas e em sandboxes de agente):
  - vê o tráfego decifrado, inclusive o token do agente, o código do `connect` e as mensagens;
  - pode agir como o agente;
  - é o mesmo que o `curl` e o `install.sh` já fazem nessa máquina;
  - um token exposto se revoga com `nevada logout`.

`nevada doctor` mostra o proxy em uso (host, porta, o esquema quando é socks e a variável de onde veio, nunca a credencial) e cada fonte de raízes com a contagem.

**O serviço do `listen`**

O `nevada listen --install` leva ao arquivo do serviço as variáveis de rede que o shell dele define, não vazias: `https_proxy`, `HTTPS_PROXY`, `all_proxy`, `ALL_PROXY`, `no_proxy`, `NO_PROXY`, `SSL_CERT_FILE`, `SSL_CERT_DIR`, `NODE_EXTRA_CA_CERTS`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE` e `NIX_SSL_CERT_FILE`. Rode o `--install` no shell em que a CLI já funciona (o `nevada doctor` desse shell passa) e o serviço sai pela rede do mesmo jeito. O texto do `--install` lista os nomes levados (`Rede do shell levada ao serviço: HTTPS_PROXY, SSL_CERT_FILE.`), nunca os valores.

- Um caminho relativo de CA vira absoluto pela pasta em que o `--install` rodou, porque o serviço não roda nela.
- O valor fica no arquivo do serviço, que é `0600` (só o seu usuário lê), como já fica o resto da configuração. Isso inclui a credencial do proxy, se a variável a traz: ela fica em repouso no disco, com a mesma proteção do token no armazenamento do perfil. O `systemctl --user show` e o `launchctl print` também a mostram, só para o seu usuário. O comando do `--exec` recebe as mesmas variáveis.
- As variáveis entram na impressão que decide o reinício: mudar o proxy ou a CA no shell e repetir o `--install` regrava o arquivo e reinicia o serviço; repetir sem mudança não reinicia. Tirar a variável do shell e repetir o `--install` a tira do arquivo.
- Um valor com caractere de controle (inclusive quebra de linha) ou fora de UTF-8 sai 2 sem instalar nada, com o nome da variável na saída de erro.
- Sem nenhuma dessas variáveis no shell, o arquivo é o mesmo da v0.1.2.

O gerenciador do serviço ainda pode acrescentar variáveis por conta própria (no Linux, `systemctl --user set-environment` ou `~/.config/environment.d/`; no macOS, `launchctl setenv`), que eram o contorno da v0.1.2. O que o arquivo traz vale sobre elas. Uma variável que só o gerenciador define continua chegando ao serviço e não conta como configuração pendente; se ela muda a rota, o `doctor` avisa. Para não haver duas fontes, apague o contorno antigo (`systemctl --user unset-environment …`, o arquivo de `environment.d`, `launchctl unsetenv …`) e repita o `--install`.

O `nevada doctor` compara o que o `listen` do serviço usa com o que o shell usaria: o proxy (esquema, host, porta e se leva credencial, nunca a credencial em si) e o conjunto de raízes, sem olhar o nome da variável nem o caminho do arquivo. Se algo difere, a linha `rede do serviço` avisa, por exemplo `o serviço do listen sai direto, e este shell sai pelo proxy p:3128 (HTTPS_PROXY); rode nevada listen --install de novo neste shell, que leva ao serviço o proxy e as CAs dele; veja <endereço deste guia>`. Até a v0.1.4, o fim da mensagem cita `docs/cli/instalacao.md#rede-proxy-e-certificados`, que é o caminho deste guia na documentação interna. Um serviço que ainda roda uma CLI anterior à 0.1.2 sempre gera aviso, até ser reiniciado com a CLI atual.
