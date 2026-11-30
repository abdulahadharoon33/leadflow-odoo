import secrets
from odoo import http
from odoo.http import request
from odoo.exceptions import ValidationError
from psycopg2.errors import UniqueViolation

class WebsiteRfq(http.Controller):
    @http.route('/shop/request-quote/<model("product.template"):product>',type='http',auth='public',website=True,sitemap=False)
    def form(self,product,**kw):
        if not product.website_published or not product.sale_ok or (product.website_id and product.website_id!=request.website):
            return request.not_found()
        token=secrets.token_urlsafe(24)
        request.session['rfq_token']=token
        return request.render('crm_website_lab.rfq_form',{'product':product,'token':token})
    @http.route('/shop/request-quote',type='http',auth='public',methods=['POST'],website=True,csrf=True)
    def submit(self,**post):
        if post.get('website_url'):
            return request.not_found()
        token=post.get('token','')
        if not token or not secrets.compare_digest(token,request.session.get('rfq_token','')):
            return request.make_response('Expired request. Open the product quote form again.',status=400)
        try:
            product=request.env['product.product'].search([('id','=',int(post.get('product_id',0))),('sale_ok','=',True),('product_tmpl_id.website_published','=',True)],limit=1)
            quantity=float(post.get('quantity',1))
            if not product or (product.website_id and product.website_id!=request.website) or not 0<quantity<=100000:
                raise ValueError()
            name=str(post.get('name','')).strip()[:120]
            email=str(post.get('email','')).strip()[:254]
            if not name or '@' not in email: raise ValueError()
        except (ValueError,TypeError):
            return request.make_response('Provide a published product, name, email and valid quantity.',status=400)
        # Narrow public elevation: sanitized input creates an internal RFQ only.
        # No student/customer/accounting record is read or returned publicly.
        try:
            with request.env.cr.savepoint():
                rfq=request.env['crm.lab.rfq'].sudo().with_company(request.website.company_id).create({
                    'name':name,'email':email,'phone':str(post.get('phone',''))[:40],
                    'product_id':product.id,'quantity':quantity,'note':str(post.get('note',''))[:4000],
                    'website_id':request.website.id,'company_id':request.website.company_id.id,'token':token})
        except UniqueViolation:
            return request.redirect('/shop/quote-received')
        request.session.pop('rfq_token',None)
        return request.redirect('/shop/quote-received')
    @http.route('/shop/quote-received',type='http',auth='public',website=True,sitemap=False)
    def received(self,**kw):
        return request.render('crm_website_lab.rfq_received',{})
