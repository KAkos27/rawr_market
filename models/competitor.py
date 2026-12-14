from odoo import api, models, fields


class Competitor(models.Model):
    _name = 'event.competitor'
    _description = 'Rawr Event Outfit Competitor'

    name = fields.Char(string='Competitor Name', required=True)
    is_published = fields.Boolean(string='Is Published?')

    event_id = fields.Many2one(
        comodel_name='rawr.event',
        string='Event',
        required=True,
        ondelete='cascade'
    )

    competitor_image_ids = fields.One2many(
        comodel_name='event.competitor.image',
        inverse_name='competitor_id',
        string='Event Images'
    )
    vote_ids = fields.One2many(
        comodel_name='event.vote',
        inverse_name='competitor_id',
        string='Votes',
        groups='base.group_system',
    )
    vote_count = fields.Integer(
        string='Votes',
        compute='_compute_vote_count',
        store=True,
        groups='base.group_system',
    )

    @api.depends('vote_ids', 'vote_ids.voted_at')
    def _compute_vote_count(self):
        groups = self.env['event.vote'].sudo()._read_group(
            [('competitor_id', 'in', self.ids), ('voted_at', '!=', False)],
            ['competitor_id'],
            ['__count'],
        )
        counts = {competitor.id: count for competitor, count in groups}
        for competitor in self:
            competitor.vote_count = counts.get(competitor.id, 0)
