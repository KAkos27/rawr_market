from odoo.tools.sql import column_exists, create_column, rename_column


def migrate(cr, version):
    if column_exists(cr, 'rawr_event', 'date'):
        if not column_exists(cr, 'rawr_event', 'event_start'):
            rename_column(cr, 'rawr_event', 'date', 'event_start')
        else:
            cr.execute('UPDATE rawr_event SET event_start = date WHERE event_start IS NULL')

    if not column_exists(cr, 'rawr_event', 'event_end'):
        create_column(cr, 'rawr_event', 'event_end', 'timestamp')

    if column_exists(cr, 'rawr_event', 'event_start'):
        cr.execute('UPDATE rawr_event SET event_end = event_start WHERE event_end IS NULL')
