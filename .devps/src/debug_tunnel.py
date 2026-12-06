"""One-client loopback bridge to a verified container; no listener on public interfaces."""

import os
import select
import socket
import threading
import time


def relay_connection(connection, process, *, idle_timeout=3600):
    """Relay bounded buffers between a client socket and a subprocess's pipes."""
    incoming, outgoing = bytearray(), bytearray()
    client_open, output_open, input_open = True, True, True
    deadline = time.monotonic() + idle_timeout
    try:
        connection.setblocking(False)
        os.set_blocking(process.stdin.fileno(), False)
        os.set_blocking(process.stdout.fileno(), False)
        while True:
            if not client_open and not incoming and input_open:
                process.stdin.close()
                input_open = False
            if not output_open and not outgoing:
                break
            read = ([connection] if client_open and len(incoming) < 65536 else [])
            read += ([process.stdout] if output_open and len(outgoing) < 65536 else [])
            write = ([process.stdin] if input_open and incoming else [])
            write += ([connection] if outgoing else [])
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not (read or write):
                break
            readable, writable, _ = select.select(read, write, [], min(remaining, 1))
            if readable or writable:
                deadline = time.monotonic() + idle_timeout
            if connection in readable:
                data = connection.recv(65536 - len(incoming))
                if data:
                    incoming.extend(data)
                else:
                    client_open = False
            if process.stdout in readable:
                data = os.read(process.stdout.fileno(), 65536 - len(outgoing))
                if data:
                    outgoing.extend(data)
                else:
                    output_open = False
            if input_open and process.stdin in writable:
                count = os.write(process.stdin.fileno(), incoming)
                del incoming[:count]
            if connection in writable:
                count = connection.send(outgoing)
                del outgoing[:count]
    except (OSError, ValueError):
        pass
    finally:
        connection.close()
        if input_open:
            try:
                process.stdin.close()
            except OSError:
                pass
        try:
            process.stdout.close()
        except OSError:
            pass
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except Exception:
                process.kill()
                process.wait()


def serve_tunnel(adapter, verifier, remote_port, local_port, *, authorized=False, stop_event=None, on_listening=None):
    if (authorized is not True or type(remote_port) is not int or remote_port not in (5678, 8069, 8070)
            or type(local_port) is not int or not 1024 <= local_port <= 65535):
        return {'status': 'BLOCKED', 'reason': 'Explicit authorization and valid loopback ports are required.'}
    started = False
    clients, workers = set(), []
    lock = threading.Lock()

    def relay(connection, process):
        try:
            relay_connection(connection, process)
        finally:
            with lock:
                clients.discard(connection)

    try:
        ids = verifier()
        if not isinstance(ids, list) or len(ids) != 2 or len(set(ids)) != 2:
            return {'status': 'BLOCKED', 'reason': 'Workspace binding is invalid.'}
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(('127.0.0.1', local_port))
            listener.listen(8)
            listener.settimeout(0.25)
            print('Loopback tunnel listening on 127.0.0.1:{}; Ctrl+C to stop.'.format(local_port), flush=True)
            if on_listening is not None:
                on_listening()
            while stop_event is None or not stop_event.is_set():
                try:
                    connection, _ = listener.accept()
                except socket.timeout:
                    continue
                with lock:
                    at_limit = len(clients) >= 8
                if at_limit:
                    connection.close()
                    continue
                try:
                    if verifier() != ids:
                        connection.close()
                        return {'status': 'PARTIAL' if started else 'BLOCKED',
                                'reason': 'Workspace target changed before connection.'}
                    process = adapter.open_debug_stream(ids[1], remote_port)
                except (OSError, ValueError):
                    connection.close()
                    raise
                started = True
                with lock:
                    clients.add(connection)
                workers = [worker for worker in workers if worker.is_alive()]
                worker = threading.Thread(target=relay, args=(connection, process), daemon=True)
                workers.append(worker)
                worker.start()
        return {'status': 'PARTIAL' if started else 'BLOCKED',
                'reason': 'Tunnel closed; debugger activity and remote process exit are not independently verified.'}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, KeyboardInterrupt):
        return {'status': 'PARTIAL' if started else 'BLOCKED',
                'reason': 'Tunnel interrupted or unavailable; remote process status is not verified.'}
    finally:
        with lock:
            active = list(clients)
        for connection in active:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()
        for worker in workers:
            worker.join(timeout=6)
