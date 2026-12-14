from odoo import models, fields


class CompetitorImage(models.Model):
    _name = 'event.competitor.image'
    _description = 'Rawr Event Outfit Competitor Image'

    competitor_id = fields.Many2one(
        comodel_name='event.competitor',
        string='Competitor',
        required=True,
        ondelete='cascade'
    )
    image = fields.Image(string='Image', required=True)

    def _can_return_content(self, field_name=None, access_token=None):
        if field_name == 'image':
            competitor = self.sudo().competitor_id
            if competitor.is_published and competitor.event_id.is_published:
                return True

        return super()._can_return_content(field_name, access_token)
