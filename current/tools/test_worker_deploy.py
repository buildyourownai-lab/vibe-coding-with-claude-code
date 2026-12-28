"""Run the reader deployment commands against a local argv recorder only."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


class WorkerDeployTests(unittest.TestCase):
    def test_ci_overrides_only_apply_to_web_worker(self):
        for chapter, internal in [('08', 'kakao'), ('11', 'evidence'), ('12', 'evidence')]:
            with self.subTest(chapter=chapter), tempfile.TemporaryDirectory() as temp:
                source, = (ROOT / 'chapters' / ('ch' + chapter) / 'source').glob('*/package.json')
                commands = json.loads(source.read_text())['scripts']['deploy:cloudflare'].split(' && ')
                self.assertEqual(len(commands), 2)
                wrapper = Path('scripts/cloudflare/wrangler.mjs')
                root = Path(temp)
                (root / wrapper.parent).mkdir(parents=True)
                shutil.copyfile(source.parent / wrapper, root / wrapper)
                recorder = root / 'node_modules/wrangler/bin/wrangler.js'
                recorder.parent.mkdir(parents=True)
                recorder.write_text('console.log(JSON.stringify([process.argv.slice(2),'
                                    'process.env.WRANGLER_CI_OVERRIDE_NAME, process.env.WRANGLER_CI_MATCH_TAG]))')
                for i, command in enumerate(commands):
                    tokens = command.split()
                    self.assertEqual(tokens[:3], ['node', wrapper.as_posix(), 'deploy'])
                    env = dict(os.environ, WRANGLER_CI_OVERRIDE_NAME='web', WRANGLER_CI_MATCH_TAG='tag')
                    args, name, tag = json.loads(subprocess.check_output(tokens, cwd=root, env=env))
                    if i == 0:
                        self.assertIn('wrangler.' + internal + '.jsonc', args)
                        self.assertEqual((name, tag), (None, None))
                    else:
                        self.assertEqual(args, ['deploy'])
                        self.assertEqual((name, tag), ('web', 'tag'))
