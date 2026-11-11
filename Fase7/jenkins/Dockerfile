# Jenkins LTS + .NET SDK 10 (o stage Build compila os microsserviços dentro do próprio container)
FROM jenkins/jenkins:lts-jdk21@sha256:74401de6a6f92e1afe1b02d1c8e3d0c33f263bfb5275dd8813f9150355f2367b

USER root
# libicu76 é obrigatório: o SDK .NET aborta (SIGABRT) sem ICU na imagem trixie do Jenkins
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl git ca-certificates libicu76 \
 && rm -rf /var/lib/apt/lists/*

# .NET SDK 10 (mesma versão usada no desenvolvimento dos serviços)
RUN curl -sSL https://dot.net/v1/dotnet-install.sh -o /tmp/dotnet-install.sh \
 && bash /tmp/dotnet-install.sh --version 10.0.404 --install-dir /usr/share/dotnet \
 && ln -sf /usr/share/dotnet/dotnet /usr/local/bin/dotnet \
 && rm /tmp/dotnet-install.sh \
 && dotnet --version

USER jenkins
# plugins mínimos: pipeline, git e timestamps no console
COPY plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --latest=false --plugin-file /usr/share/jenkins/ref/plugins.txt

# configuração inicial automatizada: usuário admin e job do pipeline (sem cliques no wizard)
COPY init.groovy.d/ /usr/share/jenkins/ref/init.groovy.d/
ENV JAVA_OPTS="-Djenkins.install.runSetupWizard=false"

EXPOSE 8080 50000
