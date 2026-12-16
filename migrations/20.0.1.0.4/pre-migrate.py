"""Stop the upgrade if existing data must be resolved by an administrator."""


def migrate(cr, version):
    cr.execute('SELECT id FROM rawr_event WHERE is_voting_open IS TRUE ORDER BY id LIMIT 2')
    if len(cr.fetchall()) > 1:
        raise RuntimeError(
            'Multiple event votes are open. Close all but one in Odoo before upgrading rawr_market.'
        )
    # Odoo may log and continue if a model index cannot be created. Create it
    # here as part of the upgrade transaction so the invariant is guaranteed.
    cr.execute('''
        CREATE UNIQUE INDEX IF NOT EXISTS rawr_event_single_open_voting
        ON rawr_event (is_voting_open) WHERE is_voting_open IS TRUE
    ''')
