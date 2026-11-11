"""Testes reais e capturas de relatórios, sem Docker socket ou segredos nos logs."""
import base64
import datetime as dt
import hashlib
import html
import http.cookiejar
import json
import os
from pathlib import Path
import re
import select
import signal
import shutil
import socket
import ssl
import subprocess
import sys
import time
import tempfile
import urllib.error
import urllib.request

ROOT = Path('/evidencias')
RUN = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
OUT = ROOT / 'execucoes' / RUN
OUT.mkdir(parents=True, exist_ok=False)
CAP = OUT / 'capturas'
CAP.mkdir()
CONTEXT = ssl.create_default_context(cafile='/certificados/catalogo.crt')
ENV = dict(line.strip().split('=', 1) for line in Path('/auth/pedidos.env').read_text().splitlines())
ENV = {k: v.strip("'") for k, v in ENV.items()}
PASSWORD = Path('/jenkins-auth/password').read_text().strip()
SENSITIVE = [PASSWORD, ENV['JWT_CLIENT_PASSWORD']]
RESULTS = []
JENKINS = 'http://jenkins:8080'
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def clean(text):
    text = str(text)
    for value in SENSITIVE:
        text = text.replace(value, '[OCULTO]')
    return re.sub(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+', '[JWT OCULTO]', text)


def command(*args):
    result = subprocess.run(args, capture_output=True, text=True, timeout=45)
    if result.returncode:
        raise RuntimeError(clean(result.stderr[-1600:]))
    return result.stdout.strip()


def request(url, data=None, headers=None, jenkins=False):
    headers = dict(headers or {})
    if jenkins:
        headers['Authorization'] = 'Basic ' + base64.b64encode(('admin:' + PASSWORD).encode()).decode()
    if isinstance(data, dict):
        data = json.dumps(data).encode()
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        response = OPENER.open(req, timeout=30) if jenkins else urllib.request.urlopen(req, context=CONTEXT, timeout=30)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        return response.status, response.read(), dict(response.headers)


def parsed(url, **kwargs):
    status, body, headers = request(url, **kwargs)
    assert status == 200, f'{url}: esperado 200, recebido {status}'
    return json.loads(body)


def eventually(fn, seconds=180):
    end = time.monotonic() + seconds
    while True:
        try:
            return fn()
        except (OSError, AssertionError, ValueError) as exc:
            if time.monotonic() >= end:
                raise RuntimeError(f'Tempo esgotado: {clean(exc)}') from None
            time.sleep(3)


def infra():
    lines = []
    for host, expected in [('catalogo', '172.28.0.10'), ('pedidos', '172.28.0.11')]:
        name = host + '.vinheria.local'
        address = socket.gethostbyname(name)
        assert address == expected, f'DNS incorreto: {name} = {address}'
        lines.append(f'DNS {name} -> {address} [PASSOU]')
    direct = command('dig', '@172.28.0.53', 'catalogo.vinheria.local', '+short')
    reverse = command('dig', '@172.28.0.53', '-x', '172.28.0.11', '+short')
    alias = command('dig', '@172.28.0.53', 'www.vinheria.local', '+short')
    assert '172.28.0.10' in direct and 'pedidos.vinheria.local.' in reverse
    assert 'catalogo.vinheria.local.' in alias
    def lease():
        value = Path('/leases/dnsmasq.leases').read_text()
        line = next((line for line in value.splitlines()
                     if re.search(r'02:42:ac:1c:00:96\s+172\.28\.0\.150\s', line)), None)
        assert line, 'Lease DHCP ausente'
        assert int(line.split()[0]) > time.time(), 'Lease DHCP vencido'
        command('ping', '-c', '1', '-W', '2', '172.28.0.150')
        return line + '\nConcessão vigente; cliente .150 alcançável por ICMP.'
    lines += [f'DNS direto (servidor 172.28.0.53): {direct}', f'PTR: {reverse}',
              'CNAME: ' + alias.replace('\n', ' -> '),
              'DHCP: concessão real registrada pelo dnsmasq:', eventually(lease),
              'Rede: 172.28.0.0/24 | gateway: 172.28.0.1',
              'DHCP: .150-.199 | IPAM dinâmico Docker: .224/27',
              'Catálogo/Pedidos: IP estático Docker; somente dhcp-cliente solicita DHCP.']
    return '\n'.join(lines)


def services():
    lines = []
    for name in ['catalogo', 'pedidos']:
        url = f'http://{name}.vinheria.local:8080/health'
        body = eventually(lambda: parsed(url))
        assert body['servico'] == name and body['status'] == 'ok'
        lines.append(f'GET {url} -> 200 / status=ok')
    body = eventually(lambda: parsed('http://pedidos.vinheria.local:8080/pedidos'))
    assert body['catalogo']['url'] == 'https://catalogo.vinheria.local:8443'
    assert body['catalogo']['resolvido_por_dns'] == '172.28.0.10'
    assert body['catalogo']['vinhos_disponiveis'] == 4 and body['total'] == 2
    lines += ['GET http://pedidos.vinheria.local:8080/pedidos -> 200',
              'Pedidos -> Catálogo: REST + JWT + HTTPS, certificado validado.',
              json.dumps(body['catalogo'], indent=2, ensure_ascii=False),
              f"Pedidos retornados: {body['total']}"]
    return '\n'.join(lines)


def auth():
    base = 'https://catalogo.vinheria.local:8443'
    lines = []
    for path in ['/vinhos', '/vinhos/1']:
        code, _, _ = request(base + path)
        assert code == 401, f'{path} sem token: {code}'
        lines.append(f'GET {path} sem token -> 401 [PASSOU]')
    code, _, _ = request(base + '/vinhos', headers={'Authorization': 'Bearer invalido'})
    assert code == 401
    lines.append('GET /vinhos com token inválido -> 401 [PASSOU]')
    code, _, _ = request(base + '/auth/login', data={'clientId': ENV['JWT_CLIENT_ID'], 'password': 'invalida'})
    assert code == 401
    lines.append('POST /auth/login com senha incorreta -> 401 [PASSOU]')
    login = parsed(base + '/auth/login', data={'clientId': ENV['JWT_CLIENT_ID'], 'password': ENV['JWT_CLIENT_PASSWORD']})
    token = login['access_token']
    SENSITIVE.append(token)
    body = parsed(base + '/vinhos', headers={'Authorization': 'Bearer ' + token})
    assert body['total'] == 4
    wine = parsed(base + '/vinhos/1', headers={'Authorization': 'Bearer ' + token})
    assert wine['id'] == 1
    lines += ['POST /auth/login com credenciais válidas -> 200 [PASSOU]',
              'GET /vinhos com JWT válido -> 200 / 4 vinhos [PASSOU]',
              'GET /vinhos/1 com JWT válido -> 200 [PASSOU]',
              'TLS: confiança explícita no certificado; sem bypass de validação.',
              'Valores de senha e token não são gravados nas evidências.']
    return '\n'.join(lines)


def pipeline():
    commit = command('git', 'ls-remote', 'git://repositorio/vinheria.git', 'refs/heads/main').split()[0]
    crumb = parsed(JENKINS + '/crumbIssuer/api/json', jenkins=True)
    code, _, headers = request(JENKINS + '/job/vinheria-pipeline/build', data=b'',
                              headers={crumb['crumbRequestField']: crumb['crumb']}, jenkins=True)
    assert code == 201, f'Disparo do Jenkins retornou {code}'
    location = headers.get('Location') or headers.get('location')
    assert location
    queue_path = urllib.parse.urlsplit(location).path
    def queued():
        value = parsed(JENKINS + queue_path + 'api/json', jenkins=True)
        assert not value.get('cancelled'), 'Build cancelado'
        # A fila expõe "executable": null durante o quiet period (~5 s); testar a
        # presença da chave estourava TypeError fora do eventually.
        assert value.get('executable'), 'Aguardando executor'
        return value['executable']['number']
    number = eventually(queued, 180)
    build_url = JENKINS + f'/job/vinheria-pipeline/{number}/'
    def finished():
        value = parsed(build_url + 'api/json', jenkins=True)
        assert not value['building'], 'Build em andamento'
        return value
    build = eventually(finished, 900)
    code, console, _ = request(build_url + 'consoleText', jenkins=True)
    assert code == 200
    assert build['result'] == 'SUCCESS', f"Build #{number}: {build['result']}; consultar o console no Jenkins"
    assert build['artifacts'], 'Jenkins não arquivou artefatos'
    lines = [f'Git interno: git://repositorio/vinheria.git', f'Commit main: {commit}',
             f'Jenkins vinheria-pipeline #{number}: SUCCESS',
             'Build: dotnet publish Catálogo + Pedidos / Release',
             f"Artefatos arquivados no Jenkins: {len(build['artifacts'])}"]
    for service, assembly in [('catalogo', 'Catalogo.Api.dll'), ('pedidos', 'Pedidos.Api.dll')]:
        folder = Path('/publicacao') / service
        info = dict(line.split('=', 1) for line in (folder / 'BUILD_INFO.txt').read_text().splitlines())
        assert info['build'] == str(number) and info['commit'] == commit[:len(info['commit'])]
        artifact = folder / assembly
        assert artifact.stat().st_size > 0
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        archived = next(a for a in build['artifacts'] if a['relativePath'] == f'out/{service}/{assembly}')
        code, payload, _ = request(build_url + 'artifact/' + archived['relativePath'], jenkins=True)
        assert code == 200 and hashlib.sha256(payload).hexdigest() == digest
        lines += [f'publicacao/{service}/{assembly}: {artifact.stat().st_size} bytes',
                  f"build={info['build']} commit={info['commit']} data={info['data_hora']}",
                  f'SHA256 publicado = arquivado: {digest}']
    return '\n'.join(lines)


def traffic():
    http_pcap = OUT / 'http_demo.pcap'
    tls_pcap = OUT / 'https_tls.pcap'
    def capture(path, port, action):
        proc = subprocess.Popen(['tcpdump', '--immediate-mode', '-i', 'eth0', '-U', '-w', str(path),
                                 'host', '172.28.0.10', 'and', 'tcp', 'port', str(port)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        diagnostic = b''
        try:
            # Aguarda a confirmação real do capturador; -U sozinho não elimina
            # o buffer do kernel, que podia perder os últimos pacotes ao encerrar.
            deadline = time.monotonic() + 10
            while b'listening on eth0' not in diagnostic:
                assert proc.poll() is None, 'tcpdump encerrou antes de iniciar'
                remaining = deadline - time.monotonic()
                assert remaining > 0, 'tcpdump não confirmou início da captura'
                ready, _, _ = select.select([proc.stderr], [], [], remaining)
                if ready:
                    diagnostic += os.read(proc.stderr.fileno(), 4096)
            action()
            time.sleep(0.5)
        finally:
            proc.send_signal(signal.SIGINT)
            _, tail = proc.communicate(timeout=10)
            diagnostic += tail
        assert proc.returncode == 0, 'tcpdump falhou: ' + clean(diagnostic.decode(errors='replace'))
    def http_demo():
        code, _, _ = request('http://catalogo.vinheria.local:8080/vinhos',
                              headers={'Authorization': 'Bearer DEMONSTRACAO_SEM_VALOR'})
        assert code == 401, f'HTTP com token sintético deveria retornar 401, recebido {code}'
    def tls_demo():
        login = parsed('https://catalogo.vinheria.local:8443/auth/login',
                       data={'clientId': ENV['JWT_CLIENT_ID'], 'password': ENV['JWT_CLIENT_PASSWORD']})
        token = login['access_token']
        SENSITIVE.append(token)
        parsed('https://catalogo.vinheria.local:8443/vinhos', headers={'Authorization': 'Bearer ' + token})
    capture(http_pcap, 8080, http_demo)
    capture(tls_pcap, 8443, tls_demo)
    visible = command('tshark', '-r', str(http_pcap), '-d', 'tcp.port==8080,http',
                      '-Y', 'http.request', '-T', 'fields', '-e', 'http.request.method',
                      '-e', 'http.request.uri', '-e', 'http.authorization')
    assert 'DEMONSTRACAO_SEM_VALOR' in visible, 'Requisição HTTP ausente/incompleta no PCAP'
    encrypted = command('tshark', '-r', str(tls_pcap), '-d', 'tcp.port==8443,tls',
                        '-Y', 'tls.record.content_type == 23 || tls.record.opaque_type == 23', '-T', 'fields',
                        '-e', 'frame.number', '-e', '_ws.col.Protocol', '-e', '_ws.col.Info')
    assert encrypted, 'TLS Application Data ausente'
    plain = command('tshark', '-r', str(tls_pcap), '-Y', 'http.request', '-T', 'fields', '-e', 'http.request.uri')
    assert not plain, 'HTTP legível na captura TLS'
    for path in [http_pcap, tls_pcap]:
        payload = path.read_bytes()
        assert all(value.encode() not in payload for value in SENSITIVE), 'Dado sensível encontrado na captura'
    return '\n'.join(['Análise com TShark (dissector do Wireshark); PCAPs anexados.',
                      'HTTP /8080: cabeçalho sintético visível (não é token real):', visible,
                      'HTTPS /8443: login e consulta reais, com certificado validado.',
                      'Trecho da análise TLS:', *encrypted.splitlines()[:5],
                      'Filtro http.request no PCAP TLS: 0 requisições legíveis.',
                      'Varredura dos PCAPs: nenhuma senha/token real em texto claro.',
                      'JWT assina; TLS cifra. IPs, portas e volume permanecem observáveis.'])


STEPS = [
    ('01_rede_dns_dhcp', '1. Infraestrutura, DNS e DHCP', infra),
    ('02_servicos_rest', '2. Dois microsserviços e comunicação por nome', services),
    ('03_autenticacao', '3. Autenticação: sem token 401 / com token 200', auth),
    ('04_jenkins_deploy', '4. Git, Jenkins, build e publicação', pipeline),
    ('05_http_tls', '5. Segurança do transporte: HTTP versus TLS', traffic),
]


def render(key, title, status, text):
    # Imagens são capturas de relatórios de execução, não imitações da UI do Jenkins/Wireshark.
    page = f'''<!doctype html><meta charset="utf-8"><style>
    *{{box-sizing:border-box}}body{{margin:0;background:#111827;color:#e5e7eb;font:21px 'Noto Sans',sans-serif}}
    main{{padding:48px 64px}}header{{color:#c5a3ff;font-size:18px;letter-spacing:2px}}
    h1{{font-size:32px;margin:16px 0}}.status{{color:{'#6ee7b7' if status == 'PASSOU' else '#fca5a5'};font-size:24px}}
    pre{{white-space:pre-wrap;overflow-wrap:anywhere;font:19px/1.6 monospace;background:#1f2937;padding:24px;border-radius:12px}}
    footer{{position:fixed;bottom:25px;left:64px;font-size:16px;color:#9ca3af}}</style>
    <main><header>VINHERIA AGNELLO · INTEGRAÇÃO</header><h1>{html.escape(title)}</h1>
    <div class="status">{status} · Execução {RUN}</div><pre>{html.escape(text)}</pre></main>
    <footer>Captura de relatório automatizado · 1600 × 900 · saída real sanitizada · horário UTC</footer>'''
    with tempfile.NamedTemporaryFile(mode='w', suffix='.html', encoding='utf-8') as temporary:
        temporary.write(page)
        temporary.flush()
        proc = subprocess.run(['chromium', '--headless', '--no-sandbox', '--disable-dev-shm-usage',
                               '--hide-scrollbars', '--window-size=1600,900',
                               '--screenshot=' + str(CAP / (key + '.png')), Path(temporary.name).as_uri()],
                              capture_output=True, timeout=60)
    assert proc.returncode == 0 and (CAP / (key + '.png')).exists(), 'Falha na captura Chromium'


def recorded_proof(filename):
    """Aceita apenas comprovantes ligados a uma execução aprovada preservada."""
    try:
        proof = json.loads((ROOT / filename).read_text(encoding='utf-8-sig'))
        run = proof['execucao_utc']
        if not re.fullmatch(r'\d{8}T\d{6}Z', run) or proof['resultado'] != 'PASSOU':
            return None
        saved = json.loads((ROOT / 'execucoes' / run / 'resultado.json').read_text(encoding='utf-8-sig'))
        if saved['execucao_utc'] != run or saved['resultado'] != 'PASSOU':
            return None
        if {test['id'] for test in saved['testes']} != {step[0] for step in STEPS}:
            return None
        if any(test['status'] != 'PASSOU' for test in saved['testes']):
            return None
        collected = dt.datetime.strptime(run, '%Y%m%dT%H%M%SZ').replace(tzinfo=dt.timezone.utc)
        if filename == 'reinicio-validado.json':
            before = dt.datetime.fromisoformat(proof['boot_anterior_utc'])
            after = dt.datetime.fromisoformat(proof['boot_atual_utc'])
            if not before < after <= collected:
                return None
            if not (ROOT / 'execucoes' / run / 'capturas' / '06_reinicio_windows.png').is_file():
                return None
        elif filename == 'subida-limpa-validada.json':
            if proof['volumes_apos_remocao'] != [] or dt.datetime.fromisoformat(proof['inicio_utc']) > collected:
                return None
        else:
            return None
        return proof
    except (OSError, ValueError, KeyError, TypeError):
        return None


for key, title, test in STEPS:
    try:
        detail = clean(test())
        status = 'PASSOU'
    except Exception as exc:
        detail = clean(f'{type(exc).__name__}: {exc}')
        status = 'FALHOU'
    try:
        render(key, title, status, detail)
    except Exception as exc:
        status = 'FALHOU'
        detail += '\nCaptura: ' + clean(exc)
    RESULTS.append({'id': key, 'requisito': title, 'status': status, 'detalhes': detail,
                    'captura': f'execucoes/{RUN}/capturas/{key}.png'})
    print(f'{key}: {status}', flush=True)

reboot = recorded_proof('reinicio-validado.json')
cold = recorded_proof('subida-limpa-validada.json')
reboot_status = (f"COMPROVADO NO HISTORICO - execucao {reboot['execucao_utc']}; nao verificado nesta execucao"
                 if reboot else 'PENDENTE - não comprovado por testes em containers')
report = {'execucao_utc': RUN, 'resultado': 'PASSOU' if all(r['status'] == 'PASSOU' for r in RESULTS) else 'FALHOU',
          'reinicio_fisico_windows': reboot_status, 'testes': RESULTS}
(OUT / 'resultado.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
shutil.copy2(OUT / 'resultado.json', ROOT / 'resultado-atual.json')
matrix = ['# Matriz de evidências — Integração', '', f'Execução UTC: `{RUN}`. Resultado: **{report["resultado"]}**.', '',
          'Os cinco itens abaixo agrupam os requisitos dos três blocos do enunciado. As imagens são capturas de relatórios automáticos de testes reais, não telas da interface do Jenkins/Wireshark.', '',
          '| Requisito do enunciado | Print que prova | Arquivo da captura | Resultado |',
          '|---|---|---|---|']
proofs = [
    'DNS A/PTR/CNAME e lease DHCP .150 registrado para o cliente',
    'Dois health checks 200; Pedidos retorna 200 e identifica URL HTTPS e IP do Catálogo',
    'Sem JWT: 401; JWT inválido: 401; login e JWT válido: 200',
    'Commit Git, build SUCCESS, duas DLLs publicadas e SHA256 igual ao artefato Jenkins',
    'HTTP legível com cabeçalho fictício; HTTPS com TLS Application Data e sem HTTP legível',
]
for row, proof in zip(RESULTS, proofs):
    matrix.append(f'| {row["requisito"]} | {proof} | [{row["id"]}.png]({row["captura"]}) | {row["status"]} |')
matrix += ['', '## Validação de inicialização e reinício', '']
if reboot:
    previous = reboot['execucao_utc']
    matrix += [f'**Reinício físico do Windows: COMPROVADO NO HISTÓRICO.** Execução `{previous}`. '
               f'[Captura 06](execucoes/{previous}/capturas/06_reinicio_windows.png) e [registro](reinicio-validado.json). '
               'A execução atual dos containers não comprova um novo boot.', '']
else:
    matrix += ['**Reinício físico do Windows: PENDENTE.** Recriar containers/volumes e reiniciar o Docker não comprova reinício da máquina. Consulte o [roteiro](../../integracao/README.md).', '']
if cold:
    matrix += [f"**Subida do zero: PASSOU.** Comprovada na execução `{cold['execucao_utc']}`, com volumes vazios e cinco grupos aprovados: "
               '[registro](subida-limpa-validada.json).', '']
matrix += ['Formatos mantidos: matriz Markdown, capturas PNG, PCAPs para análise no Wireshark e JSONs usados pela validação automática.']
(ROOT / 'MATRIZ_EVIDENCIAS.md').write_text('\n'.join(matrix) + '\n')
print(f'Resultado: {report["resultado"]}. Evidências: execucoes/{RUN}', flush=True)
sys.exit(0 if report['resultado'] == 'PASSOU' else 1)
