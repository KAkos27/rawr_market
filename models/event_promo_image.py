from odoo import models, fields


class EventPromoImage(models.Model):
    _name = 'rawr.event.promo.image'
    _description = 'Event Promo Image'

    event_id = fields.Many2one(
        comodel_name='rawr.event',
        string='Event',
        required=True,
        ondelete='cascade'
    )
    image = fields.Image(string='Image', required=True)

    def _can_return_content(self, field_name=None, access_token=None):
        if field_name == 'image':
            event = self.sudo().event_id
            if event.is_published:
                return True

        return super()._can_return_content(field_name, access_token)
