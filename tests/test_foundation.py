import subprocess
import sys
import unittest
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from lychd.animation import Animator, Connector
from lychd.config import Settings
from lychd.runes import Rune


class FoundationTest(unittest.TestCase):
    def test_cli_resolves_directory_relative_to_selected_config(self):
        with TemporaryDirectory() as root:
            config = Path(root, "local.toml")
            config.write_text('runes_dir = "my-runes"\n', encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "lychd", "--config", str(config)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(result.stdout.strip(), str(Path(root, "my-runes").resolve()))
            self.assertFalse(Path(root, "my-runes").exists())

    def test_settings_defaults_and_malformed_input(self):
        self.assertEqual(Settings.load().runes_dir, Path.cwd() / "runes")
        with TemporaryDirectory() as root:
            config = Path(root, "local.toml")
            for content in ('unknown = true', 'runes_dir = 2', 'runes_dir = ""', '[broken'):
                with self.subTest(content=content):
                    config.write_text(content, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        Settings.load(config)

    def test_animator_retains_typed_rune_and_connector(self):
        @dataclass(frozen=True)
        class LocalRune(Rune):
            endpoint: str

        class LocalConnector(Connector):
            @property
            def base_url(self) -> str:
                return declaration.endpoint

        class LocalAnimator(Animator[LocalRune, LocalConnector]):
            @property
            def rune(self) -> LocalRune:
                return declaration

            @property
            def connector(self) -> LocalConnector:
                return connector

        with TemporaryDirectory() as root:
            path = Path(root, "local.toml")
            path.write_text('name = "local"\nendpoint = "http://localhost"\n', encoding="utf-8")
            declaration = LocalRune.load(path)
        connector = LocalConnector()
        animator = LocalAnimator()
        self.assertIs(animator.rune, declaration)
        self.assertIs(animator.connector, connector)
        self.assertEqual(animator.name, "local")
        self.assertEqual(animator.connector.base_url, "http://localhost")
        for abstract in (Connector, Animator):
            with self.assertRaises(TypeError):
                abstract()

    def test_rune_rejects_missing_blank_and_unknown_fields(self):
        with TemporaryDirectory() as root:
            path = Path(root, "example.toml")
            for content in ('', 'name = "  "', 'name = 1', 'name = "x"\nunknown = 1'):
                with self.subTest(content=content):
                    path.write_text(content, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        Rune.load(path)
