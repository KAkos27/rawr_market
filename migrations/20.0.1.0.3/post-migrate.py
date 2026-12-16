"""Preserve existing Hungarian values when Odoo converts the fields to JSONB.

Odoo stores the pre-existing text under en_US during schema conversion. Copy
it to hu_HU before an editor replaces the English source with a translation.
Never overwrite an existing Hungarian translation.
"""


def migrate(cr, version):
    for field in ('name', 'description'):
        cr.execute(f"""
            UPDATE rawr_event
               SET {field} = {field} || jsonb_build_object('hu_HU', {field}->'en_US')
             WHERE {field} IS NOT NULL
               AND {field} ? 'en_US'
               AND NOT {field} ? 'hu_HU'
        """)
