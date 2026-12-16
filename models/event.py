from odoo import api, models, fields
from odoo.exceptions import ValidationError


class Event(models.Model):
    _name = 'rawr.event'
    _description = 'RawR Market Event'

    name = fields.Char(string='Event Name', required=True, translate=True)
    location = fields.Char(string='Event Location', required=True)
    event_start = fields.Datetime(string='Event Start', required=True)
    event_end = fields.Datetime(string='Event End', required=True)
    description = fields.Html(string='Description', translate=True)
    is_published = fields.Boolean(string='Is Published?', default=False)
    is_voting_open = fields.Boolean(string='Voting Open', default=False)

    _single_open_voting = models.UniqueIndex(
        '(is_voting_open) WHERE is_voting_open IS TRUE',
        'Only one event can have voting open at a time. Close the other vote first.',
    )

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

    @api.constrains('event_start', 'event_end')
    def _check_event_dates(self):
        for event in self:
            if event.event_start and event.event_end and event.event_end < event.event_start:
                raise ValidationError(self.env._('The event end cannot be before its start.'))

    def _can_return_content(self, field_name=None, access_token=None):
        if field_name == 'poster' and self.sudo().is_published:
            return True

        return super()._can_return_content(field_name, access_token)
