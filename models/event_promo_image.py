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
