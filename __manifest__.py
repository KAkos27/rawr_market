{
    'name': 'RawR Market',
    'summary': 'Custom module for Rawr Market',
    'version': '20.0.1.0.2',

    'author': 'Akos Kosztolanyi',
    'company': 'RawR Market',
    'website': 'http://www.rawrmarket.hu',

    'license': 'OPL-1',
    'category': 'Uncategorized',
    'application': False,
    'installable': True,

    'depends': [
        'base',
    ],
    'external_dependencies': {
        'python': [],
        'bin': [],
    },
    'data': [
        'security/ir.access.csv',
        'views/event_views.xml',
    ],
}
