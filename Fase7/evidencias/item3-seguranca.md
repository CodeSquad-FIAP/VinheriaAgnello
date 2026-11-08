# Item 3 — Comunicação segura entre microsserviços

## Objetivo

Implementar e demonstrar a comunicação autenticada entre os microsserviços Pedidos e Catálogo da Vinheria Agnello, utilizando REST, JWT e HTTPS, além de comparar o tráfego HTTP e HTTPS no Wireshark.

## 1. Contrato de comunicação — REST

A comunicação entre Pedidos e Catálogo utiliza HTTP com endpoints REST.

| Método | Endpoint | Finalidade | Autenticação |
|---|---|---|---|
| POST | /auth/login | Validar as credenciais e emitir um JWT | Credenciais no JSON |
| GET | /vinhos | Consultar o catálogo de vinhos | Bearer JWT |
| GET | /vinhos/{id} | Consultar um vinho específico | Bearer JWT |
| GET | /pedidos | Consultar pedidos e integrar com o Catálogo | Pedidos autentica no Catálogo |

### Por que REST e não mensageria?

Optamos por REST porque o serviço de Pedidos precisa consultar imediatamente as informações do Catálogo para responder à requisição.

REST permite realizar a consulta diretamente e receber a resposta na mesma operação, com uma implementação simples e adequada ao escopo acadêmico.

A mensageria seria interessante para processos assíncronos, como notificações ou eventos de atualização de estoque, mas acrescentaria complexidade desnecessária a essa consulta síncrona.

Uma limitação do REST é que o serviço de Pedidos depende da disponibilidade do Catálogo durante a consulta.

## 2. Autenticação JWT

O Catálogo disponibiliza o endpoint `POST /auth/login`.

Após validar as credenciais recebidas, esse endpoint gera um JWT assinado com HS256.

O segredo utilizado na assinatura é obtido da variável de ambiente `JWT_SECRET`, não ficando armazenado diretamente no código-fonte.

O serviço de Pedidos solicita um token e o envia ao Catálogo utilizando o cabeçalho:

`Authorization: Bearer <token>`

As rotas protegidas validam a assinatura e a validade do JWT.

### Resultados esperados

- Sem JWT: HTTP 401 Unauthorized.
- Com JWT válido: HTTP 200 OK.
- Com JWT inválido ou expirado: HTTP 401 Unauthorized.

## 3. Preparação do ambiente

Pré-requisitos: Windows com PowerShell, Git e Docker Desktop em execução.

Na raiz do repositório, executar:

```powershell
.\Fase7\infra\scripts\gerar-ambiente.ps1
```

Esse script gera o arquivo `.env` e o certificado HTTPS autoassinado para `catalogo.vinheria.local`, incluindo o nome DNS no Subject Alternative Name (SAN).

Em seguida:

```powershell
docker compose -f .\Fase7\infra\docker-compose.yml --env-file .\Fase7\infra\.env up -d --build dns catalogo pedidos cliente
```

As credenciais e a chave privada são mantidas fora do versionamento.

### Validação em clone limpo

O procedimento foi validado num clone novo do repositório (`git clone`, sem copiar nenhum arquivo à mão), em 08/11/2026:

```powershell
git clone https://github.com/CodeSquad-FIAP/VinheriaAgnello.git
cd VinheriaAgnello
.\Fase7\infra\scripts\gerar-ambiente.ps1
```

Saída do script:

```
Ambiente configurado com sucesso!
Credenciais e certificado HTTPS gerados.
Certificado para: catalogo.vinheria.local
```

Arquivos gerados: `Fase7/infra/.env` (LF, sem BOM) e `Fase7/infra/certs/catalogo.{pfx,crt}`. O certificado foi conferido com `certutil -dump`:

```
NotBefore: 07/11/2026 22:42
NotAfter: 07/11/2027 22:52
Nome DNS=catalogo.vinheria.local
```

Com o Docker Desktop em execução:

```powershell
docker compose -f .\Fase7\infra\docker-compose.yml --env-file .\Fase7\infra\.env up -d --build dns catalogo pedidos cliente
```

Os quatro contêineres (`vinheria-dns`, `vinheria-catalogo`, `vinheria-pedidos`, `vinheria-cliente`) subiram sem ajuste manual. A verificação de DNS de dentro da rede:

