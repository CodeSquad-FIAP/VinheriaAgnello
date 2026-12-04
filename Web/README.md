# Vinheria Agnello

Aplicação web Java (Jakarta EE) com Servlets e JSP, construída com Maven e deployada no Google Cloud Compute Engine.

**Stack:** Java 17 · Jakarta Servlet 6 · JSP · JSTL · Tomcat 10 · Maven

---

## Acesso

A instância de demonstração no Google Cloud foi desativada após a entrega da fase. Para rodar localmente, compile o WAR e publique no Tomcat 10 — instruções abaixo.

---

## Como rodar localmente

### Pré-requisitos

- Java 17 (`java -version` deve mostrar 17.x)
- Maven
- Tomcat 10 (10.1.x)

### 1. Build

```bash
cd Web
mvn package
# gera target/vinheriaagnello.war
```

### 2. Login do administrador (variáveis de ambiente)

O admin é semeado a partir das variáveis de ambiente — sem nenhuma senha no código. **Isso depende do PR de segurança #4** (`fix/seguranca-linkedin`), que faz o `seed()` ler as variáveis; sem #4, vale o admin demo da `main` (senha em texto claro no código, a ser removida por #4).

```bash
export ADMIN_USER=admin@agnello.com
export ADMIN_PASSWORD_HASH=<hash BCrypt da senha local>
```

Gere o hash BCrypt com ferramenta externa (não versione o valor, nem a senha):

```bash
pip install bcrypt
python3 -c "import bcrypt; h=bcrypt.hashpw(b'sua-senha-local', bcrypt.gensalt(rounds=12)).decode(); print(h.replace('$2b$', '$2a$', 1))"
# use a saída completa ($2a$..., 60 caracteres) na variável
# O bcrypt do Python gera $2b$ por padrão; o prefixo é trocado para $2a$
# porque o jbcrypt 0.4 usado pela aplicação não entende $2b$ (um hash $2b$
# é recusado no login, sem HTTP 500). Para senhas normais (< 72 bytes,
# sem byte nulo) o hash é o mesmo nas duas revisões.
```

Formatos aceitos: **BCrypt (`$2a$`, 60 caracteres) — recomendado** — ou **SHA-256 em hexadecimal minúsculo (64 caracteres) — legado**, mantido para compatibilidade de migração: quem já gerou `ADMIN_PASSWORD_HASH` como SHA-256 continua logando sem trocar nada. Para migrar para BCrypt, gere um hash novo e troque a variável. Um hash `$2b$` **não** é aceito (jbcrypt 0.4 não entende essa revisão; o login é recusado, sem HTTP 500) — gere o hash em `$2a$` com o comando acima. A verificação em `InMemoryDatabase.authenticate()` aceita os dois formatos (BCrypt `$2a$` com `checkpw`; SHA-256 com comparação em tempo constante) e o cadastro pela tela já grava as senhas como BCrypt. O SHA-256 legado pode ser gerado com `printf '%s' 'sua-senha-local' | sha256sum` (use só os 64 caracteres hexadecimais). Sem as variáveis, após #4 nenhum admin é semeado — cadastre-se pela tela de cadastro.

Passe as variáveis ao Tomcat antes de subir (ou grave-as em `$CATALINA_HOME/bin/setenv.sh`):

```bash
export ADMIN_USER=admin@agnello.com
export ADMIN_PASSWORD_HASH=<hash BCrypt>
$CATALINA_HOME/bin/startup.sh
```

### 3. Deploy no Tomcat 10

```bash
# WAR com o nome da aplicação (URL /vinheriaagnello/):
cp target/vinheriaagnello.war $CATALINA_HOME/webapps/
$CATALINA_HOME/bin/startup.sh
```

Acesse **http://localhost:8080/vinheriaagnello/** — o Tomcat redireciona `/` para `/auth/login` (HTTP 302, comportamento esperado). A tela de login é **http://localhost:8080/vinheriaagnello/auth/login**.

Para servir na raiz (URL `/auth/login` direto), publique como `ROOT.war`:

```bash
$CATALINA_HOME/bin/shutdown.sh
rm -rf $CATALINA_HOME/webapps/ROOT $CATALINA_HOME/webapps/ROOT.war
cp target/vinheriaagnello.war $CATALINA_HOME/webapps/ROOT.war
$CATALINA_HOME/bin/startup.sh
# login em http://localhost:8080/auth/login
```

