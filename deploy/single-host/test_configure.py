import tempfile
import unittest
import importlib.util
from pathlib import Path
import yaml
from configure import configure

_migration_spec = importlib.util.spec_from_file_location(
    'enable_encryption', Path(__file__).with_name('enable-encryption.py'))
_migration = importlib.util.module_from_spec(_migration_spec)
_migration_spec.loader.exec_module(_migration)
enable_encryption = _migration.enable_encryption

class ConfigurationTests(unittest.TestCase):
    def test_repeated_setup_keeps_credentials_and_rejects_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = (tmp, 'example.org', 'https://matrix.example.org', 'http://192.0.2.10:17778', '@owner:example.org')
            configure(*args)
            paths = [Path(tmp)/'data/bridge/config.yaml', Path(tmp)/'agent-config.yaml']
            before = [p.read_bytes() for p in paths]
            configure(*args)
            self.assertEqual(before, [p.read_bytes() for p in paths])
            bridge, agent = [yaml.safe_load(p.read_text()) for p in paths]
            self.assertEqual(bridge['bridge']['listen_secret'], agent['bridge']['secret'])
            self.assertEqual(agent['bridge']['addr'], 'ws://matrix-wechat:20002')
            self.assertEqual(bridge['bridge']['permissions'], {'@owner:example.org':'admin'})
            self.assertIs(bridge['bridge']['migrate_existing_to_encryption'], True)
            self.assertEqual(bridge['bridge']['encryption'], {
                'allow': True, 'default': True,
                'appservice': False, 'require': False,
            })
            self.assertEqual((Path(tmp)/'.env').read_text(), 'APPSERVICE_BIND_IP=192.0.2.10\n')
            self.assertFalse((Path(tmp)/'data/synapse').exists())
            with self.assertRaises(ValueError):
                configure(tmp, 'different.org', *args[2:])
            self.assertEqual(before, [p.read_bytes() for p in paths])
    def test_stack_does_not_deploy_homeserver_or_publish_hook(self):
        stack = yaml.safe_load(Path(__file__).with_name('compose.yaml').read_text())
        self.assertEqual(set(stack['services']), {'matrix-wechat', 'agent', 'recovery'})
        self.assertNotIn('20002', str(stack['services']['matrix-wechat'].get('ports', [])))
        self.assertEqual(stack['services']['agent']['platform'], 'linux/amd64')
        self.assertNotIn('ports', stack['services']['agent'])
        self.assertIn('APPSERVICE_BIND_IP', stack['services']['matrix-wechat']['ports'][0])
        self.assertIn('./.wcf-disclaimer-accepted:/wcf-license-accepted:ro',
                      stack['services']['agent']['volumes'])
        self.assertIn('./assets:/opt/assets:ro', stack['services']['agent']['volumes'])
        self.assertEqual(stack['services']['agent']['environment']['AGENT_RUNTIME'],
                         '${AGENT_RUNTIME:-native}')
        recovery = stack['services']['recovery']
        self.assertEqual(recovery['profiles'], ['recovery'])
        self.assertEqual(recovery['restart'], 'no')
        self.assertTrue(all(p.startswith('127.0.0.1:') for p in recovery['ports']))
        self.assertEqual(stack['services']['agent']['volumes'][1],
                         'x11tmp:/tmp/.X11-unix')
        self.assertIn('x11tmp:/tmp/.X11-unix', recovery['volumes'])

    def test_entrypoint_installs_wechat_silently(self):
        entrypoint = Path(__file__).with_name('entrypoint.sh').read_text()
        self.assertIn('WeChatSetup-3.9.12.51.exe /S', entrypoint)
        self.assertIn('.wechat-3.9.12.51-installed', entrypoint)
        self.assertLess(entrypoint.index('wine ./injector.exe'),
                        entrypoint.index('/opt/agent-venv/bin/python /opt/agent/agent.py'))
        self.assertIn('WCF_HOST=127.0.0.1', entrypoint)
        self.assertIn('WCF injector ready', entrypoint)
        self.assertIn('AGENT_RUNTIME:-native', entrypoint)
        self.assertIn('Windows Python fallback', entrypoint)
        self.assertIn('DISCLAIMER.md', entrypoint)
        self.assertIn('/wcf-license-accepted', entrypoint)
        self.assertNotIn('Install WeChat via VNC', entrypoint)

    def test_agent_image_builds_native_wine_injector(self):
        dockerfile = Path(__file__).with_name('Dockerfile.agent').read_text()
        self.assertIn('GOOS=windows GOARCH=amd64', dockerfile)
        self.assertIn('COPY --from=injector-build /injector.exe', dockerfile)
        self.assertIn('wine64', dockerfile)
        self.assertIn('wine32:i386', dockerfile)
        self.assertIn('python3 -m venv /opt/agent-venv', dockerfile)
        self.assertIn('requirements-native.txt', dockerfile)
        self.assertIn('--no-deps wcferry==39.5.2', dockerfile)
        self.assertIn('xdotool', dockerfile)
        self.assertIn('patch_wcferry.py /opt/agent-venv', dockerfile)
        self.assertNotIn('COPY deploy/single-host/assets', dockerfile)
        self.assertNotIn('novnc', dockerfile)

    def test_recovery_console_is_isolated_from_agent_image(self):
        recovery = Path(__file__).with_name('Dockerfile.recovery').read_text()
        entrypoint = Path(__file__).with_name('recovery-entrypoint.sh').read_text()
        self.assertIn('x11vnc novnc websockify', recovery)
        self.assertIn('/tmp/.X11-unix/X99', entrypoint)
        self.assertIn('-noshm', entrypoint)
        self.assertIn('localhost:5900', entrypoint)

    def test_setup_requires_explicit_sdk_disclaimer_acknowledgement(self):
        setup = Path(__file__).with_name('setup.sh').read_text()
        self.assertIn('Type I ACCEPT', setup)
        self.assertIn("acceptance\" == 'I ACCEPT'", setup)
        self.assertIn('.wcf-disclaimer-accepted', setup)
        self.assertIn('chmod 644 .wcf-disclaimer-accepted', setup)

    def test_localhost_callback_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                configure(tmp, 'example.org', 'https://matrix.example.org', 'http://localhost:17778', '@a:example.org')

    def test_dns_callback_rejected_because_it_cannot_be_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                configure(tmp, 'example.org', 'https://matrix.example.org', 'https://bridge.example.org', '@a:example.org')

    def test_existing_config_encryption_migration_is_atomic_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'config.yaml'
            original = b'bridge:\n  listen_secret: keep-me\n'
            path.write_bytes(original)

            backup = enable_encryption(path)

            self.assertEqual(backup.read_bytes(), original)
            self.assertEqual(path.stat().st_uid, backup.stat().st_uid)
            self.assertEqual(path.stat().st_gid, backup.stat().st_gid)
            migrated = yaml.safe_load(path.read_text())
            self.assertEqual(migrated['bridge']['listen_secret'], 'keep-me')
            self.assertIs(migrated['bridge']['migrate_existing_to_encryption'], True)
            self.assertEqual(migrated['bridge']['encryption'], {
                'allow': True, 'default': True,
                'appservice': False, 'require': False,
            })
            self.assertIsNone(enable_encryption(path))

    def test_encryption_migration_reuses_original_rollback_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'config.yaml'
            backup = Path(tmp) / 'config.yaml.before-e2ee'
            backup.write_bytes(b'original rollback\n')
            path.write_text(
                'bridge:\n'
                '  encryption:\n'
                '    allow: true\n'
                '    default: true\n'
                '    appservice: false\n'
                '    require: false\n')

            returned_backup = enable_encryption(path)
            self.assertIsNotNone(returned_backup)
            self.assertTrue(returned_backup.samefile(backup))
            self.assertEqual(backup.read_bytes(), b'original rollback\n')
            migrated = yaml.safe_load(path.read_text())
            self.assertIs(migrated['bridge']['migrate_existing_to_encryption'], True)

if __name__ == '__main__':
    unittest.main()
