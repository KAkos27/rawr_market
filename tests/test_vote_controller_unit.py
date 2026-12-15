"""Voting logic checks with in-memory stand-ins; no database or SMTP is used.

Run from the Odoo root with:
    .venv/bin/python -m unittest discover -s addons-thirdparty/rawr_market/tests
"""

import contextlib
import datetime
import pathlib
import unittest
from unittest.mock import patch

import odoo.addons
from odoo.exceptions import AccessError, UserError

odoo.addons.__path__.append(str(pathlib.Path(__file__).resolve().parents[2]))
import odoo.addons.rawr_market.controllers.event_controller as controller  # noqa: E402
from odoo.addons.rawr_market.models.event_vote import EventVote  # noqa: E402


def now():
    return datetime.datetime.now(datetime.UTC).replace(tzinfo=None)


class Record:
    def __init__(self, **values):
        self.__dict__.update(values)

    def try_lock_for_update(self):
        return self if not getattr(self, 'locked', False) else None

    def invalidate_recordset(self, fields):
        pass

    def write(self, values):
        self.__dict__.update(values)

    def send_code_email(self):
        self.sent = True


class Model:
    def __init__(self, records):
        self.records = records

    def sudo(self):
        return self

    def search(self, domain, limit=None):
        for record in self.records:
            if all(getattr(record, name) == value for name, op, value in domain if op == '='):
                return record
        return None

    def create(self, values):
        record = Record(**values, code='001234', attempt_count=0, voted_at=False, competitor_id=False)
        self.records.append(record)
        return record


class Cursor:
    def savepoint(self):
        return contextlib.nullcontext()


class Environment(dict):
    cr = Cursor()


class Request:
    def __init__(self, env, data):
        self.env = env
        self.httprequest = Record(get_json=lambda silent: data)

    def make_json_response(self, data, status=200):
        return {'body': data, 'status': status}


class AdminVote(Record):
    def __init__(self, *, admin=True, voted=False, locked=False):
        super().__init__(
            voted_at=now() if voted else False,
            competitor_id=5 if voted else False,
            locked=locked,
            deleted=False,
            env=Record(user=Record(has_group=lambda group: admin), _=lambda text: text),
        )

    def ensure_one(self):
        pass

    def check_access(self, mode):
        assert mode == 'write'

    def sudo(self):
        return self

    def unlink(self):
        self.deleted = True


class VoteControllerChecks(unittest.TestCase):
    def setUp(self):
        self.event = Record(id=1, is_published=True, is_voting_open=True)
        self.competitor = Record(id=5, event_id=1, is_published=True)
        self.vote = Record(
            event_id=1, email='person@example.com', code='001234', attempt_count=0,
            expires_at=now() + datetime.timedelta(minutes=10), voted_at=False, competitor_id=False,
        )
        self.env = Environment({
            'rawr.event': Model([self.event]),
            'event.competitor': Model([self.competitor]),
            'event.vote': Model([self.vote]),
        })
        self.instance = controller.EventController()

    def send(self, body, method='submit_vote'):
        request = Request(self.env, body)
        with patch.object(controller, 'request', request):
            return getattr(type(self.instance), method).original_endpoint(self.instance, 1)

    def test_vote_success_and_replay(self):
        payload = {'email': 'PERSON@example.com', 'code': '001234', 'competitor_id': 5}
        self.assertEqual(self.send(payload)['status'], 200)
        self.assertEqual(self.vote.competitor_id, 5)
        self.assertTrue(self.vote.voted_at)
        self.assertEqual(self.send(payload)['body']['error_code'], 'ALREADY_VOTED')

    def test_five_wrong_codes_lock_record(self):
        payload = {'email': 'person@example.com', 'code': '999999', 'competitor_id': 5}
        for expected in range(1, 6):
            response = self.send(payload)
            self.assertEqual(self.vote.attempt_count, expected)
        self.assertEqual(response['body']['error_code'], 'TOO_MANY_ATTEMPTS')
        self.assertEqual(self.send({**payload, 'code': '001234'})['body']['error_code'], 'TOO_MANY_ATTEMPTS')

    def test_expired_wrong_competitor_closed_and_locked(self):
        payload = {'email': 'person@example.com', 'code': '001234', 'competitor_id': 5}
        self.vote.expires_at = now() - datetime.timedelta(seconds=1)
        self.assertEqual(self.send(payload)['body']['error_code'], 'CODE_EXPIRED')
        self.assertEqual(self.vote.attempt_count, 0)
        self.vote.expires_at = now() + datetime.timedelta(minutes=10)
        self.assertEqual(self.send({**payload, 'competitor_id': 6})['body']['error_code'], 'INVALID_COMPETITOR')
        self.assertFalse(self.vote.voted_at)
        self.vote.locked = True
        self.assertEqual(self.send(payload)['body']['error_code'], 'VOTE_BUSY')
        self.vote.locked = False
        self.event.is_voting_open = False
        self.assertEqual(self.send(payload)['body']['error_code'], 'VOTING_UNAVAILABLE')

    def test_request_code_once_without_smtp(self):
        payload = {'email': 'another@example.com'}
        self.assertEqual(self.send(payload, method='request_vote_code')['status'], 200)
        self.assertTrue(self.env['event.vote'].records[-1].sent)
        self.assertEqual(self.send(payload, method='request_vote_code')['body']['error_code'], 'CODE_ALREADY_REQUESTED')

    def test_admin_release_pending_only(self):
        vote = AdminVote()
        EventVote.action_release_vote_request(vote)
        self.assertTrue(vote.deleted)
        for invalid, exception in [
            (AdminVote(voted=True), UserError),
            (AdminVote(locked=True), UserError),
            (AdminVote(admin=False), AccessError),
        ]:
            with self.assertRaises(exception):
                EventVote.action_release_vote_request(invalid)
            self.assertFalse(invalid.deleted)
