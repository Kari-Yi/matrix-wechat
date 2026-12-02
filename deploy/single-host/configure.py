"""Configure one Linux bridge host against an existing Matrix homeserver."""
import argparse
import ipaddress
import secrets
from pathlib import Path
from urllib.parse import urlparse
import yaml


def configure(base, server_name, homeserver_url, appservice_url, owner):
    for value in (homeserver_url, appservice_url):
        url = urlparse(value)
        if url.scheme not in ('http', 'https') or not url.hostname:
            raise ValueError('Expected an absolute HTTP(S) URL')
        if url.hostname in ('localhost', '127.0.0.1', '::1'):
            raise ValueError('Use an address reachable from the other host, not localhost')
    if not owner.startswith('@') or ':' not in owner:
        raise ValueError('Owner must be a full Matrix user ID')
    base = Path(base)
    bind_host = urlparse(appservice_url).hostname
    try:
        bind_ip = ipaddress.ip_address(bind_host)
    except ValueError as exc:
        raise ValueError('Appservice URL must use the bridge host LAN IP') from exc
    if bind_ip.is_loopback or bind_ip.is_unspecified:
        raise ValueError('Appservice URL must use a non-loopback, explicit bind IP')
    env_file = base / '.env'
    expected_env = f'APPSERVICE_BIND_IP={bind_ip}\n'
    if env_file.exists() and env_file.read_text(encoding='utf-8') != expected_env:
        raise ValueError('Existing .env uses a different appservice bind IP')
    env_file.write_text(expected_env, encoding='utf-8')
    env_file.chmod(0o600)
    bridge_dir = base / 'data/bridge'
    bridge_dir.mkdir(parents=True, exist_ok=True)
    bridge_file = bridge_dir / 'config.yaml'
    if bridge_file.exists():
        bridge = yaml.safe_load(bridge_file.read_text(encoding='utf-8-sig'))
        if (bridge['homeserver']['domain'] != server_name or
            bridge['homeserver']['address'] != homeserver_url or
            bridge['appservice']['address'] != appservice_url or
            bridge['bridge']['permissions'].get(owner) != 'admin'):
            raise ValueError('Parameters differ from existing config; edit config and registration deliberately')
    else:
        bridge = {
            'homeserver': {'address': homeserver_url, 'domain': server_name},
            'appservice': {'address': appservice_url,
                'hostname': '0.0.0.0', 'port': 17778, 'id': 'wechat',
                'database': {'type': 'sqlite3-fk-wal', 'uri': '/data/wechat.db'},
                'bot': {'username': 'wechatbot', 'displayname': 'WeChat bridge bot'}},
            'bridge': {'hs_proxy': '', 'listen_address': '0.0.0.0:20002',
                'listen_secret': secrets.token_hex(32),
                'double_puppet_server_map': {server_name: homeserver_url},
                'migrate_existing_to_encryption': True,
                'encryption': {'allow': True, 'default': True,
                    'appservice': False, 'require': False},
                'permissions': {owner: 'admin'}},
            'logging': {'min_level': 'info', 'writers': [{'type': 'stdout', 'format': 'json'}]}}
        bridge_file.write_text(yaml.safe_dump(bridge), encoding='utf-8')
    agent_file = base / 'agent-config.yaml'
    if agent_file.exists():
        agent = yaml.safe_load(agent_file.read_text(encoding='utf-8-sig'))
        if agent['bridge']['secret'] != bridge['bridge']['listen_secret'] or agent['bridge']['addr'] != 'ws://matrix-wechat:20002':
            raise ValueError('Existing agent config does not match local bridge')
    else:
        agent = {'bridge': {'addr': 'ws://matrix-wechat:20002',
            'secret': bridge['bridge']['listen_secret'], 'ping_interval': 30},
            'workdir': './agent-data', 'log': {'level': 'info', 'file': './agent-data/agent.log'}}
        agent_file.write_text(yaml.safe_dump(agent), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('server-name', 'homeserver-url', 'appservice-url', 'owner'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    configure(Path(__file__).resolve().parent, args.server_name,
              args.homeserver_url, args.appservice_url, args.owner)
