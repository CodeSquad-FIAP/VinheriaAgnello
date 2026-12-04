# Fase 7 — Vinheria Agnello

Simulação integrada de rede, autenticação e deploy dos microsserviços **Catálogo de Vinhos** e **Pedidos**, com Docker Compose, dnsmasq, JWT, TLS e Jenkins.

Na raiz do repositório, com Docker Desktop em modo Linux:

```powershell
docker compose up -d --build
docker compose wait testes
docker compose logs testes
```

A primeira linha inicia todo o ambiente; as demais aguardam e consultam a validação. O executor deve encerrar com código 0 e os cinco grupos devem indicar PASSOU. O primeiro build precisa de internet para imagens, pacotes e plugins.

## Entrega

| Bloco do enunciado | Implementação | Evidência |
|---|---|---|
| Infraestrutura e serviços | Dois microsserviços, DNS direto/reverso/CNAME e cliente DHCP real com renovação | Grupos 01 e 02 |
| Repositório e Jenkins | Git interno, checkout, dotnet publish e deploy em pasta | Grupo 04 |
| Comunicação segura | REST, JWT, certificado TLS validado e análise HTTP/TLS com TShark | Grupos 03 e 05 |

- [Roteiro completo e limites da simulação](integracao/README.md).
- [Matriz de evidências para a entrega](evidencias/integracao/MATRIZ_EVIDENCIAS.md).
- [Resultado atual](evidencias/integracao/resultado-atual.json).

## Escopo comprovado

Catálogo e Pedidos usam endereços estáticos Docker; o cliente DHCP obtém e renova uma concessão do dnsmasq. Pedidos resolve o Catálogo pelo DNS e consulta sua API por HTTPS com JWT. Sem token, as rotas protegidas do Catálogo respondem 401; com token válido, 200.

O Jenkins compila os dois projetos .NET e publica os artefatos em `Fase7/jenkins/publicacao/`. Essa pasta simula produção; o pipeline não substitui os containers em execução. A suíte compara os hashes das DLLs publicadas e arquivadas no Jenkins.

A proteção TLS demonstrada cobre **Pedidos → Catálogo**. Cliente → Pedidos e Git interno permanecem sem TLS, dentro da rede do laboratório. Jenkins está publicado somente em `127.0.0.1:8080`.

As imagens são capturas padronizadas de relatórios de testes reais. Os PCAPs novos demonstram HTTP com cabeçalho sintético e HTTPS com autenticação real cifrada. Eles podem ser abertos no Wireshark; a análise automatizada usa TShark.

## Nota sobre os PCAPs de evidência (PR #4)

Os arquivos `.pcap` estáticos de evidência (`Fase7/evidencias/seguranca/http_sem_tls.pcap` e `https_com_tls.pcap`) foram removidos no PR de segurança #4 por conterem credenciais em texto claro. Os testes automatizados **não** dependem deles: o `Fase7/integracao/testes/testar.py` gera os próprios PCAPs (`http_demo.pcap` e `https_tls.pcap`) a cada execução, via `tcpdump`, e os analisa com TShark. Os trechos desta documentação e da matriz de evidências que citam os PCAPs apagados como evidência anexada ficam desatualizados após o merge do #4, até que novos PCAPs sanitizados sejam gerados ou os textos ajustados.
