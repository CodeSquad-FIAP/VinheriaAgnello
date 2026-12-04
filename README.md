# Vinheria Agnello — projeto integrado FIAP 3ESOA

Repositório que reúne as entregas do ano na **Vinheria Agnello**, uma adega fictícia usada como estudo de caso da FIAP. O trabalho atravessa sete fases: do protótipo de loja virtual até uma infraestrutura integrada com microsserviços, DNS interno, TLS, JWT e pipeline de CI.

**Curso:** Engenharia de Software — FIAP · **Turma:** 3ESOA · **Grupo:** CodeSquad · **Ano:** 2026

---

## O que tem aqui

| Pasta | Conteúdo | Stack |
|---|---|---|
| `Web/` | Loja virtual com cadastro de clientes, login e catálogo de vinhos | Java 17, Jakarta Servlets 6, JSP/JSTL, Tomcat 10, Maven |
| `Mobile/` | App Android da adega, com persistência local | Kotlin, Jetpack Compose, Room |
| `Arduino/` | Estação de monitoramento da câmara de vinhos (temperatura, umidade e luminosidade) simulada no Wokwi | C++ (Arduino), Wokwi |
| `MQTT/` | Ponte entre o broker e o dashboard, com fluxo Node-RED pronto para importar | Python, MQTT, Node-RED |
| `Fase7/` | Ambiente integrado: microsserviços Catálogo e Pedidos, rede simulada e deploy automatizado | ASP.NET Core, Docker Compose, dnsmasq, Jenkins |
| `Documentacao/` | Relatórios, ADRs, diagramas de arquitetura e matriz de evidências | Markdown, LaTeX, draw.io |

## Arquitetura da Fase 7

```
cliente DHCP ──▶ dnsmasq (DNS + DHCP, 172.28.0.53)
                      │
                      ├── catalogo.vinheria.local  ── Catálogo de Vinhos  (HTTPS + JWT)
                      └── pedidos.vinheria.local   ── Pedidos             (REST → Catálogo)
                                                        │
                                              Git interno ──▶ Jenkins ──▶ dotnet publish
```

- **Catálogo** e **Pedidos** são APIs ASP.NET Core com endereço fixo na rede `172.28.0.0/16`.
- **Pedidos** resolve o Catálogo pelo DNS interno e chama a API por HTTPS com token JWT.
- Rota protegida sem token responde **401**; com token válido, **200**.
- O **Jenkins** compila os dois projetos, publica os artefatos e compara os hashes das DLLs publicadas.
- A proteção TLS cobre o trecho **Pedidos → Catálogo**; Jenkins fica restrito a `127.0.0.1:8080`.

## Como rodar

**Ambiente integrado (Fase 7)** — precisa de Docker Desktop em modo Linux:

```bash
docker compose up -d --build
docker compose wait testes
docker compose logs testes
```

O executor deve terminar com código `0` e os cinco grupos de teste devem indicar **PASSOU**. O primeiro build baixa imagens, pacotes e plugins, então exige internet.

**Aplicação web (Fase 3–6)** — Java 17, Maven, Tomcat 10. Passo a passo completo em [`Web/README.md`](Web/README.md):

```bash
cd Web
export ADMIN_USER=admin@agnello.com
export ADMIN_PASSWORD_HASH=<hash BCrypt da senha local>
mvn package
# copie target/vinheriaagnello.war para o Tomcat 10 e suba o serviço
```

Login em **http://localhost:8080/vinheriaagnello/auth/login** (ou **http://localhost:8080/auth/login** se publicado como `ROOT.war`). O admin é semeado a partir de `ADMIN_USER`/`ADMIN_PASSWORD_HASH` (PR de segurança #4); sem as variáveis, nenhum admin é semeado — cadastre-se pela tela de cadastro. O hash é BCrypt (`$2a$`, recomendado; `$2b$` não é aceito — o jbcrypt 0.4 não entende essa revisão) ou SHA-256 em hexadecimal (64 caracteres, legado) — ver `Web/README.md`. Os dados são in-memory e se perdem ao reiniciar o Tomcat.

