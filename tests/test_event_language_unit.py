"""Language selection checks without a database or network service."""
import datetime
import pathlib
import unittest
from unittest.mock import patch

import odoo.addons

odoo.addons.__path__.append(str(pathlib.Path(__file__).resolve().parents[2]))
import odoo.addons.rawr_market.controllers.event_controller as controller  # noqa: E402


class Event:
    id = 1
    location = 'Budapest'
    event_start = datetime.datetime(2026, 12, 24, 22)
    event_end = datetime.datetime(2026, 12, 25, 2)
    is_voting_open = False
    def __init__(self):
        self.translations = {
            'name': {'hu_HU': 'Magyar esemény', 'en_US': 'Magyar esemény'},
            'description': {'hu_HU': '<p>Magyar leírás</p>', 'en_US': '<p>Magyar leírás</p>'},
        }

    def _get_stored_translations(self, field):
        return self.translations[field]


class EventLanguageChecks(unittest.TestCase):
    def setUp(self):
        self.controller = controller.EventController()
        self.event = Event()

    def render(self, language):
        with patch.object(self.controller, '_get_images', return_value=[]), patch.object(self.controller, '_get_competitors', return_value=[]):
            return self.controller._create_event_dict(self.event, language)

    def test_missing_english_falls_back_to_hungarian(self):
        result = self.render('en')
        self.assertEqual(result['name'], 'Magyar esemény')
        self.assertEqual(result['description'], '<p>Magyar leírás</p>')
        self.assertEqual(result['content_language'], 'hu')
        self.assertEqual(result['available_languages'], ['hu'])

    def test_english_and_hungarian_are_distinct(self):
        self.event.translations['name']['en_US'] = 'English event'
        self.event.translations['description']['en_US'] = '<p>English description</p>'
        english = self.render('en')
        hungarian = self.render('hu')
        self.assertEqual((english['name'], english['content_language']), ('English event', 'en'))
        self.assertEqual(english['description'], '<p>English description</p>')
        self.assertEqual((hungarian['name'], hungarian['content_language']), ('Magyar esemény', 'hu'))
        self.assertEqual(hungarian['available_languages'], ['hu', 'en'])

    def test_missing_hungarian_falls_back_to_english(self):
        self.event.translations = {
            'name': {'en_US': 'English event'},
            'description': {'en_US': '<p>English description</p>'},
        }
        result = self.render('hu')
        self.assertEqual((result['name'], result['content_language']), ('English event', 'en'))
        self.assertEqual(result['available_languages'], ['en'])

    def test_fallback_is_per_field(self):
        self.event.translations['name']['en_US'] = 'English event'
        result = self.render('en')
        self.assertEqual((result['name_language'], result['description_language']), ('en', 'hu'))
        self.assertEqual(result['content_language'], 'mixed')
        self.assertEqual(result['available_languages'], ['hu'])

    def test_invalid_language_rejected_before_query(self):
        request = type('Request', (), {'make_json_response': lambda self, body, status: (body, status)})()
        with patch.object(controller, 'request', request):
            result = type(self.controller).get_event.original_endpoint(self.controller, 1, lang='fr')
            listing = type(self.controller).get_events.original_endpoint(self.controller, lang='fr')
        self.assertEqual(result[1], 400)
        self.assertEqual(listing[1], 400)
