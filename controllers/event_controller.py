from odoo import http
from odoo.http import request

from ..models.event import Event
from ..models.event_image import EventImage
from ..models.event_promo_image import EventPromoImage


class EventController(http.Controller):

    @http.route(
        '/api/events',
        type='http',
        auth='public',
        methods=['GET']
    )
    def get_events(self) -> http.response.Response:
        events: list[Event] = request.env['rawr.event'].sudo().search([('is_published', '=', True)])

        data = []
        for event in events:
            data.append({
                'id': event.id,
                'name': event.name,
                'date': event.date.isoformat(),
                'poster_url': f'/web/image/rawr.event/{event.id}/poster',
                'promo_images': self._get_images(event, promo=True),
                'event_images': self._get_images(event)
            })
        return request.make_json_response(data)

    def _get_images(self, event: Event, promo: bool = False) -> list[str]:
        images = []
        image_ids: EventPromoImage | EventImage = event.promo_image_ids if promo else event.event_image_ids
        image_model: str = 'rawr.event.promo.image' if promo else 'rawr.event.image'

        for image in image_ids:
            images.append(f'/web/image/{image_model}/{image.id}/image')

        return images
