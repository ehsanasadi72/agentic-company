"""MCP discovery is explicit, scoped and separate from tool execution."""
import json
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from agentic_company.mcp_registry import PROTOCOL
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_mcp_catalog_requires_operator_approval_and_workspace_admin(monkeypatch, secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, 'Other workspace')
    grant(client, token, wid, 'observer', 'viewer')
    owner = {'Authorization':'Bearer '+token()}
    viewer = {'Authorization':'Bearer '+token('observer')}
    endpoint = 'https://tools.example.com/mcp'
    monkeypatch.setenv('AGENTIC_COMPANY_APPROVED_MCP_URLS', json.dumps([endpoint]))
    path = f'/api/workspaces/{wid}/mcp-servers'
    requests = []

    def send(host, target, method, body, headers, timeout, limit, types, *, metadata):
        assert host == 'tools.example.com' and target == '/mcp' and method == 'POST'
        assert 'Authorization' not in headers
        payload = json.loads(body)
        requests.append(payload['method'])
        if payload['method'] == 'notifications/initialized':
            assert 'id' not in payload
            metadata['status'] = 202
            return b'', ''
        result = {'protocolVersion':PROTOCOL,'capabilities':{'tools':{}}} if payload['method']=='initialize' else {
            'tools':[{'name':'document_search','description':'Read approved documents','inputSchema':{'type':'object'}}]}
        return json.dumps({'jsonrpc':'2.0','id':payload['id'],'result':result}).encode(), 'application/json'

    monkeypatch.setattr('agentic_company.mcp_registry._request_https', send)
    assert client.get(path, headers=viewer).status_code == 403
    assert client.post(path, headers=owner, json={'name':'Unsafe','endpoint':'https://outside.example/mcp'}).status_code == 422
    registered = client.post(path, headers=owner, json={'name':'Docs','endpoint':endpoint})
    assert registered.status_code == 201, registered.text
    server = registered.json()
    assert server['catalog_sha256'] is None and not requests
    discovery = path+'/'+server['id']+'/discover'
    assert client.post(discovery.replace(wid, other), headers=owner, json={'expected_version':1}).status_code == 404
    assert client.post(discovery, headers=viewer, json={'expected_version':1}).status_code == 403
    result = client.post(discovery, headers=owner, json={'expected_version':1})
    assert result.is_success, result.text
    item = result.json()
    assert item['tools'][0]['name'] == 'document_search' and len(item['catalog_sha256']) == 64
    assert item['version'] == 2 and requests == ['initialize','notifications/initialized','tools/list']
    unchanged = client.post(discovery, headers=owner, json={'expected_version':2})
    assert unchanged.json() == item
    assert client.post(discovery, headers=owner, json={'expected_version':1}).status_code == 409
    assert client.patch(path+'/'+server['id'], headers=owner, json={'expected_version':2,'enabled':False}).is_success
    assert client.post(discovery, headers=owner, json={'expected_version':3}).status_code == 409
    assert client.get(path.replace(wid, other), headers=owner).json() == []


def test_stateless_catalog_exchange_and_failed_refresh_keep_saved_revision(monkeypatch, secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    headers = {'Authorization': 'Bearer ' + token()}
    endpoint = 'https://tools.example.invalid/mcp'
    monkeypatch.setenv('AGENTIC_COMPANY_APPROVED_MCP_URLS', json.dumps([endpoint]))
    state = {'session_required': False}
    seen = []

    class CatalogServer(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            if self.path != '/mcp':
                self.send_error(404)
                return
            request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            method = request['method']
            seen.append(method)
            if method != 'initialize' and self.headers.get('MCP-Protocol-Version') != '2025-11-25':
                self.send_error(400)
                return
            if method == 'notifications/initialized':
                self.send_response(202)
                self.end_headers()
                return
            if method == 'initialize':
                result = {'protocolVersion': '2025-11-25', 'capabilities': {'tools': {}},
                          'serverInfo': {'name': 'Example catalog', 'version': '1.0.0'}}
            elif method == 'tools/list':
                result = {'tools': [{'name': 'sample_digest', 'description': 'Read a sample digest',
                                     'inputSchema': {'type': 'object', 'properties': {}}}]}
            else:
                self.send_error(405)
                return
            response = json.dumps({'jsonrpc': '2.0', 'id': request['id'], 'result': result}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(response)))
            if state['session_required']:
                self.send_header('Mcp-Session-Id', 'sample-session')
            self.end_headers()
            self.wfile.write(response)

    with ThreadingHTTPServer(('127.0.0.1', 0), CatalogServer) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()

        def loopback(host, path, method, body, request_headers, timeout, limit, content_types, *, metadata):
            assert host == 'tools.example.invalid'
            assert 'application/json' in request_headers['Accept']
            connection = HTTPConnection('127.0.0.1', server.server_port, timeout=timeout)
            try:
                connection.request(method, path, body, headers=request_headers)
                response = connection.getresponse()
                metadata['status'] = response.status
                metadata['session_id'] = response.getheader('Mcp-Session-Id')
                mime = response.getheader('Content-Type', '')
                if content_types:
                    assert mime in content_types
                return response.read(limit), mime
            finally:
                connection.close()

        try:
            monkeypatch.setattr('agentic_company.mcp_registry._request_https', loopback)
            path = f'/api/workspaces/{wid}/mcp-servers'
            created = client.post(path, headers=headers, json={'name': 'Sample catalog', 'endpoint': endpoint})
            assert created.status_code == 201, created.text
            discover = f'{path}/{created.json()["id"]}/discover'
            result = client.post(discover, headers=headers, json={'expected_version': 1})
            assert result.status_code == 200, result.text
            saved = result.json()
            assert saved['tools'][0]['name'] == 'sample_digest'
            assert seen == ['initialize', 'notifications/initialized', 'tools/list']
            state['session_required'] = True
            rejected = client.post(discover, headers=headers, json={'expected_version': saved['version']})
            assert rejected.status_code == 502, rejected.text
            assert seen[-1] == 'initialize'
            assert client.get(path, headers=headers).json() == [saved]
        finally:
            server.shutdown()
            worker.join(timeout=5)
