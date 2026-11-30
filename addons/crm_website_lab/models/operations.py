from datetime import timedelta
from odoo import api,fields,models,Command
from odoo.exceptions import AccessError,UserError,ValidationError
from ..common import guard

class Policy(models.Model):
    _name='crm.lab.policy'
    _description='Explicit CRM Automation Policy'
    company_id=fields.Many2one('res.company',required=True,default=lambda s:s.env.company)
    name=fields.Char(required=True)
    active=fields.Boolean(default=True)
    qualify=fields.Boolean(default=False)
    require_email=fields.Boolean(default=True)
    require_phone=fields.Boolean(default=False)
    minimum_revenue=fields.Float(default=0)
    source_id=fields.Many2one('utm.source')
    won_on_confirmation=fields.Boolean(default=False)
    followup_days=fields.Integer(default=3)
    escalation_days=fields.Integer(default=7)
    escalation_user_id=fields.Many2one('res.users')
    send_email=fields.Boolean(default=False)
    _sql_constraints=[('company_policy_unique','unique(company_id)','Use one explicit policy per company.')]
    @api.constrains('followup_days','escalation_days','minimum_revenue')
    def _check(self):
        if any(r.followup_days<1 or r.escalation_days<r.followup_days or r.minimum_revenue<0 for r in self):
            raise ValidationError('Use positive follow-up days, a later escalation and nonnegative revenue.')
    def action_run(self):
        guard(self,'crm_website_lab.group_manager')
        for policy in self.filtered('active'):
            leads=self.env['crm.lead'].search([('company_id','=',policy.company_id.id),('active','=',True),('lab_policy_id','=',policy.id)])
            for lead in leads:
                if policy.qualify and lead.type=='lead' and lead.expected_revenue>=policy.minimum_revenue and (not policy.require_email or lead.email_from) and (not policy.require_phone or lead.phone) and (not policy.source_id or lead.source_id==policy.source_id) and lead.lab_interested_product_id:
                    lead.convert_opportunity(lead.partner_id,user_ids=lead.user_id.ids,team_id=lead.team_id.id or False)
                    lead.lab_qualified=True
                if lead.stage_id.is_won or not lead.active:
                    lead._lab_cancel_activities()
                    continue
                if not lead.user_id:
                    continue
                date=fields.Date.to_date(lead.create_date)+timedelta(days=policy.followup_days)
                activity=self.env['mail.activity'].search([('res_model','=','crm.lead'),('res_id','=',lead.id),('lab_managed','=',True),('lab_kind','=','followup')],limit=1)
                if not activity and not lead.lab_followup_completed:
                    activity=self.env['mail.activity'].create({'res_model_id':self.env['ir.model']._get_id('crm.lead'),
                        'res_id':lead.id,'user_id':lead.user_id.id,'activity_type_id':self.env.ref('mail.mail_activity_data_call').id,
                        'summary':'Fictional lead follow-up','date_deadline':date,'lab_managed':True,'lab_kind':'followup'})
                if activity and policy.send_email and not lead.lab_followup_sent and lead.email_from:
                    self.env.ref('crm_website_lab.email_followup').send_mail(lead.id,force_send=False)
                    lead.lab_followup_sent=True
                if policy.escalation_user_id and not lead.lab_followup_completed and fields.Date.context_today(lead)>fields.Date.to_date(lead.create_date)+timedelta(days=policy.escalation_days):
                    if not self.env['mail.activity'].search_count([('res_model','=','crm.lead'),('res_id','=',lead.id),('lab_managed','=',True),('lab_kind','=','escalation')]):
                        self.env['mail.activity'].create({'res_model_id':self.env['ir.model']._get_id('crm.lead'),
                            'res_id':lead.id,'user_id':policy.escalation_user_id.id,'activity_type_id':self.env.ref('mail.mail_activity_data_todo').id,
                            'summary':'Review overdue fictional follow-up','date_deadline':fields.Date.context_today(lead),'lab_managed':True,'lab_kind':'escalation'})
        return True
    @api.model
    def _cron_run(self):
        self.search([('active','=',True)]).action_run()

class Activity(models.Model):
    _inherit='mail.activity'
    lab_managed=fields.Boolean(default=False,copy=False)
    lab_kind=fields.Selection([('followup','Follow-up'),('escalation','Escalation')],copy=False)
    def _action_done(self,feedback=False,attachment_ids=None):
        leads=self.filtered(lambda a:a.lab_managed and a.lab_kind=='followup' and a.res_model=='crm.lead').mapped('res_id')
        result=super()._action_done(feedback=feedback,attachment_ids=attachment_ids)
        self.env['crm.lead'].browse(leads).write({'lab_followup_completed':True})
        return result

