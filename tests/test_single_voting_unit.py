"""Checks the declared index and upgrade guard without a database."""
import importlib.util
import pathlib
import unittest

import odoo.addons

module_path = pathlib.Path(__file__).resolve().parents[1]
odoo.addons.__path__.append(str(module_path.parent))
from odoo.addons.rawr_market.models.event import Event  # noqa: E402

spec = importlib.util.spec_from_file_location('single_voting_migration', module_path / 'migrations/20.0.1.0.4/pre-migrate.py')
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)


class Cursor:
    def __init__(self, rows):
        self.rows = rows
        self.statements = []

    def execute(self, query):
        self.statements.append(query)

    def fetchall(self):
        return self.rows


class SingleVotingChecks(unittest.TestCase):
    def test_partial_unique_index_definition(self):
        index = Event._single_open_voting
        self.assertTrue(index.unique)
        self.assertEqual(index._index_definition, '(is_voting_open) WHERE is_voting_open IS TRUE')

    def test_upgrade_stops_without_changing_multiple_open_votes(self):
        cursor = Cursor([(1,), (2,)])
        with self.assertRaisesRegex(RuntimeError, 'Multiple event votes'):
            migration.migrate(cursor, '20.0.1.0.3')
        self.assertEqual(len(cursor.statements), 1)

    def test_upgrade_creates_index_for_zero_or_one_open_vote(self):
        for rows in ([], [(1,)]):
            cursor = Cursor(rows)
            migration.migrate(cursor, '20.0.1.0.3')
            self.assertIn('CREATE UNIQUE INDEX', cursor.statements[1])
            self.assertIn('WHERE is_voting_open IS TRUE', cursor.statements[1])
