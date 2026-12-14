from odoo import models, fields


class Event(models.Model):
    _name = 'rawr.event'
    _description = 'RawR Market Event'

    name = fields.Char(string='Event Name', required=True)
    location = fields.Char(string='Event Location', required=True)
    date = fields.Datetime(string='Event Date', required=True)
    is_published = fields.Boolean(string='Is Published?', default=False)
    is_voting_open = fields.Boolean(string='Voting Open', default=False)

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

    competitor_ids = fields.One2many(
        comodel_name='event.competitor',
        inverse_name='event_id',
        string='Event Outfit Competitors'
    )
    vote_ids = fields.One2many(
        comodel_name='event.vote',
        inverse_name='event_id',
        string='Votes',
        groups='base.group_system',
    )

    def _can_return_content(self, field_name=None, access_token=None):
        if field_name == 'poster' and self.sudo().is_published:
            return True

        return super()._can_return_content(field_name, access_token)
