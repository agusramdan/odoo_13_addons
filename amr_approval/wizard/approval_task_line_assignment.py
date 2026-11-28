from odoo import fields, models, api
from odoo.exceptions import ValidationError


class ApprovalTaskLineAssignmentWizard(models.TransientModel):
    _name = 'approval.task.line.assignment.wizard'
    _inherit = 'approval.responsible.line.mixin'

    user_filter = fields.Selection([
        ('candidate', 'Recommended Users'),
        ('all', 'All Users'),
    ], default='candidate', required=True)
    approval_task_id = fields.Many2one('approval.task')
    template_line_id = fields.Many2one('approval.template.line')
    task_line_id = fields.Integer(readonly=True)
    task_line_model = fields.Char(related='template_line_id.model')
    from_user_ids = fields.Many2many('res.users', readonly=True)
    new_user_id = fields.Many2one('res.users', required=True, domain="[('id', 'in', available_user_ids)]")
    reason = fields.Text()
    display_name = fields.Char(
        compute="_compute_display_name",
        string="Record"
    )
    available_user_ids = fields.Many2many(
        'res.users',
        compute='_compute_available_user_ids'
    )

    def _compute_display_name(self):
        for rec in self:
            record = self.env[rec.task_line_model].browse(rec.task_line_id)
            rec.display_name = record.display_name if record else False

    @api.depends('template_line_id', 'task_line_model', 'task_line_id', 'user_filter')
    def _compute_available_user_ids(self):
        for rec in self:
            if rec.user_filter == 'candidate':
                users = rec.get_responsible_members_user()
            else:
                users = self.env['res.users'].search([])
            rec.available_user_ids = self.responsible_rule_id.to_users(users)

    @api.constrains('new_user_id')
    def _check_same_user(self):
        for rec in self:
            if rec.new_user_id in rec.from_user_ids:
                raise ValidationError("New responsible user must be different.")

    def action_confirm(self):
        self.ensure_one()
        self.template_line_id.do_assignment(
            task_line_id=self.task_line_id,
            new_user_id=self.new_user_id,
            reason=self.reason,
            approval_task=self.approval_task_id
        )

        return {'type': 'ir.actions.act_window_close'}