**App Android:** só camada de dados — **não** é um app testável como aplicativo. O `Mobile/` tem apenas a persistência local (Room: entidade, DAO e banco), sem telas, sem Repository/ViewModel. Testável apenas por compilação:

```bash
cd Mobile
./gradlew assembleDebug
```

**Firmware do Arduino:** abra `Arduino/VinheriaSensores` no Wokwi ou na Arduino IDE; a lista de bibliotecas está em `libraries.txt`.

## Documentação

- [`Fase7/README.md`](Fase7/README.md) — roteiro completo da simulação integrada e limites do que foi comprovado
- [`Fase7/evidencias/integracao/MATRIZ_EVIDENCIAS.md`](Fase7/evidencias/integracao/MATRIZ_EVIDENCIAS.md) — matriz de evidências da entrega
- [`Documentacao/Fase6/`](Documentacao/Fase6/) — arquitetura de serviços, padrões, integração e governança
- [`Documentacao/IoT/RelatorioIoT.tex`](Documentacao/IoT/RelatorioIoT.tex) — relatório do circuito e do firmware
- [`Web/README.md`](Web/README.md) e [`Mobile/README.md`](Mobile/README.md) — detalhes de cada aplicação

## Configuração e segredos

Nenhuma credencial real fica no repositório. Os arquivos de exemplo trazem apenas o formato esperado.

Para testar o login da loja localmente, defina as variáveis de ambiente `ADMIN_USER` e
`ADMIN_PASSWORD_HASH` antes de rodar a aplicação (o hash deve ser gerado por ambiente;
nunca versione senhas). Sem essas variáveis, nenhum administrador é semeado — cadastre-se
pela tela de cadastro. Atenção: valores antigos que já estiveram versionados podem
permanecer no histórico do git e precisam ser rotacionados, mesmo após esta correção.

- `Fase7/infra/.env.example` — chaves JWT, cliente e certificado usadas pelo Docker Compose
- `Web/src/VinheriaAgnello.Server/src/VinheriaAgnello.API/appsettings.json` — conexão e chaves de desenvolvimento

Copie o `.env.example` para `.env` e preencha no seu ambiente. `.env`, certificados (`.pfx`, `.pem`, `.key`) e keystores estão no `.gitignore`.

Variáveis da aplicação web e do MQTT (definidas no ambiente, nunca no repositório):

- `ADMIN_USER` / `ADMIN_PASSWORD_HASH` — login do administrador da Web. O hash é BCrypt (`$2a$`, recomendado; `$2b$` não é aceito — o jbcrypt 0.4 não entende essa revisão) ou SHA-256 em hexadecimal (64 caracteres, legado); gere com ferramenta externa — ver `Web/README.md`.
- `HIVEMQ_HOST` — endereço do broker HiveMQ usado pelo fluxo Node-RED (`MQTT/node_red_vinheria_flow.json`); defina no ambiente antes de importar o fluxo.

## Nota sobre os PCAPs da Fase 7 (PR #4)

Os testes automatizados da Fase 7 **não** dependem dos arquivos `.pcap` de evidência apagados no PR #4 (`Fase7/evidencias/seguranca/http_sem_tls.pcap` e `https_com_tls.pcap`): o `Fase7/integracao/testes/testar.py` gera os próprios PCAPs a cada execução (`http_demo.pcap` e `https_tls.pcap`, via `tcpdump`) e analisa com TShark. Os trechos da documentação que citam os PCAPs apagados como evidência anexada (`Fase7/README.md`, `Fase7/integracao/README.md`, `Fase7/evidencias/item3-seguranca.md` e a matriz de evidências) ficam desatualizados após o merge do #4, até que novos PCAPs sanitizados sejam gerados ou os textos ajustados.

## Equipe

| Integrante | RM |
|---|---|
| Yasmin Kimura | 557413 |
| Roger Viana | 97540 |
| Kevin Benevides | 557898 |
| André Luiz Flores | 554952 |
| Arthur Corrêa | 97781 |

---

Projeto acadêmico. Os nomes de vinhos, clientes e cidades citados nas massas de teste são fictícios e não há integração com sistemas reais.
