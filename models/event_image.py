from odoo import models, fields


class EventImage(models.Model):
    _name = 'rawr.event.image'
    _description = 'Event Gallery Image'

    event_id = fields.Many2one(
        comodel_name='rawr.event',
        string='Event',
        required=True,
        ondelete='cascade'
    )
    image = fields.Image(string='Image', required=True)