### 4. MQTT / Node-RED (opcional)

O fluxo `MQTT/node_red_vinheria_flow.json` usa `${HIVEMQ_HOST}` como endereço do broker (trocado pelo PR #4). Defina no ambiente **antes** de importar o fluxo no Node-RED:

```bash
export HIVEMQ_HOST=<host do broker HiveMQ>
```

O teste local da Web não precisa de MQTT.

### Observações do ambiente local

- O armazenamento de dados é **in-memory** (`InMemoryDatabase.java`) — os dados são perdidos ao reiniciar o Tomcat. Isso é esperado para o escopo do projeto.
- O Tomcat redireciona `/` para `/auth/login` via `RootRedirectServlet` — o HTTP 302 ao acessar a raiz é comportamento correto.
- O app Android (`Mobile/`) é só camada de dados (Room) — sem UI. Não é um app testável como aplicativo; testável apenas por compilação (`./gradlew assembleDebug`). Ver `Mobile/README.md` e o README da raiz.

---

## Infraestrutura — Google Cloud Compute Engine

| Item | Valor |
|---|---|
| Projeto | `project-afd32909-8926-457c-aa2` |
| Máquina | `e2-micro` (free tier) |
| Zona | `us-east1-b` |
| SO | Debian 12 |
| Disco | 30 GB Standard (`pd-standard`) |
| IP público | liberado após a entrega |

> A instância `e2-micro` em `us-east1`, `us-east4` ou `us-west1` é elegível ao **Always Free** do GCP — sem custo mensal.

---

## Como foi feito o deploy

### 1. Pré-requisitos locais

- Google Cloud CLI
- Autenticação via `gcloud init`

### 2. Criar a VM

```bash
gcloud compute instances create vinheria-vm \
  --project=project-afd32909-8926-457c-aa2 \
  --zone=us-east1-b \
  --machine-type=e2-micro \
  --image-family=debian-12 \
  --image-project=debian-cloud \
  --boot-disk-size=30GB \
  --boot-disk-type=pd-standard \
  --tags=http-server
```

### 3. Abrir a porta 8080

```bash
gcloud compute firewall-rules create allow-8080 \
  --project=project-afd32909-8926-457c-aa2 \
  --allow tcp:8080 \
  --target-tags http-server
```

### 4. Acessar a VM

```bash
gcloud compute ssh vinheria-vm \
  --zone=us-east1-b \
  --project=project-afd32909-8926-457c-aa2
```

### 5. Instalar dependências na VM

```bash
# Java 17 + Maven (Java 21 não está disponível no Debian 12 sem configuração extra)
sudo apt update && sudo apt install -y openjdk-17-jdk maven git

# Tomcat 10.1.54
wget https://dlcdn.apache.org/tomcat/tomcat-10/v10.1.54/bin/apache-tomcat-10.1.54.tar.gz
tar -xzf apache-tomcat-10.1.54.tar.gz
sudo mv apache-tomcat-10.1.54 /opt/tomcat
sudo chmod +x /opt/tomcat/bin/*.sh
```

### 6. Adicionar swap (necessário no e2-micro com 1 GB RAM)

```bash
sudo fallocate -l 1G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### 7. Clonar, buildar e deployar

```bash
git clone https://github.com/CodeSquad-FIAP/VinheriaAgnello.git
cd VinheriaAgnello
mvn package -DskipTests

/opt/tomcat/bin/shutdown.sh
rm -rf /opt/tomcat/webapps/ROOT /opt/tomcat/webapps/ROOT.war
cp target/vinheriaagnello.war /opt/tomcat/webapps/ROOT.war
/opt/tomcat/bin/startup.sh
```

---

## Observações

- O `pom.xml` foi ajustado de Java 21 para Java 17, pois o Debian 12 não oferece `openjdk-21-jdk` no repositório padrão.
- O armazenamento de dados é **in-memory** (`InMemoryDatabase.java`) — os dados são perdidos ao reiniciar o Tomcat. Isso é esperado para o escopo do projeto.
- O Tomcat redireciona `/` para `/auth/login` via `RootRedirectServlet` — o HTTP 302 ao acessar a raiz é comportamento correto.
