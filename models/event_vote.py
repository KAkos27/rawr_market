import secrets

from odoo import models, fields, _
from odoo.exceptions import AccessError, UserError

from email.message import EmailMessage
from email.utils import make_msgid


class EventVote(models.Model):
    _name = 'event.vote'
    _description = 'RawR Event Vote'

    email = fields.Char(string='Email', required=True)
    code = fields.Char(
        string='Code',
        default=lambda self: f'{secrets.randbelow(1_000_000):06d}',
        copy=False
    )
    attempt_count = fields.Integer(string='Attempt Count', default=0)
    expires_at = fields.Datetime(string='Expires At')
    voted_at = fields.Datetime(string='Voted At')

    event_id = fields.Many2one(
        comodel_name='rawr.event',
        string='Event',
        required=True,
        ondelete='cascade'
    )
    competitor_id = fields.Many2one(
        comodel_name='event.competitor',
        string='Competitor',
    )

    _event_email_uniq = models.Constraint(
        'unique(event_id, email)',
        'This email has already requested a code for this event.',
    )

    def action_reset_attempt_count(self):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only administrators can reset vote attempts.'))
        self.check_access('write')
        vote = self.try_lock_for_update()
        if not vote:
            raise UserError(self.env._('This vote is being processed. Please try again.'))
        vote.invalidate_recordset(['voted_at', 'competitor_id', 'attempt_count'])
        if vote.voted_at or vote.competitor_id:
            raise UserError(self.env._('Attempts cannot be reset for a submitted vote.'))
        vote.write({'attempt_count': 0})

    def action_release_vote_request(self):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only administrators can release vote requests.'))
        self.check_access('write')
        vote = self.try_lock_for_update()
        if not vote:
            raise UserError(self.env._('This vote is being processed. Please try again.'))
        vote.invalidate_recordset(['voted_at', 'competitor_id'])
        if vote.voted_at or vote.competitor_id:
            raise UserError(self.env._('A submitted vote cannot be released.'))
        vote.sudo().unlink()

    def send_code_email(self):
        self.ensure_one()

        if not self.code or not self.email:
            raise UserError(_('The vote request must have an email and a code.'))

        mail_server = self.env['ir.mail_server'].sudo().search([
            ('active', '=', True),
        ], order='sequence, id', limit=1)

        if not mail_server or not mail_server.smtp_user:
            raise UserError(_('No outgoing email server is configured.'))

        message = EmailMessage()
        message['From'] = mail_server.smtp_user
        message['To'] = self.email
        message['Subject'] = 'RawR Market – szavazási kód'
        message['Message-ID'] = make_msgid()
        message.set_content(
            f'Szia!\n\n'
            f'A(z) {self.event_id.name} esemény szavazási kódja:\n\n'
            f'{self.code}\n\n'
            f'A kód 10 percig érvényes.\n'
        )

        return self.env['ir.mail_server'].sudo().send_email(
            message,
            mail_server_id=mail_server.id,
        )
