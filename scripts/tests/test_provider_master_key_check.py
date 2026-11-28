import base64
import importlib.util
import os
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('provider_key_check', Path(__file__).resolve().parents[1] / 'check_provider_master_key.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_key_preflight_checks_content_owner_mode_and_links(tmp_path):
    key=tmp_path/'key'; key.write_bytes(base64.urlsafe_b64encode(b'x'*32)); key.chmod(0o600)
    before=key.read_bytes()
    module.check(str(key),os.getuid())
    assert key.read_bytes()==before
    with pytest.raises(ValueError,match='expected owner'):
        module.check(str(key),os.getuid()+100000)
    key.chmod(0o644)
    with pytest.raises(ValueError,match='mode'):
        module.check(str(key),os.getuid())
    key.chmod(0o600)
    link=tmp_path/'hardlink'; os.link(key,link)
    with pytest.raises(ValueError,match='one link'):
        module.check(str(key),os.getuid())
    link.unlink()
    link.symlink_to(key)
    with pytest.raises(ValueError,match='symlinks'):
        module.check(str(link),os.getuid())
    key.write_bytes(b'not-a-valid-key')
    with pytest.raises(ValueError,match='valid Fernet'):
        module.check(str(key),os.getuid())


def test_compose_overlay_exposes_key_only_to_api_and_chat_worker():
    import yaml
    root=Path(__file__).resolve().parents[2]
    config=yaml.safe_load((root/'compose.model-registry.yml').read_text())
    assert set(config['services']) == {'api', 'chat-model-worker'}
    for service in config['services'].values():
        assert service['environment']['AGENTIC_COMPANY_PROVIDER_MASTER_KEY_FILE'] == '/run/secrets/provider_master_key'
        assert len(service['volumes']) == 1
        mount = service['volumes'][0]
        assert mount['type'] == 'bind' and mount['read_only'] is True
        assert mount['bind']['create_host_path'] is False
        assert mount['target'] == '/run/secrets/provider_master_key'
        assert 'AGENTIC_COMPANY_PROVIDER_MASTER_KEY_PATH:?' in mount['source']
