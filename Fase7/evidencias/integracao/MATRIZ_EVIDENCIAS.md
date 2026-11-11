# Matriz de evidências — Integração

Execução UTC: `20261111T112058Z`. Resultado: **PASSOU**.

Os cinco itens abaixo agrupam os requisitos dos três blocos do enunciado. As imagens são capturas de relatórios automáticos de testes reais, não telas da interface do Jenkins/Wireshark.

| Requisito do enunciado | Print que prova | Arquivo da captura | Resultado |
|---|---|---|---|
| 1. Infraestrutura, DNS e DHCP | DNS A/PTR/CNAME e lease DHCP .150 registrado para o cliente | [01_rede_dns_dhcp.png](execucoes/20261111T112058Z/capturas/01_rede_dns_dhcp.png) | PASSOU |
| 2. Dois microsserviços e comunicação por nome | Dois health checks 200; Pedidos retorna 200 e identifica URL HTTPS e IP do Catálogo | [02_servicos_rest.png](execucoes/20261111T112058Z/capturas/02_servicos_rest.png) | PASSOU |
| 3. Autenticação: sem token 401 / com token 200 | Sem JWT: 401; JWT inválido: 401; login e JWT válido: 200 | [03_autenticacao.png](execucoes/20261111T112058Z/capturas/03_autenticacao.png) | PASSOU |
| 4. Git, Jenkins, build e publicação | Commit Git, build SUCCESS, duas DLLs publicadas e SHA256 igual ao artefato Jenkins | [04_jenkins_deploy.png](execucoes/20261111T112058Z/capturas/04_jenkins_deploy.png) | PASSOU |
| 5. Segurança do transporte: HTTP versus TLS | HTTP legível com cabeçalho fictício; HTTPS com TLS Application Data e sem HTTP legível | [05_http_tls.png](execucoes/20261111T112058Z/capturas/05_http_tls.png) | PASSOU |

## Validação de inicialização e reinício

**Reinicio fisico do Windows: PASSOU.** Boot anterior: 2026-11-10 18:51:17 UTC; novo boot: 2026-11-11 00:24:46 UTC. Suite posterior: `20261111T112058Z`. [Captura 06](execucoes/20261111T112058Z/capturas/06_reinicio_windows.png) e [registro do reinicio](reinicio-validado.json).

Formatos: matriz Markdown, capturas PNG, PCAPs para Wireshark e JSONs operacionais usados pelos scripts.


**Subida do zero: PASSOU.** Execução `20261111T112058Z`, iniciada em projeto Docker sem volumes prévios. [Registro estruturado](subida-limpa-validada.json).


