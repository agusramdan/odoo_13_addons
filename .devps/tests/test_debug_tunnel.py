import importlib.util
from pathlib import Path
import socket
import subprocess
import sys
import threading
import unittest
from unittest import mock


SPEC = importlib.util.spec_from_file_location('debug_tunnel',
    Path(__file__).resolve().parents[1] / 'src' / 'debug_tunnel.py')
tunnel = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tunnel)
WORKSPACE_SPEC = importlib.util.spec_from_file_location('debug_workspace',
    Path(__file__).resolve().parents[1] / 'src' / 'workspace.py')
workspace = importlib.util.module_from_spec(WORKSPACE_SPEC)
WORKSPACE_SPEC.loader.exec_module(workspace)


class DebugTunnelTest(unittest.TestCase):
    def test_bidirectional_stream_forwards_bytes_and_closes(self):
        client, server = socket.socketpair()
        process = subprocess.Popen(['cat'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        thread = threading.Thread(target=tunnel.relay_connection, args=(server, process), kwargs={'idle_timeout': 5})
        thread.start()
        client.settimeout(5)
        client.sendall(b'synthetic debug bytes')
        self.assertEqual(client.recv(1024), b'synthetic debug bytes')
        client.close()
        thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertIsNotNone(process.poll())

    def test_refuses_untrusted_invalid_or_nonlocal_target_before_binding(self):
        calls = []
        def verify():
            calls.append(True)
            return ['a' * 64, 'b' * 64]
        self.assertEqual(tunnel.serve_tunnel(None, verify, 5678, 5678, authorized=False)['status'], 'BLOCKED')
        self.assertEqual(tunnel.serve_tunnel(None, verify, 80, 9999, authorized=True)['status'], 'BLOCKED')
        self.assertFalse(calls)

    def test_regular_odoo_port_is_supported_by_container_relay(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(workspace.subprocess, 'Popen') as popen:
            adapter.open_debug_stream('a' * 64, 8069)
        self.assertEqual(popen.call_args.args[0][-1], '8069')

    def test_container_side_relay_handles_half_close(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(workspace.subprocess, 'Popen') as popen:
            adapter.open_debug_stream('a' * 64, 5678)
        command = popen.call_args.args[0]
        self.assertEqual(command[-1], '5678')
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(('127.0.0.1', 0))
            listener.listen(1)
            def echo():
                connection, _ = listener.accept()
                with connection:
                    data = bytearray()
                    while True:
                        chunk = connection.recv(1024)
                        if not chunk:
                            break
                        data.extend(chunk)
                    connection.sendall(bytes(data).upper())
            thread = threading.Thread(target=echo)
            thread.start()
            result = subprocess.run([sys.executable, '-c', command[-2], str(listener.getsockname()[1])],
                                    input=b'synthetic', stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
            thread.join(5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b'SYNTHETIC')
        self.assertFalse(thread.is_alive())

    def test_tunnel_supports_multiple_clients_and_stops(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        ready, stop = threading.Event(), threading.Event()
        adapter = mock.Mock()
        adapter.open_debug_stream.side_effect = lambda *_: subprocess.Popen(
            ['cat'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        result = []
        thread = threading.Thread(target=lambda: result.append(tunnel.serve_tunnel(
            adapter, lambda: ['a' * 64, 'b' * 64], 8070, port, authorized=True,
            stop_event=stop, on_listening=ready.set)))
        thread.start()
        self.assertTrue(ready.wait(5))
        with socket.create_connection(('127.0.0.1', port), timeout=5) as first, \
             socket.create_connection(('127.0.0.1', port), timeout=5) as second:
            first.sendall(b'one')
            second.sendall(b'two')
            self.assertEqual(first.recv(3), b'one')
            self.assertEqual(second.recv(3), b'two')
        stop.set()
        thread.join(8)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result[0]['status'], 'PARTIAL')


if __name__ == '__main__':
    unittest.main()
