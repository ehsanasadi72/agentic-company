"""MCP discovery is explicit, scoped and separate from tool execution."""
import json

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
    assert client.post(discovery, headers=owner, json={'expected_version':1}).status_code == 409
    assert client.patch(path+'/'+server['id'], headers=owner, json={'expected_version':2,'enabled':False}).is_success
    assert client.post(discovery, headers=owner, json={'expected_version':3}).status_code == 409
    assert client.get(path.replace(wid, other), headers=owner).json() == []
