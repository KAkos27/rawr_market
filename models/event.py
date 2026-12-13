from odoo import models, fields


class Event(models.Model):
    _name = 'rawr.event'
    _description = 'RawR Market Event'

    name = fields.Char(string='Event Name', required=True)
    location = fields.Char(string='Event Location', required=True)
    date = fields.Datetime(string='Event Date', required=True)
    is_published = fields.Boolean(string='Is Published?', default=False)

    poster = fields.Image(string='Poster Image', required=True)
    promo_image_ids = fields.One2many(
        comodel_name='rawr.event.promo.image',
        inverse_name='event_id',
        string='Promo Images'
    )
    event_image_ids = fields.One2many(
        comodel_name='rawr.event.image',
        inverse_name='event_id',
        string='Event Images'
    )
