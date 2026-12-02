"""Exercise the boot edits and recovery using temporary system paths."""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import call, patch

from scripts.lib import system_ui


class SystemUITests(unittest.TestCase):
    def test_plymouth_precedes_disk_unlock_and_is_idempotent(self):
        original = 'MODULES=()\nHOOKS=(base systemd autodetect sd-encrypt filesystems) # keep\n'
        updated = system_ui.update_hooks(original)
        self.assertIn('HOOKS=(base systemd autodetect plymouth sd-encrypt filesystems) # keep', updated)
        self.assertEqual(system_ui.update_hooks(updated), updated)

    def test_kernel_options_preserve_existing_flags_and_ignore_repeated_runs(self):
        pattern = r'^options[ \t]+(?P<options>[^\r\n]+)$'
        original = 'title Arch Linux\noptions root=UUID=A rw quiet\n'
        updated = system_ui.update_options(original, pattern, 'entry')
        self.assertEqual(updated, original.replace('quiet', 'quiet splash'))
        self.assertEqual(system_ui.update_options(updated, pattern, 'entry'), updated)
        with self.assertRaisesRegex(ValueError, 'disables'):
            system_ui.update_options(original.replace('quiet', 'nosplash'), pattern, 'entry')

    def test_uki_cmdline_preserves_existing_arguments_and_is_idempotent(self):
        original = 'root=UUID=A rw rootflags=subvol=@ quiet\n'
        updated = system_ui.uki_options(original, [original.strip()])
        self.assertEqual(updated, original.replace('quiet', 'quiet splash'))
        self.assertEqual(system_ui.uki_options(updated, [original.strip()]), updated)
        with self.assertRaisesRegex(ValueError, 'differ'):
            system_ui.uki_options(original, ['root=UUID=B rw'])

    def test_unsigned_uki_options_are_read_and_signed_images_are_rejected(self):
        image = bytearray(2048)
        image[:2] = b'MZ'
        struct.pack_into('<I', image, 60, 128)
        image[128:132] = b'PE\x00\x00'
        struct.pack_into('<H', image, 134, 3)
        struct.pack_into('<H', image, 148, 240)
        struct.pack_into('<H', image, 152, 0x20b)
        command = b'root=UUID=A rw\x00'
        for index, name in enumerate((b'.linux', b'.initrd', b'.cmdline')):
            offset = 392 + index * 40
            image[offset:offset + len(name)] = name
            struct.pack_into('<II', image, offset + 16, len(command), 1024)
        image[1024:1024 + len(command)] = command
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / 'arch-linux.efi'
            path.write_bytes(image)
            self.assertEqual(system_ui.uki_command_line(path), 'root=UUID=A rw')
            struct.pack_into('<II', image, 152 + 144, 1536, 32)
            path.write_bytes(image)
            with self.assertRaisesRegex(ValueError, 'Signed'):
                system_ui.uki_command_line(path)

    def test_unsupported_splash_is_reported_without_a_boot_transaction(self):
        with patch.object(system_ui, 'boot_plan', side_effect=ValueError('Signed unified kernel image')), \
                patch('builtins.print') as output:
            self.assertIsNone(system_ui.plan_splash())
        output.assert_called_once_with('WARNING: Plymouth boot setup skipped: Signed unified kernel image', flush=True)

    def test_generated_grub_menu_keeps_existing_entries(self):
        original = b"menuentry 'Arch' {\n linux /vmlinuz root=UUID=A rw\n}\nmenuentry 'Recovery' {\n}\n"
        updated = original.replace(b' rw', b' rw splash')
        system_ui.verify_grub(original, updated)
        with self.assertRaisesRegex(ValueError, 'lose existing'):
            system_ui.verify_grub(original, updated.replace(b"menuentry 'Recovery' {\n}\n", b''))
        with self.assertRaisesRegex(ValueError, 'did not enable'):
            system_ui.verify_grub(original, original)

    def test_service_plan_preserves_network_manager_and_plans_bluetooth(self):
        def status(action, unit):
            if unit == 'systemd-networkd.service':
                return 'active' if action == 'is-active' else 'enabled'
            return 'inactive' if action == 'is-active' else 'disabled'

        with patch.object(system_ui, 'unit_status', side_effect=status), \
                patch.object(system_ui, 'bluetooth_available', return_value=True):
            self.assertEqual(system_ui.service_changes(), [('bluetooth.service', True, True)])

    def test_service_recovery_reverses_only_changes_recorded_by_activation(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            with patch.object(system_ui, 'STATE', root), patch.object(system_ui, 'run') as command, \
                    patch.object(system_ui, 'unit_status', return_value='active'):
                recovery = system_ui.backup([], [
                    ('NetworkManager.service', True, False), ('bluetooth.service', False, True),
                ])
                system_ui.restore(recovery)
            self.assertEqual(command.call_args_list, [
                call('systemctl', 'stop', 'bluetooth.service'),
                call('systemctl', 'disable', '--no-reload', 'NetworkManager.service'),
                call('systemctl', 'daemon-reload'),
            ])

    def test_backup_restores_previous_contents_and_removes_new_file(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            old, new = root / 'old', root / 'new'
            old.write_text('before')
            with patch.object(system_ui, 'STATE', root), patch.object(system_ui, 'run'):
                recovery = system_ui.backup([old, new])
                old.write_text('after')
                new.write_text('created')
                system_ui.restore(recovery)
            self.assertEqual(old.read_text(), 'before')
            self.assertFalse(new.exists())
