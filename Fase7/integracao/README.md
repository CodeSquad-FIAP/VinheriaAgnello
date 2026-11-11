# Integração, testes e evidências

## Subir tudo do zero

Pré-requisitos: Docker Desktop iniciado em modo Linux, Docker Compose v2, internet no primeiro build, porta local 8080 livre e subnet `172.28.0.0/24` sem conflito. Execute **na raiz do projeto**:

```powershell
docker compose up -d --build
```

Esse único comando constrói e inicia DNS/DHCP, Catálogo, Pedidos, Git local, Jenkins e o executor de testes. Um serviço de preparação gera segredos aleatórios, certificado com SAN e o repositório Git antes dos dependentes. Não precisa de `.env`, certificado prévio, conta GitHub ou wizard do Jenkins. Na primeira execução as imagens, os plugins e os pacotes NuGet são baixados.

O comando retorna após iniciar o executor; a suíte continua por alguns minutos. Para esperar a conclusão e verificar o código de saída:

```powershell
docker compose wait testes
docker compose logs testes
Get-Content .\Fase7\evidencias\integracao\resultado-atual.json
```

`testes` deve terminar com código **0**, os cinco grupos devem indicar **PASSOU**, e `preparar` também deve terminar com código **0**. Os seis serviços restantes continuam ativos. Reexecutar somente a suíte, criando novo build e nova pasta de evidências:

```powershell
docker compose run --rm testes
```

Use somente o `docker-compose.yml` da raiz para executar este ambiente integrado.

## Antes de subir: derrube o ambiente antigo

Este compose usa a subnet `172.28.0.0/24` e publica `127.0.0.1:8080`. Os composes das fases anteriores
(`Fase7/infra/docker-compose.yml` e `Fase7/jenkins/docker-compose.yml`) ocupam a mesma faixa e a mesma porta,
com `container_name` fixo, então os dois ambientes não coexistem:

```powershell
docker compose -f Fase7/infra/docker-compose.yml down
docker compose -f Fase7/jenkins/docker-compose.yml down
```

Com algum deles no ar, o `up` falha com `failed to allocate gateway (172.28.0.1): Address already in use` ou
`port is already allocated` na 8080.

## O que a suíte comprova

1. DNS direto, reverso e CNAME; IPs esperados; concessão DHCP vigente no dnsmasq, cliente alcançável e renovação contínua.
2. `/health` dos dois serviços; Pedidos consulta Catálogo pelo nome DNS, usando HTTPS e JWT, e retorna dois pedidos/quatro vinhos.
3. Ausência de token, token inválido e senha incorreta retornam 401; login válido e rotas protegidas retornam 200. Certificado validado, sem `-k` ou bypass TLS.
4. Git possui commit em `main`; Jenkins faz checkout, publica os dois projetos .NET e arquiva os artefatos. A suíte exige `SUCCESS`, número do build e commit corretos nos `BUILD_INFO.txt` e SHA256 idêntico entre DLL publicada e DLL arquivada no Jenkins.
5. PCAP HTTP revela um cabeçalho **sintético**, sem credencial válida. PCAP HTTPS contém login/consulta reais cifrados. TShark (analisador do Wireshark) identifica Application Data e nenhuma requisição HTTP legível; a suíte procura senhas/tokens reais em ambos os PCAPs e falha se encontrar.

O enunciado tem três blocos. A matriz os desdobra nos cinco critérios acima para cobrir a entrega; não há cinco blocos numerados no texto original.

## Rede e limites da simulação

| Serviço | Endereço | Papel |
|---|---|---|
| DNS | 172.28.0.53 | dnsmasq, zona vinheria.local e DHCP |
| Catálogo | 172.28.0.10 | HTTP 8080 para demonstração, HTTPS 8443 para integração |
| Pedidos | 172.28.0.11 | REST 8080; chama Catálogo via HTTPS |
| Git | 172.28.0.20 | repositório somente leitura, protocolo Git interno |
| Jenkins | 172.28.0.30 | interface em http://localhost:8080 |
| Testes | 172.28.0.80 | roteiro, PCAPs e capturas de relatório |
| Cliente DHCP | inicial .99, concessão .150 | executa DORA, aplica IP/gateway/DNS e renova a concessão |

Catálogo/Pedidos usam IP estático do Docker; não se afirma que obtêm endereço por DHCP. O DHCP usa `.150–.199`, separado do pool dinâmico Docker `.224/27`. As portas de DNS, DHCP, Git e APIs não são publicadas no host. Somente Jenkins é publicado, em `127.0.0.1:8080`.

