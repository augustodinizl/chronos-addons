from datetime import date
from odoo import models, fields, api

EPOCH_DATE = date(2020, 1, 1)


class ChronosCoffeeLot(models.Model):
    _name = 'chronos.coffee.lot'
    _description = 'Lote de Café Chronos & Etiqueta E-Ink (128B)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string='Referência do Lote', required=True, copy=False, tracking=True)
    lot_code = fields.Char(
        string='Código do Lote (LOTP)',
        size=4,
        required=True,
        default='L001',
        help='4 bytes ASCII para o payload E-Ink (ex: L042)',
    )

    # Atores (Many2one para res.partner)
    producer_id = fields.Many2one('res.partner', string='Produtor / Fazenda', required=True, tracking=True)
    tenant_id = fields.Many2one('res.partner', string='Locatário / Cooperativa', required=True, tracking=True)

    # Silo / Lote de Estoque (Many2one para stock.lot)
    lot_id = fields.Many2one('stock.lot', string='Lote / Micro-Silo', required=True, tracking=True)
    silo_code = fields.Char(string='Código do Silo (SILO)', related='lot_id.name', readonly=True, store=True)

    # Origem
    country_id = fields.Many2one(
        'res.country',
        string='País',
        default=lambda self: self.env.ref('base.br', raise_if_not_found=False),
    )
    state_id = fields.Many2one(
        'res.country.state',
        string='Estado (UF)',
        domain="[('country_id', '=', country_id)]",
    )
    city_ibge_hex = fields.Char(
        string='Município IBGE (Hex)',
        size=4,
        default='0000',
        help='Código IBGE do município em Hexadecimal (4 bytes, ex: 2FCA)',
    )

    # Manejo
    harvest_date = fields.Date(string='Data da Colheita', required=True, default=fields.Date.today)
    storage_date = fields.Date(string='Data de Armazenagem', required=True, default=fields.Date.today)

    # Qualidade do Café
    coffee_variety = fields.Selection([
        ('BOURAM', 'Bourbon Amarelo'),
        ('BOURVM', 'Bourbon Vermelho'),
        ('CATUAI', 'Catuaí'),
        ('MUNDON', 'Mundo Novo'),
        ('GEISHA', 'Geisha'),
        ('ARARA_', 'Arara'),
        ('OUTROS', 'Outros'),
    ], string='Variedade', required=True, default='BOURAM', tracking=True)

    processing_type = fields.Selection([
        ('NATU', 'Natural'),
        ('LAVA', 'Lavado / Cereja Descascado'),
        ('FERM', 'Fermentado'),
        ('HONEY', 'Honey'),
    ], string='Processamento', required=True, default='NATU', tracking=True)

    sca_score = fields.Float(string='Pontuação SCA', digits=(4, 1), default=85.0, tracking=True)
    moisture_pct = fields.Float(string='Umidade de Entrada (%)', digits=(4, 1), default=11.5, tracking=True)

    # Atmosfera & Contrato
    co2_pressure_bar = fields.Float(string='Pressão CO2 (bar)', digits=(4, 2), default=1.20, tracking=True)
    contract_months = fields.Integer(string='Prazo Contrato (Meses)', default=36, tracking=True)

    # Segurança & Payload E-Ink 128 Bytes
    nonce_hex = fields.Char(string='NONCE (TxID)', size=4, default='0001', readonly=True)
    hmac_sig = fields.Char(string='Assinatura HMAC (16B)', size=16, default='0000000000000000', readonly=True)
    ecdsa_sig = fields.Char(string='Assinatura ECDSA (38B)', size=38, default='0' * 38, readonly=True)

    payload_128b = fields.Char(
        string='Payload E-Ink (128 Bytes ASCII)',
        size=128,
        compute='_compute_payload_128b',
        store=True,
    )

    @staticmethod
    def _date_to_hex_days(target_date):
        if not target_date:
            return '0000'
        delta_days = max(0, (target_date - EPOCH_DATE).days)
        return f'{delta_days:04X}'[:4]

    @api.depends(
        'country_id', 'state_id', 'city_ibge_hex', 'producer_id', 'tenant_id',
        'lot_code', 'silo_code', 'nonce_hex', 'harvest_date', 'storage_date',
        'coffee_variety', 'processing_type', 'sca_score', 'moisture_pct',
        'co2_pressure_bar', 'contract_months', 'hmac_sig', 'ecdsa_sig'
    )
    def _compute_payload_128b(self):
        for rec in self:
            pais = (rec.country_id.code or 'BR')[:2].ljust(2, '_')
            est = (rec.state_id.code or 'MG')[:2].ljust(2, '_')
            cidade = (rec.city_ibge_hex or '0000')[:4].upper().rjust(4, '0')

            prod_ref = rec.producer_id.ref or (f'P-{rec.producer_id.id:06d}' if rec.producer_id else 'P-000000')
            prod = prod_ref[:8].ljust(8, '_')

            prop_ref = rec.tenant_id.ref or (f'C-{rec.tenant_id.id:06d}' if rec.tenant_id else 'C-000000')
            prop = prop_ref[:8].ljust(8, '_')

            lotp = (rec.lot_code or 'L001')[:4].ljust(4, '_')
            nonce = (rec.nonce_hex or '0001')[:4].upper().rjust(4, '0')
            colh = rec._date_to_hex_days(rec.harvest_date)
            armz = rec._date_to_hex_days(rec.storage_date)
            silo = (rec.silo_code or 'S-000000')[:8].ljust(8, '_')
            hmac = (rec.hmac_sig or '0' * 16)[:16].ljust(16, '0')

            bloco_1 = f'{pais}{est}{cidade}{prod}{lotp}{nonce}{colh}{armz}{silo}{prop}{hmac}'

            variedade = (rec.coffee_variety or 'OUTROS')[:6].ljust(6, '_')
            proc = (rec.processing_type or 'NATU')[:4].ljust(4, '_')
            sca = f'{int(round((rec.sca_score or 0.0) * 10)):03d}'[:3]
            umid = f'{int(round((rec.moisture_pct or 0.0) * 10)):03d}'[:3]
            press = f'{int(round((rec.co2_pressure_bar or 0.0) * 100)):03d}'[:3]
            contr = f'{int(rec.contract_months or 36):02d}'[:2]
            ecdsa = (rec.ecdsa_sig or '0' * 38)[:38].ljust(38, '0')
            reservado = '00000'

            bloco_2 = f'{variedade}{proc}{sca}{umid}{press}{contr}{ecdsa}{reservado}'

            rec.payload_128b = f'{bloco_1}{bloco_2}'
