#!/bin/sh
set -eu
umask 077
# O bind mount pode ser criado como root em hosts Linux.
chown 1000:1000 /publicacao
chmod 755 /publicacao
if [ ! -f /auth/pronto ]; then
    secret=$(openssl rand -base64 48 | tr -d '\n')
    password=$(openssl rand -hex 24)
    pfxpassword=$(openssl rand -hex 24)
    openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 365 \
        -keyout /auth/catalogo.key -out /certificados/catalogo.crt \
        -subj '/CN=catalogo.vinheria.local' \
        -addext 'subjectAltName=DNS:catalogo.vinheria.local' >/dev/null 2>&1
    export pfxpassword
    openssl pkcs12 -export -out /auth/catalogo.pfx \
        -inkey /auth/catalogo.key -in /certificados/catalogo.crt \
        -passout env:pfxpassword
    printf "JWT_SECRET='%s'\nJWT_CLIENT_ID='pedidos-service'\nJWT_CLIENT_PASSWORD='%s'\nTLS_CERT_PATH='/auth/catalogo.pfx'\nTLS_CERT_PASSWORD='%s'\n" \
        "$secret" "$password" "$pfxpassword" > /auth/catalogo.env
    printf "JWT_CLIENT_ID='pedidos-service'\nJWT_CLIENT_PASSWORD='%s'\n" "$password" > /pedidos-auth/pedidos.env
    chmod 644 /certificados/catalogo.crt
    touch /auth/pronto
fi
if [ ! -s /jenkins-auth/password ]; then
    openssl rand -hex 24 > /jenkins-auth/password
    chown 1000:1000 /jenkins-auth/password
    chmod 400 /jenkins-auth/password
fi
# Só o código dos dois serviços e o Jenkinsfile entram no Git; nenhum segredo/evidência.
if [ ! -d /repositorio/vinheria.git ]; then
    git init --bare --initial-branch=main /repositorio/vinheria.git >/dev/null
fi
workdir=$(mktemp -d)
git clone /repositorio/vinheria.git "$workdir" >/dev/null 2>&1
cd "$workdir"
git config user.name 'Integracao Vinheria'
git config user.email 'integracao@vinheria.local'
# Espelha também remoções de arquivos do snapshot anterior.
git rm -r --ignore-unmatch Fase7 >/dev/null
cp -R /fonte/. "$workdir"/
git add Fase7
if ! git diff --cached --quiet; then
    git commit -m 'Snapshot dos microsservicos e pipeline integrado' >/dev/null
    git push origin main >/dev/null 2>&1
fi
chmod -R a+rX /repositorio
echo 'Segredos e certificado preparados; snapshot Git publicado (sem valores sensíveis).'
