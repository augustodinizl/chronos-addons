{
    'name': 'Chronos Coffee Lot',
    'version': '18.0.1.0.0',
    'category': 'Inventory/Traceability',
    'summary': 'Gestão básica de lotes de café verde, parâmetros CO2 e payload E-Ink 128B',
    'author': 'Chronos I-Tech',
    'website': 'https://chronos.ltcs.com.br',
    'license': 'LGPL-3',
    'depends': ['base', 'stock', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'views/coffee_lot_views.xml',
        'reports/coffee_lot_eink_report.xml',
    ],
    'installable': True,
    'application': True,
}
