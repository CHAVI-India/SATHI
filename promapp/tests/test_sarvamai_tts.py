"""
Regression tests for the Sarvam AI TTS utility (promapp/ai_utils/sarvamai_tts.py).

The SDK's TextToSpeechClient.convert() takes `language_code`, not
`target_language_code` — pinning the exact keyword names so an SDK
parameter rename is caught here instead of in production audio playback.
No network access: the SDK client is stubbed.
"""
import base64
import os
from unittest.mock import patch

from django.test import TestCase

from promapp.ai_utils.sarvamai_tts import sarvam_tts


def _fake_client_factory(captured):
    class FakeTTS:
        def convert(self, **kwargs):
            captured.update(kwargs)

            class Response:
                audios = [base64.b64encode(b'fake-wav').decode()]
                request_id = 'req-123'

            return Response()

    class FakeClient:
        text_to_speech = FakeTTS()

    return lambda **kwargs: FakeClient()


class SarvamTtsTests(TestCase):
    def test_convert_called_with_sdk_keyword_names(self):
        captured = {}
        with patch.dict(os.environ, {'SARVAM_API_KEY': 'test-key'}), \
                patch('sarvamai.SarvamAI',
                      _fake_client_factory(captured)):
            result = sarvam_tts('hello', language_code='bn-IN')

        # the SDK's convert() signature (language_code, NOT
        # target_language_code)
        self.assertEqual(captured.get('language_code'), 'bn-IN')
        self.assertNotIn('target_language_code', captured)
        self.assertEqual(captured.get('text'), 'hello')
        self.assertEqual(captured.get('speaker'), 'ritu')
        self.assertEqual(captured.get('model'), 'bulbul:v3')
        self.assertIsInstance(captured.get('pace'), float)

        # response decoding still works
        self.assertEqual(result['audio_data'], b'fake-wav')
        self.assertEqual(result['format'], 'wav')
        self.assertEqual(result['request_id'], 'req-123')

    def test_empty_text_rejected(self):
        with self.assertRaises(ValueError):
            sarvam_tts('   ')

    def test_missing_api_key_rejected(self):
        env = {k: v for k, v in os.environ.items()
               if k != 'SARVAM_API_KEY'}
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(ValueError):
                sarvam_tts('hello')
