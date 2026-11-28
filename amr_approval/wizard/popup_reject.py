
from odoo import fields, models
from datetime import datetime

from odoo.exceptions import UserError


class PopupRejectMessageWizard(models.TransientModel):
    _name = "popup.reject.message.wizard"
    _description = "Popup Reject Message"

    name = fields.Text(string="Note", required=True)

    def get_note_reject(self):
        return "Note Reject => %s" % self.name

    def get_note_chatter(self):
        return self.get_note_reject()

    def button_reject(self):
        context = self.env.context
        active_model = context.get('active_model')
        active_id = context.get('active_id')
        obj = self.env[active_model].browse(active_id)
        if active_model =='approval.instance':
            approval_instance = obj
        else:
            approval_instance = (
                    getattr(obj, 'approval_instance_id', None) or
                    self.env['approval.instance'].get_instance_for_transaction(active_model, active_id)
            )

        if not approval_instance:
            raise UserError(
                 "Model %s required inherit approval.instance.able.mixin and configure approval.template. " % active_model
            )

        return approval_instance.with_context(
            dict(context, default_notes=self.name, __reject_reason=self.name)
        ).do_reject(
            reason=self.name,
            notes_chatter=self.get_note_chatter(),
            popup_reject=self
        )
