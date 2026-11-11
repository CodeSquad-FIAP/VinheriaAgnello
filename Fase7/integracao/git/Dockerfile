FROM alpine:3.22
RUN apk add --no-cache git git-daemon
EXPOSE 9418
CMD ["git", "daemon", "--reuseaddr", "--base-path=/repositorio", "--export-all", "--listen=0.0.0.0", "/repositorio"]
