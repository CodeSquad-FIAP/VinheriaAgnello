FROM alpine:3.22
RUN apk add --no-cache openssl git
COPY Fase7/services /fonte/Fase7/services
COPY Fase7/jenkins/Jenkinsfile /fonte/Fase7/jenkins/Jenkinsfile
COPY Fase7/integracao/bootstrap/preparar.sh /preparar.sh
RUN sed -i 's/\r$//' /preparar.sh
ENTRYPOINT ["sh", "/preparar.sh"]
