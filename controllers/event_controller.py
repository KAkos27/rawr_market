from secrets import compare_digest

from odoo import http, fields
from odoo.http import request
from odoo.tools import email_normalize
from psycopg2.errors import UniqueViolation

from ..models.event import Event
from ..models.event_image import EventImage
from ..models.event_promo_image import EventPromoImage
from ..models.event_vote import EventVote


class EventController(http.Controller):

    @http.route(
        '/api/events',
        type='http',
        auth='public',
        methods=['GET']
    )
    def get_events(self, lang='hu') -> http.Response:
        if lang not in ('hu', 'en'):
            return request.make_json_response({'error': 'Unsupported language.'}, status=400)
        events: list[Event] = request.env['rawr.event'].sudo().search([('is_published', '=', True)])

        data = []
        for event in events:
            data.append(self._create_event_dict(event, lang))
        return request.make_json_response(data)

    @http.route(
        '/api/events/<int:event_id>',
        type='http',
        auth='public',
        methods=['GET']
    )
    def get_event(self, event_id: int, lang='hu') -> http.Response:
        if lang not in ('hu', 'en'):
            return request.make_json_response({'error': 'Unsupported language.'}, status=400)
        event: Event = request.env['rawr.event'].sudo().search([
            ('is_published', '=', True),
            ('id', '=', event_id)])
        if not event:
            raise request.not_found()

        return request.make_json_response(self._create_event_dict(event, lang))

    @http.route(
        '/api/events/<int:event_id>/vote-code',
        type='http',
        auth='public',
        methods=['POST'],
        csrf=False,
    )
    def request_vote_code(self, event_id: int) -> http.Response:
        data = request.httprequest.get_json(silent=True)

        if not isinstance(data, dict) or not isinstance(data.get('email'), str):
            return request.make_json_response(
                {'error': 'Érvénytelen kérés.', 'error_code': 'INVALID_REQUEST'},
                status=400,
            )

        email = email_normalize(data['email'])
        if not email:
            return request.make_json_response(
                {'error': 'Érvénytelen e-mail-cím.', 'error_code': 'INVALID_EMAIL'},
                status=400,
            )

        event: Event = request.env['rawr.event'].sudo().search([
            ('id', '=', event_id),
            ('is_published', '=', True),
            ('is_voting_open', '=', True),
        ], limit=1)

        if not event:
            return request.make_json_response(
                {'error': 'A szavazás nem érhető el.', 'error_code': 'VOTING_UNAVAILABLE'},
                status=404,
            )

        vote_model: EventVote = request.env['event.vote'].sudo()
        existing_vote = vote_model.search([
            ('event_id', '=', event.id),
            ('email', '=', email),
        ], limit=1)

        if existing_vote:
            return request.make_json_response(
                {'error': 'Ehhez az eseményhez ezzel az e-mail-címmel már kértek kódot.',
                 'error_code': 'CODE_ALREADY_REQUESTED'},
                status=409,
            )

        try:
            with request.env.cr.savepoint():
                vote: EventVote = vote_model.create({
                    'event_id': event.id,
                    'email': email,
                    'expires_at': fields.Datetime.add(
                        fields.Datetime.now(),
                        minutes=10,
                    ),
                })
        except UniqueViolation as exc:
            if exc.diag.constraint_name != 'event_vote_event_email_uniq':
                raise
            return request.make_json_response(
                {'error': 'Ehhez az eseményhez ezzel az e-mail-címmel már kértek kódot.',
                 'error_code': 'CODE_ALREADY_REQUESTED'},
                status=409,
            )

        vote.send_code_email()

        return request.make_json_response({
            'message': 'A kódot elküldtük e-mailben.',
        })

    @http.route(
        '/api/events/<int:event_id>/vote',
        type='http',
        auth='public',
        methods=['POST'],
        csrf=False,
    )
    def submit_vote(self, event_id: int) -> http.Response:
        data = request.httprequest.get_json(silent=True)

        if not isinstance(data, dict)\
           or not isinstance(data.get('email'), str)\
           or not isinstance(data.get('code'), str)\
           or type(data.get('competitor_id')) is not int:
            return request.make_json_response(
                {'error': 'Érvénytelen kérés.', 'error_code': 'INVALID_REQUEST'},
                status=400,
            )

        email = email_normalize(data['email'])
        code = data['code']
        competitor_id = data['competitor_id']
        if not email:
            return request.make_json_response(
                {'error': 'Érvénytelen e-mail-cím.', 'error_code': 'INVALID_EMAIL'},
                status=400,
            )

        if len(code) != 6 or not code.isascii() or not code.isdigit():
            return request.make_json_response(
                {'error': 'A kódnak 6 számjegyből kell állnia.', 'error_code': 'INVALID_CODE_FORMAT'},
                status=400,
            )

        event: Event = request.env['rawr.event'].sudo().search([
            ('id', '=', event_id),
            ('is_published', '=', True),
            ('is_voting_open', '=', True),
        ], limit=1)

        if not event:
            return request.make_json_response(
                {'error': 'A szavazás nem érhető el.', 'error_code': 'VOTING_UNAVAILABLE'},
                status=404,
            )

        vote_model: EventVote = request.env['event.vote'].sudo()
        vote: EventVote = vote_model.search([
            ('event_id', '=', event.id),
            ('email', '=', email),
        ], limit=1)

        if not vote:
            return request.make_json_response(
                {'error': 'Hibás e-mail-cím vagy kód.', 'error_code': 'INVALID_CODE'},
                status=400,
            )

        vote = vote.try_lock_for_update()
        if not vote:
            return request.make_json_response(
                {'error': 'A kérés feldolgozás alatt van. Próbáld újra.', 'error_code': 'VOTE_BUSY'},
                status=409,
            )

        vote.invalidate_recordset([
            'code', 'attempt_count', 'expires_at', 'voted_at', 'competitor_id',
        ])

        if vote.voted_at:
            return request.make_json_response(
                {'error': 'Ezzel az e-mail-címmel már szavaztak.', 'error_code': 'ALREADY_VOTED'},
                status=409,
            )

        if vote.attempt_count >= 5:
            return request.make_json_response(
                {'error': 'Túl sok hibás próbálkozás.', 'error_code': 'TOO_MANY_ATTEMPTS'},
                status=409,
            )

        if not vote.expires_at or vote.expires_at <= fields.Datetime.now():
            return request.make_json_response(
                {'error': 'A kód lejárt.', 'error_code': 'CODE_EXPIRED'},
                status=409,
            )

        if not vote.code or not compare_digest(vote.code, code):
            vote.attempt_count += 1
            if vote.attempt_count >= 5:
                return request.make_json_response(
                    {'error': 'Túl sok hibás próbálkozás.', 'error_code': 'TOO_MANY_ATTEMPTS'},
                    status=409,
                )
            return request.make_json_response(
                {'error': 'Hibás e-mail-cím vagy kód.', 'error_code': 'INVALID_CODE'},
                status=400,
            )

        competitor = request.env['event.competitor'].sudo().search([
            ('id', '=', competitor_id),
            ('event_id', '=', event.id),
            ('is_published', '=', True),
        ], limit=1)
        if not competitor:
            return request.make_json_response(
                {'error': 'Érvénytelen versenyző.', 'error_code': 'INVALID_COMPETITOR'},
                status=400,
            )

        vote.write({
            'competitor_id': competitor.id,
            'voted_at': fields.Datetime.now(),
        })

        return request.make_json_response({
            'message': 'A szavazatodat rögzítettük.',
        })

    def _create_event_dict(self, event: Event, lang='hu') -> dict:
        name, name_lang, name_languages = self._localized_field(event, 'name', lang)
        description, description_lang, description_languages = self._localized_field(event, 'description', lang)
        available_languages = [language for language in ('hu', 'en')
                               if language in name_languages
                               and (not description or language in description_languages)]
        field_languages = {name_lang}
        if description:
            field_languages.add(description_lang)
        content_language = next(iter(field_languages)) if len(field_languages) == 1 else 'mixed'
        return {
            'id': event.id,
            'name': name,
            'content_language': content_language,
            'name_language': name_lang,
            'description_language': description_lang,
            'available_languages': available_languages,
            'location': event.location,
            'event_start': event.event_start.isoformat(),
            'event_end': event.event_end.isoformat(),
            'description': str(description) if description else None,
            'is_voting_open': event.is_voting_open,
            'poster_url': f'/web/image/rawr.event/{event.id}/poster',
            'promo_images': self._get_images(event, promo=True),
            'event_images': self._get_images(event),
            'competitors': self._get_competitors(event)
        }

    @staticmethod
    def _localized_field(event: Event, field_name: str, lang: str):
        translations = event._get_stored_translations(field_name) or {}
        hu = translations.get('hu_HU') or None
        en = translations.get('en_US') or None
        # Odoo seeds en_US with the initial Hungarian value when a record is
        # created in Hungarian or converted from an untranslated column. An
        # identical source therefore cannot prove an English translation exists.
        if hu and en == hu:
            en = None
        values = {'hu': hu, 'en': en}
        languages = [language for language in ('hu', 'en') if values[language]]
        selected = lang if values[lang] else ('en' if lang == 'hu' else 'hu')
        return values[selected], selected, languages

    def _get_images(self, event: Event, promo: bool = False) -> list[str]:
        images = []
        image_ids: EventPromoImage | EventImage = event.promo_image_ids if promo else event.event_image_ids
        image_model: str = 'rawr.event.promo.image' if promo else 'rawr.event.image'

        for image in image_ids:
            images.append(f'/web/image/{image_model}/{image.id}/image')

        return images

    def _get_competitors(self, event: Event) -> list[object | None]:
        competitors = []
        competitor_ids = event.competitor_ids.filtered('is_published')

        for competitor in competitor_ids:
            competitors.append({
                'id': competitor.id,
                'name': competitor.name,
                'images': [f'/web/image/event.competitor.image/{image.id}/image' for image in competitor.competitor_image_ids]
            })

        return competitors