```
docker exec vinheria-cliente getent hosts catalogo.vinheria.local
172.28.0.10       catalogo.vinheria.local
```

Os testes de autenticação da seção 4 e a integração Pedidos → Catálogo foram repetidos nesse clone e retornaram 401 sem token, 200 com JWT e 200 na rota `/pedidos`, com o Catálogo atendido em `https://catalogo.vinheria.local:8443`.

A negociação TLS foi confirmada de dentro da rede:

```
docker run --rm --network vinheria-net --dns 172.28.0.53 alpine:latest \
  sh -c "apk add --no-cache openssl >/dev/null; echo | openssl s_client -connect catalogo.vinheria.local:8443 -servername catalogo.vinheria.local"

subject=CN=catalogo.vinheria.local
issuer=CN=catalogo.vinheria.local
New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
Protocol: TLSv1.3
```

Ou seja, o certificado gerado localmente é aceito pelo serviço de Pedidos e a comunicação entre os microsserviços ocorre em TLS 1.3.

## 4. Testes de autenticação

### 4.1. Acesso sem token — 401

```powershell
docker exec vinheria-cliente curl -sS -i --max-time 15 http://catalogo.vinheria.local:8080/vinhos
```

Resultado observado: `HTTP/1.1 401 Unauthorized`.

O cabeçalho `WWW-Authenticate: Bearer` indica que o endpoint exige autenticação Bearer.

### 4.2. Acesso com token — 200

No PowerShell, carregar as credenciais locais, solicitar o JWT e executar a chamada autenticada:

```powershell
$config = @{}

Get-Content .\Fase7\infra\.env | ForEach-Object {
    if ($_ -match '^([^#=]+)=(.*)$') {
        $config[$matches[1]] = $matches[2]
    }
}

$body = @{
    clientId = $config["JWT_CLIENT_ID"]
    password = $config["JWT_CLIENT_PASSWORD"]
} | ConvertTo-Json -Compress

$login = $body | docker exec -i vinheria-cliente curl -sS -X POST -H "Content-Type: application/json" --data-binary "@-" http://catalogo.vinheria.local:8080/auth/login | ConvertFrom-Json

if (-not $login.access_token) {
    throw "Falha ao obter JWT"
}

$token = $login.access_token

docker exec vinheria-cliente curl -sS -i --max-time 15 -H "Authorization: Bearer $token" http://catalogo.vinheria.local:8080/vinhos
```

Resultado observado: `HTTP/1.1 200 OK`, com os quatro vinhos retornados.

A rota HTTP é utilizada aqui para demonstrar a autenticação e sua exposição sem TLS. A comunicação entre os microsserviços utiliza HTTPS.

### 4.3. Integração Pedidos → Catálogo via HTTPS

```powershell
docker exec vinheria-cliente curl -sS -i --max-time 15 http://pedidos.vinheria.local:8080/pedidos
```

Resultado observado: `HTTP/1.1 200 OK`.

O serviço de Pedidos autentica no Catálogo e realiza a consulta utilizando:

`https://catalogo.vinheria.local:8443`

O certificado do Catálogo é confiável para o serviço de Pedidos porque seu certificado público foi instalado no contêiner.

## 5. Análise com Wireshark — HTTP versus HTTPS

### HTTP sem TLS

Na captura HTTP, o Wireshark permite inspecionar o conteúdo da requisição, incluindo método, URL, cabeçalhos e dados transmitidos em texto claro.

O JWT enviado no cabeçalho `Authorization: Bearer` também pode ser visualizado.

Isso representa um risco porque alguém com acesso ao tráfego poderia copiar um token ainda válido e utilizá-lo para acessar endpoints protegidos.

### HTTPS com TLS

Na captura HTTPS, o Wireshark mostra a negociação TLS e pacotes de `Application Data` cifrados.

O conteúdo das requisições, o JWT e as respostas da API não ficam legíveis diretamente na captura.

O HTTPS oferece confidencialidade e integridade dos dados em trânsito e permite autenticar o servidor por meio do certificado, desde que sua validade e sua cadeia de confiança sejam verificadas.

### O que ainda fica exposto?