A proteção TLS demonstrada cobre **Pedidos → Catálogo**. O cliente → Pedidos e o Git interno são HTTP/Git sem TLS, restritos à rede do laboratório. O certificado é autoassinado e a confiança é instalada explicitamente. A publicação é uma pasta simulando produção, como permitido no enunciado; o pipeline não atualiza os containers em execução.

## Repositório e Jenkins

O bootstrap cria um Git bare em volume Docker, com snapshot dos dois microsserviços e `Jenkinsfile`, commit e branch `main`. O Jenkins acessa `git://repositorio/vinheria.git`; não há dependência de repositório privado externo. Alterações no código entram no snapshot ao repetir `docker compose up -d --build`.

O usuário Jenkins é `admin`. Para acesso manual, copie a senha gerada diretamente para a área de transferência, sem exibi-la no terminal:

```powershell
docker compose exec -T jenkins cat /jenkins-auth/password | Set-Clipboard
```

Cole no login de `http://localhost:8080` e depois limpe a área de transferência (`Set-Clipboard -Value ''`). A suíte autentica automaticamente e não imprime a senha. Os valores secretos ficam nos volumes Docker; não nos fontes ou nas capturas.

Publicação no host: `Fase7/jenkins/publicacao/catalogo/` e `pedidos/`. Cada pasta contém DLL, dependências e `BUILD_INFO.txt`. Os artefatos também ficam arquivados no build do Jenkins.

## Banco de evidências

- Matriz pronta para copiar no PDF: `Fase7/evidencias/integracao/MATRIZ_EVIDENCIAS.md`.
- Resultado da última execução: `resultado-atual.json`.
- Cada execução tem diretório próprio `execucoes/AAAAMMDDTHHMMSSZ/`, preservando as anteriores.
- Capturas: `capturas/01_rede_dns_dhcp.png` até `05_http_tls.png`, todas **1600×900**, mesma janela visual e rodapé.
- São capturas Chromium de **relatórios de execução real**, identificadas como tal, e não imitações das interfaces Jenkins/Wireshark.
- Markdown: matriz para o PDF. PNG: capturas exigidas. PCAP: tráfego que pode ser examinado no Wireshark. JSON: resultados e horários de boot lidos pelos scripts para validação automática; não é material adicional para o PDF.
- Use os arquivos apontados pela matriz atual.
- HTML é apenas um intermediário temporário de renderização das capturas.
- Uma execução comum preserva os links para os comprovantes anteriores de reinício e subida limpa, identificando a execução em que cada requisito foi comprovado. Isso não declara que houve um novo reinício.

## Teste depois de reiniciar o Windows

Reiniciar o Docker ou recriar containers não equivale a reiniciar a máquina. Para comprovar o requisito sem declarar uma execução inexistente:

1. Antes de reiniciar, execute `powershell -ExecutionPolicy Bypass -File .\Fase7\integracao\validar-reinicio.ps1 -RegistrarAntes`.
2. Salve seus trabalhos e reinicie o Windows normalmente.
3. Abra o Docker Desktop e execute `powershell -ExecutionPolicy Bypass -File .\Fase7\integracao\validar-reinicio.ps1` na raiz.

O script exige que o boot atual seja posterior ao registrado. Depois executa o comando único e uma nova suíte, registra os dois horários de boot e exige resultado PASSOU. Atualiza a matriz e o JSON e gera a captura adicional `06_reinicio_windows.png` no mesmo padrão. Ele não reinicia nem desliga o computador automaticamente.

Para repetir um teste com volumes vazios, remova **somente este laboratório** com `docker compose down -v`, depois execute o comando único. Isso apaga os segredos, histórico Jenkins e Git dos volumes deste projeto; a publicação e as evidências no host permanecem. Não use esse comando em outro projeto.

## Referências de implementação

- [Docker Compose: ordem de inicialização e condições de dependência](https://docs.docker.com/compose/how-tos/startup-order/).
- [Plugin Git do Jenkins](https://plugins.jenkins.io/git/): usado via protocolo Git interno, mantendo a proteção contra checkout de diretórios locais.

## Reprodutibilidade e publicação

A imagem-base do Jenkins está fixada por digest, o SDK do Jenkins em 10.0.404 e os 58 plugins nas versões de `jenkins/plugins.txt`. Os demais pacotes de sistema e imagens .NET/Alpine ainda dependem dos registries: não se afirma reprodução bit a bit nem instalação offline. O bootstrap prepara as permissões da pasta de publicação para o UID 1000 do Jenkins; o pipeline limpa suas saídas antes de publicar.

As regras de `Fase7/.gitattributes` preservam os bytes das evidências em clones Windows. Os scripts são fornecidos com finais de linha LF para execução nos containers Linux.
