"""Checks for optional dependencies, safe video execution and readable exports."""
import builtins
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from media import DEFAULTS, INSIGHT_TEMPLATES, MediaFactError, render_media, _font, _wrap

INSIGHT_PACK = {
    'kind': 'insight', 'demo': False, 'title': 'Hold the silence a beat longer',
    'eyebrow': 'LIVE-COACHING TIP', 'subtitle': 'Live-coaching tip',
    'summary': 'After a client finishes, the most useful thing is often a few seconds of quiet.',
    'why_it_matters': 'Learning to sit in silence is a clear sign your presence is developing.',
    'question': 'How long can you let a silence sit before you rescue it?',
    'summary_label': 'TRY THIS', 'cta': 'Explore the programme and ask about fit.',
    'source_credit': 'Adhigam Avenue', 'review_label': '', 'number': '6',
    'author': 'Nancy Kline', 'book': 'Time to Think', 'stat': '30 sec',
    'points': ['Count three slow breaths before responding.', 'Keep your face open and unhurried.',
               'Reflect back rather than ask something new.', 'Notice whose discomfort you answer.'],
    'myth': 'Coaching is giving good advice.', 'fact': 'Coaching helps people think for themselves.',
}

PACK = {
    'kind': 'batch', 'demo': True, 'title': 'Make space for a different conversation.',
    'subtitle': 'Coach education for professionals across domains',
    'fact_cards': [{'label': 'Approach', 'value': 'Explore a reflective learning approach.'},
                   {'label': 'Status', 'value': 'Dates and fees await verification.'}],
    'cta': 'Review the programme details', 'source_credit': 'DEMO • Illustrative copy only • ₹',
    'video_scenes': [{'text': 'Pause. Listen. Ask a better question.', 'duration': 6}],
    'review_label': 'DRAFT — REVIEW BEFORE POSTING',
}


class MediaTests(unittest.TestCase):
    def test_export_dimensions_and_no_mutation(self):
        from PIL import Image
        original = copy.deepcopy(PACK)
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory, patch('media.subprocess.run') as run:
            result = render_media(PACK, Path(directory), {})
            sizes = []
            for filename in result['images']:
                with Image.open(filename) as image:
                    sizes.append(image.size)
                    self.assertEqual(image.mode, 'RGB')
                    logo_area = image.crop((45, 35, 210, 210))
                    self.assertGreater(len(logo_area.getcolors(maxcolors=100000)), 20)
            self.assertEqual(sizes, [(1080, 1350), (1080, 1920)])
            self.assertEqual(result['video']['status'], 'not_requested')
            self.assertEqual(result['warnings'], [])
            run.assert_not_called()
        self.assertEqual(PACK, original)

    def test_every_insight_template_renders_both_sizes_cleanly(self):
        from PIL import Image
        for template in INSIGHT_TEMPLATES:
            pack = dict(INSIGHT_PACK, template=template)
            with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
                result = render_media(pack, Path(directory), {})
                sizes = []
                for filename in result['images']:
                    with Image.open(filename) as image:
                        sizes.append(image.size)
                self.assertEqual(sizes, [(1080, 1350), (1080, 1920)], template)
                self.assertEqual(result['warnings'], [], template)

    def test_demo_ribbon_is_not_added_to_live_asset(self):
        from PIL import Image
        live = dict(PACK, demo=False, review_label='')
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
            result = render_media(live, Path(directory), {})
            demo_result = render_media(PACK, Path(directory) / 'demo', {})
            coral = tuple(bytes.fromhex(DEFAULTS['coral'].lstrip('#')))
            with Image.open(result['images'][0]) as image:
                live_count = sum(1 for pixel in image.get_flattened_data() if pixel == coral)
            with Image.open(demo_result['images'][0]) as image:
                demo_count = sum(1 for pixel in image.get_flattened_data() if pixel == coral)
            self.assertGreater(demo_count, live_count + 40000)
    def test_video_missing_is_pending_and_keeps_images(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory, patch('media.shutil.which', return_value=None):
            result = render_media(PACK, Path(directory), {}, make_video=True)
        self.assertEqual(len(result['images']), 2)
        self.assertEqual(result['video']['status'], 'pending')
        self.assertFalse(result['video']['audio'])
        self.assertTrue(result['warnings'])

    def test_video_failure_is_nonfatal_and_uses_no_shell(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
            with patch('media.shutil.which', return_value='ffmpeg'), patch(
                'media.subprocess.run', side_effect=subprocess.TimeoutExpired('ffmpeg', 180)
            ) as run:
                result = render_media(PACK, Path(directory), {}, make_video=True)
            self.assertEqual(result['video']['status'], 'pending')
            self.assertFalse((Path(directory) / 'slideshow.mp4').exists())
            self.assertFalse(any(Path(directory).glob('slides_*')))
            self.assertIsInstance(run.call_args.args[0], list)
            self.assertNotIn('shell', run.call_args.kwargs)
            self.assertEqual(run.call_args.kwargs['timeout'], 180)

    def test_missing_pillow_is_nonfatal(self):
        real_import = builtins.__import__
        def without_pillow(name, *args, **kwargs):
            if name == 'PIL' or name.startswith('PIL.'):
                raise ImportError('Pillow intentionally unavailable')
            return real_import(name, *args, **kwargs)
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory, patch('builtins.__import__', side_effect=without_pillow):
            result = render_media(PACK, Path(directory), {}, make_video=True)
        self.assertEqual(result['images'], [])
        self.assertEqual(result['video']['status'], 'pending')

    def test_long_tokens_wrap_and_oversize_copy_warns(self):
        from PIL import Image, ImageDraw
        draw = ImageDraw.Draw(Image.new('RGB', (1080, 1350)))
        font = _font(36, {})
        wrapped = _wrap(draw, 'x' * 180 + '\n₹12,000 — example', font, 300)
        self.assertTrue(all(draw.textlength(line, font=font) <= 300 for line in wrapped.splitlines()))
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
            result = render_media(dict(PACK, title='Long headline ' * 200), Path(directory), {})
        self.assertIn('Text was shortened to fit; review the exported artwork.', result['warnings'])

    def test_truncated_required_fact_blocks_instead_of_warning(self):
        long_fact = dict(PACK, fact_cards=[{'label': 'Current fee', 'value': 'USD 1,350 ' * 80}])
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
            with self.assertRaisesRegex(MediaFactError, 'Required fact'):
                render_media(long_fact, Path(directory), {})
            long_contact = {'brand': {'email': 'info@' + 'x' * 200 + '.com'}}
            with self.assertRaises(MediaFactError):
                render_media(PACK, Path(directory) / 'contact', long_contact)

    def test_truncated_video_fact_leaves_video_pending(self):
        scenes = [{'text': 'Starts ' + '22 Nov 2026 ' * 200, 'duration': 6, 'fact': True}]
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory, \
             patch('media.shutil.which', return_value='ffmpeg'), patch('media.subprocess.run') as run:
            result = render_media(dict(PACK, video_scenes=scenes), Path(directory), {}, make_video=True)
        self.assertEqual(len(result['images']), 2)
        self.assertEqual(result['video']['status'], 'pending')
        self.assertTrue(any('Required fact' in warning for warning in result['warnings']))
        run.assert_not_called()


if __name__ == '__main__':
    unittest.main()