Mesmo com HTTPS, observadores da rede ainda podem identificar metadados como endereços IP, portas, quantidade de pacotes, seus tamanhos e horários das conexões.

Dependendo da configuração da rede e do TLS, consultas DNS e o nome do servidor também podem ser observados.

O certificado autoassinado utilizado neste projeto é adequado para demonstração, mas exige configuração explícita de confiança. Em produção, recomenda-se usar certificados de uma autoridade certificadora confiável, controlar sua validade e realizar a renovação.

## 6. Evidências

### HTTP 401 sem JWT

O teste demonstra que o Catálogo bloqueia requisições sem autenticação.

![Resposta 401](prints/catalogo-401-sem-token.png)

### HTTP 200 com JWT

O teste demonstra o envio do cabeçalho `Authorization: Bearer` e o retorno dos quatro vinhos cadastrados.

![Resposta 200](prints/catalogo-200-com-jwt.png)

### Integração Pedidos e Catálogo

O serviço de Pedidos consulta o Catálogo por HTTPS, utilizando autenticação JWT.

![Pedidos HTTPS](prints/pedidos-https-200-docker.png)

### Wireshark — HTTP sem TLS

A captura HTTP demonstra que o JWT pode ser identificado no tráfego em texto claro. O valor completo do token foi ocultado na imagem.

![HTTP com token ocultado no print](prints/wireshark-http-token-ocultado.png)

### Wireshark — HTTPS com TLS 1.3

A captura HTTPS demonstra o tráfego cifrado, incluindo registros de `Application Data`, sem exposição direta do JWT.

![HTTPS TLS 1.3](prints/wireshark-https-tls13.png)

### Capturas PCAP

Os arquivos PCAP foram preparados como evidências da comparação HTTP versus HTTPS.

- [HTTP sem TLS — http_sem_tls.pcap](seguranca/http_sem_tls.pcap) — captura que permite visualizar o cabeçalho Authorization e o JWT no tráfego HTTP.
- [HTTPS com TLS 1.3 — https_com_tls.pcap](seguranca/https_com_tls.pcap) — captura que demonstra a negociação TLS e o tráfego cifrado.

### Credenciais presentes nas capturas

A captura HTTP contém, em texto claro, a senha enviada no corpo do `POST /auth/login` e dois JWTs completos.

Esses valores são inertes fora do ambiente em que foram capturados, por construção e não por confiança:

- o `.env` com `JWT_SECRET` e `JWT_CLIENT_PASSWORD` nunca foi versionado: está no `.gitignore` do projeto;
- o `Fase7/infra/scripts/gerar-ambiente.ps1` gera `JWT_SECRET`, senha do cliente e senha do certificado com `RandomNumberGenerator` a cada clone, então cada instalação assina e valida tokens com um segredo próprio e o JWT da captura não tem assinatura válida em nenhuma outra;
- o repositório é privado, com acesso restrito à equipe do projeto.

No ambiente em que as capturas foram feitas o segredo e a senha foram além disso substituídos e os contêineres reiniciados. Foram executados dois testes com os valores registrados na captura:

| Verificação | Resultado observado |
|---|---|
| Requisição à rota `/vinhos` com o JWT antigo capturado | HTTP 401 Unauthorized |
| Tentativa de login com a senha antiga capturada | HTTP 401 Unauthorized |
| Comunicação Pedidos → Catálogo após a atualização | HTTP 200 OK |

Os resultados confirmam que o JWT e a senha registrados na captura não são mais aceitos nem no ambiente que os gerou.

As credenciais das capturas não devem ser reutilizadas em outros ambientes.

## 7. Conclusão

A integração entre os microsserviços foi implementada e validada com JWT HS256 e HTTPS.

Os testes comprovaram o bloqueio de requisições não autenticadas, o acesso autorizado com Bearer JWT e a comunicação segura entre Pedidos e Catálogo.

A análise do Wireshark demonstrou que o HTTP expõe o token em texto claro, enquanto o HTTPS protege o conteúdo transmitido, embora ainda permita observar determinados metadados da comunicação.

Também foi validada a geração automática das configurações de ambiente e dos certificados HTTPS em uma cópia do projeto, facilitando sua reprodução por outros integrantes do grupo.