class Lead(models.Model):
    _inherit='crm.lead'
    lab_policy_id=fields.Many2one('crm.lab.policy',check_company=True)
    lab_interested_product_id=fields.Many2one('product.product',check_company=True)
    lab_qualified=fields.Boolean(readonly=True,copy=False)
    lab_followup_sent=fields.Boolean(readonly=True,copy=False)
    lab_followup_completed=fields.Boolean(readonly=True,copy=False)
    def _lab_cancel_activities(self):
        for lead in self:
            self.env['mail.activity'].search([('res_model','=','crm.lead'),('res_id','=',lead.id),('lab_managed','=',True)]).unlink()
    def write(self,vals):
        result=super().write(vals)
        if 'active' in vals or 'stage_id' in vals:
            self.filtered(lambda l:not l.active or l.stage_id.is_won)._lab_cancel_activities()
        return result

class Sale(models.Model):
    _inherit='sale.order'
    lab_confirmation_sent=fields.Boolean(copy=False,readonly=True)
    def action_confirm(self):
        result=super().action_confirm()
        for order in self:
            lead=order.opportunity_id
            policy=lead.lab_policy_id if lead else self.env['crm.lab.policy']
            if lead and policy.active and policy.won_on_confirmation and lead.company_id==order.company_id and not lead.stage_id.is_won:
                lead.action_set_won_rainbowman()
            if policy and policy.send_email and not order.lab_confirmation_sent:
                self.env.ref('crm_website_lab.email_confirmation').send_mail(order.id,force_send=False)
                order.lab_confirmation_sent=True
        return result

class Rfq(models.Model):
    _name='crm.lab.rfq'
    _description='Separate Website Request for Quote'
    _inherit=['mail.thread','mail.activity.mixin']
    _check_company_auto=True
    company_id=fields.Many2one('res.company',required=True,default=lambda s:s.env.company)
    name=fields.Char(required=True)
    email=fields.Char(required=True)
    phone=fields.Char()
    website_id=fields.Many2one('website')
    product_id=fields.Many2one('product.product',required=True,check_company=True)
    quantity=fields.Float(required=True,default=1)
    note=fields.Text()
    lead_id=fields.Many2one('crm.lead',readonly=True,check_company=True)
    sale_id=fields.Many2one('sale.order',readonly=True,check_company=True)
    state=fields.Selection([('new','New'),('review','Under Review'),('quoted','Quoted'),('closed','Closed')],default='new',readonly=True,tracking=True)
    token=fields.Char(required=True,copy=False,index=True)
    _sql_constraints=[('token_unique','unique(token)','RFQ request already submitted.')]
    @api.constrains('quantity','email')
    def _valid(self):
        for r in self:
            if r.quantity<=0 or r.quantity>100000 or '@' not in r.email or len(r.email)>254:
                raise ValidationError('Provide a valid email and positive supported quantity.')
    def action_review(self):
        guard(self,'crm_website_lab.group_user')
        for r in self:
            if r.state!='new': continue
            lead=self.env['crm.lead'].create({'name':'RFQ: '+r.product_id.display_name,'contact_name':r.name,
                'email_from':r.email,'phone':r.phone,'description':r.note,'company_id':r.company_id.id,
                'type':'lead','lab_interested_product_id':r.product_id.id})
            r.write({'lead_id':lead.id,'state':'review'})
        return True
    def action_quote(self):
        guard(self,'crm_website_lab.group_user')
        for r in self:
            if r.sale_id: continue
            if r.state=='new': r.action_review()
            partner=r.lead_id.partner_id or self.env['res.partner'].create({'name':r.name,'email':r.email,'phone':r.phone,'company_id':r.company_id.id})
            r.lead_id.partner_id=partner
            sale=self.env['sale.order'].create({'partner_id':partner.id,'company_id':r.company_id.id,'opportunity_id':r.lead_id.id,
                'order_line':[Command.create({'product_id':r.product_id.id,'product_uom_qty':r.quantity})]})
            r.write({'sale_id':sale.id,'state':'quoted'})
            self.env.ref('crm_website_lab.email_rfq_response').send_mail(r.id,force_send=False)
        return True
