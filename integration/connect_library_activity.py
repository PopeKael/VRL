"""Connect library snapshots to the existing Ariadne avatar presentation path."""
import argparse
from pathlib import Path
import subprocess


def patch(text):
    def replace(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError('Unexpected Ariadne source anchor: ' + old[:80])
        text = text.replace(old, new, 1)

    if 'from library_activity import preferred as library_preferred' in text:
        old = 'note_media, media_active'
        if 'invalidate as invalidate_library_activity' not in text:
            replace(old, old + ', invalidate as invalidate_library_activity')
            replace('                    emit("vault_terminal", state=view["avatar"], status=view["speech"])',
                    '                    emit("vault_terminal", state=view["avatar"], status=view["speech"])\n'
                    '                    invalidate_library_activity()')
        return text
    replace('from tls_transport import client_context, server_context',
            'from tls_transport import client_context, server_context\n'
            'from library_activity import preferred as library_preferred, start as start_library_activity, note_media, media_active, invalidate as invalidate_library_activity')
    replace('    return emit_host_state(state, status)\n\n\ndef emit_review_state',
            '''    if state == 'idle':
        activity = library_preferred()
        if activity:
            return emit_host_state(*activity)
    return emit_host_state(state, status)


def emit_review_state''')
    replace('    global MEDIA_AVATAR_REVISION\n    with MEDIA_AVATAR_LOCK:',
            '    global MEDIA_AVATAR_REVISION\n    note_media(state)\n    with MEDIA_AVATAR_LOCK:')
    replace('                    emit("vault_terminal", state=view["avatar"], status=view["speech"])',
            '                    emit("vault_terminal", state=view["avatar"], status=view["speech"])\n'
            '                    invalidate_library_activity()')
    replace('    start_lifecycle_watchdog()\n    STARTUP_TRACE.worker_done',
            '''    start_lifecycle_watchdog()
    import vrl_bridge as library_vrl_bridge
    start_library_activity(
        emit_host_state,
        lambda: not VIDEO_ACTIVITY_ACTIVE and not VAULT_AVATAR_ACTIVITY and not media_active()
        and HOME_ACTIVITY_STREAM.current_snapshot().state == 'idle',
        library_vrl_bridge.BASE,
    )
    STARTUP_TRACE.worker_done''')
    return text


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('ariadne', type=Path)
    args = parser.parse_args()
    status = subprocess.check_output(['git', '-C', str(args.ariadne), 'status', '--porcelain'], text=True)
    if status.strip():
        raise SystemExit('Ariadne must have a clean working tree before connecting activity.')
    path = args.ariadne / 'control-plane' / 'server.py'
    content = patch(path.read_text(encoding='utf-8'))
    bridge = args.ariadne / 'control-plane' / 'vrl_bridge.py'
    bridge_content = bridge.read_text(encoding='utf-8')
    if bridge_content.count('info|inspect|assets') != 1:
        raise SystemExit('Unexpected VRL proxy route definition.')
    bridge_content = bridge_content.replace('info|inspect|assets', 'info|inspect|operations|assets', 1)
    path.write_text(content, encoding='utf-8')
    bridge.write_text(bridge_content, encoding='utf-8')
